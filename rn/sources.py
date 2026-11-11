"""Source adapters.  The only code that talks to a bibliographic source.

Each adapter takes a base URL, so the same code reads the constructed
libraries on a constructed portal and a real source on a real box; the
worker's egress allowlist names whichever hosts are configured
(docs/constructed-libraries.md, "Egress").

Each adapter turns its source's wire format into one internal shape, and
hands every reply, as received, to `record_raw` before anything reads it.

Internal shapes (plain dicts):

    profile = {source, source_author_id, name, orcid, claimed,
               spans: [{institution_id, raw, start, end}]}
    work    = {source, source_record_id, doi, title, date, type, venue,
               authors: [{position, name, source_author_id, orcid,
                          affiliations: [{raw, institution_id}]}]}

A reply that can't be read as that shape raises Malformed for the one
record, not for the batch: the worker quarantines it and carries on.
"""

import json
from typing import Callable

import httpx

TIMEOUT = 20.0


class SourceError(Exception):
    """The source can't answer right now.  `kind` is ratelimit | down."""

    def __init__(self, source: str, kind: str, detail: str = "", retry_after: float | None = None):
        super().__init__(f"{source}: {kind} {detail}".strip())
        self.source, self.kind, self.detail, self.retry_after = source, kind, detail, retry_after


class Malformed(Exception):
    def __init__(self, source: str, record_id: str, what: str):
        super().__init__(f"{source} {record_id}: {what}")
        self.source, self.record_id, self.what = source, record_id, what


RawSink = Callable[[str, str, int, str], None]   # (source, url, status, body)


class Adapter:
    name = ""

    def __init__(self, base_url: str, record_raw: RawSink, client: httpx.Client | None = None):
        self.base = base_url.rstrip("/")
        self.record_raw = record_raw
        self.client = client or httpx.Client(timeout=TIMEOUT)

    def _get(self, path: str, params: dict | None = None) -> dict:
        url = f"{self.base}{path}"
        try:
            r = self.client.get(url, params=params)
        except httpx.TimeoutException as e:
            raise SourceError(self.name, "down", f"timed out ({type(e).__name__})")
        except httpx.HTTPError as e:
            raise SourceError(self.name, "down", type(e).__name__)
        self.record_raw(self.name, str(r.request.url), r.status_code, r.text)
        if r.status_code == 429:
            ra = r.headers.get("retry-after")
            raise SourceError(self.name, "ratelimit", "429",
                              float(ra) if ra and ra.replace(".", "", 1).isdigit() else None)
        if r.status_code >= 500:
            raise SourceError(self.name, "down", str(r.status_code))
        if r.status_code != 200:
            raise SourceError(self.name, "down", f"unexpected {r.status_code}")
        try:
            return r.json()
        except ValueError:
            raise SourceError(self.name, "down", "reply was not JSON")


def _req(d: dict, key: str, typ, source: str, rid: str):
    v = d.get(key)
    if not isinstance(v, typ):
        raise Malformed(source, rid, f"{key} missing or not {typ.__name__}")
    return v


class CampusAdapter(Adapter):
    """The campus library: an institutional repository.  Curated profiles
    for home faculty; deposits as the author entered them."""

    name = "campus"

    def profiles_by_orcid(self, orcid: str) -> list[dict]:
        return [self._profile(p) for p in self._get("/api/v1/people", {"orcid": orcid}).get("people", [])]

    def profiles_by_name(self, name: str) -> list[dict]:
        return [self._profile(p) for p in self._get("/api/v1/people", {"name": name}).get("people", [])]

    def _profile(self, p: dict) -> dict:
        return {"source": self.name, "source_author_id": str(p.get("campus_id")),
                "name": p.get("name"), "orcid": p.get("orcid"), "claimed": True,
                "curated_by": (p.get("curation") or {}).get("by"),
                "curated_on": (p.get("curation") or {}).get("on"),
                "spans": [{"institution_id": a.get("authority_id"), "raw": a.get("entered"),
                           "start": a.get("start"), "end": a.get("end")}
                          for a in p.get("affiliations") or []]}

    def works(self, campus_id: str):
        """Yields work dicts, or Malformed instances for records that fail."""
        offset = 0
        while True:
            body = self._get(f"/api/v1/people/{campus_id}/deposits", {"offset": offset})
            for d in body.get("deposits") or []:
                try:
                    yield self._work(d)
                except Malformed as m:
                    yield m
            nxt = body.get("next_offset")
            if nxt is None:
                return
            offset = int(nxt)

    def _work(self, d: dict) -> dict:
        rid = str(d.get("id") or "?")
        title = _req(d, "title", str, self.name, rid)
        contributors = _req(d, "contributors", list, self.name, rid)
        authors = []
        for c in contributors:
            if not isinstance(c, dict) or not isinstance(c.get("seq"), int):
                raise Malformed(self.name, rid, "contributor without a position")
            authors.append({
                "position": c["seq"], "name": c.get("name"),
                "source_author_id": c.get("campus_id"), "orcid": c.get("orcid"),
                "affiliations": [{"raw": a.get("entered"), "institution_id": a.get("authority_id")}
                                 for a in c.get("affiliations") or [] if a.get("entered")]})
        return {"source": self.name, "source_record_id": rid, "doi": d.get("doi"),
                "title": title, "date": str(d.get("issued") or ""), "type": d.get("type"),
                "venue": d.get("venue"), "authors": authors}


class ConsortiumAdapter(Adapter):
    """The consortium library: an aggregator.  Algorithmic author clusters;
    affiliations harvested from the publisher's record."""

    name = "consortium"

    def clusters_by_orcid(self, orcid: str) -> list[dict]:
        return [self._cluster(c) for c in self._get("/v2/search/authors", {"orcid": orcid}).get("results", [])]

    def clusters_by_name(self, name: str) -> list[dict]:
        return [self._cluster(c) for c in self._get("/v2/search/authors", {"q": name}).get("results", [])]

    def _cluster(self, c: dict) -> dict:
        names = c.get("names") or []
        return {"source": self.name, "source_author_id": str(c.get("cluster")),
                "name": names[0] if names else None, "orcid": c.get("orcid"),
                "claimed": bool(c.get("claimed")), "spans": []}

    def works(self, cluster: str):
        offset = 0
        while True:
            body = self._get(f"/v2/clusters/{cluster}/records", {"offset": offset})
            results = body.get("results") or []
            for r in results:
                try:
                    yield self._work(r)
                except Malformed as m:
                    yield m
            total = int(body.get("total") or 0)
            offset += int(body.get("limit") or len(results) or 1)
            if offset >= total or not results:
                return

    def _work(self, r: dict) -> dict:
        rid = str(r.get("rec") or "?")
        title = _req(r, "title", str, self.name, rid)
        creators = _req(r, "creators", list, self.name, rid)
        ident = r.get("ident") if isinstance(r.get("ident"), dict) else None
        if ident is None:
            raise Malformed(self.name, rid, "ident missing")
        authors = []
        for c in creators:
            if not isinstance(c, dict) or not isinstance(c.get("rank"), int):
                raise Malformed(self.name, rid, "creator without a rank")
            authors.append({
                "position": c["rank"], "name": c.get("display"),
                "source_author_id": c.get("cluster"), "orcid": c.get("orcid"),
                "affiliations": [{"raw": a.get("raw"), "institution_id": a.get("auth")}
                                 for a in c.get("inst") or [] if a.get("raw")]})
        return {"source": self.name, "source_record_id": rid, "doi": ident.get("doi"),
                "title": title, "date": str(r.get("pubdate") or ""), "type": r.get("kind"),
                "venue": r.get("outlet"), "authors": authors}


def load_authority(base_url: str, client: httpx.Client | None = None) -> list[dict]:
    """The institution authority file, served by the library that keeps it."""
    c = client or httpx.Client(timeout=TIMEOUT)
    r = c.get(f"{base_url.rstrip('/')}/authority/institutions")
    r.raise_for_status()
    return r.json()["institutions"]


def as_json(body) -> str:
    return body if isinstance(body, str) else json.dumps(body)
