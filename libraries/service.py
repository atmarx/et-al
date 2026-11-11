"""The two constructed libraries, served.

    LIBRARY=campus     RENDER=/data/render STATE=/data/state uvicorn libraries.service:app
    LIBRARY=consortium RENDER=/data/render STATE=/data/state uvicorn libraries.service:app

One image, two services, two wire formats.  They are different on purpose
(docs/constructed-libraries.md, "What a record carries"): the campus library
answers like an institutional repository, the consortium library like an
aggregator, and Researchnet needs one adapter for each.

Every JSON response says which library answered, which snapshot, and that
the data is constructed.  Every HTML page says so at the top.

The operator's two levers, the current snapshot and an injected fault, are
a file in STATE written by `python -m libraries.ops`.  Nothing here writes
it, and no route changes it: neither lever is reachable from the network,
let alone from a chat.
"""

import asyncio
import html
import json
import os
import re
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from .generator import CONSTRUCTED

PAGE = 50


class Library:
    """The render, read per snapshot and cached until the snapshot moves."""

    def __init__(self, name: str, render: Path, state: Path):
        self.name, self.render, self.state = name, Path(render), Path(state)
        self._cache: dict[int, dict] = {}
        self._authority = None

    def state_now(self) -> dict:
        try:
            s = json.loads((self.state / "state.json").read_text())
        except (OSError, ValueError):
            s = {}
        lib = (s.get("libraries") or {}).get(self.name) or {}
        return {"snapshot": int(lib.get("snapshot") or 1), "fault": lib.get("fault")}

    def data(self, snapshot: int) -> dict:
        if snapshot not in self._cache:
            self._cache = {snapshot: json.loads(
                (self.render / self.name / f"snapshot-{snapshot}.json").read_text())}
        return self._cache[snapshot]

    def authority(self) -> dict:
        if self._authority is None:
            self._authority = json.loads((self.render / "authority.json").read_text())
        return self._authority


# ---- faults ------------------------------------------------------------------

def _consume_fault(lib: Library, records: bool = False) -> dict | None:
    """The fault in force for this request, counting down `remaining`.
    A `malformed` fault only spends itself on a reply that carries records,
    so `remaining: 1` means one bad record, not one wasted search."""
    path = lib.state / "state.json"
    try:
        s = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    f = ((s.get("libraries") or {}).get(lib.name) or {}).get("fault")
    if not f or (f.get("mode") == "malformed" and not records):
        return None
    rem = f.get("remaining")
    if rem is not None:
        rem = int(rem) - 1
        if rem <= 0:
            s["libraries"][lib.name]["fault"] = None
        else:
            f["remaining"] = rem
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, indent=1, sort_keys=True))
        tmp.replace(path)
    return f


async def _fault_response(f: dict | None) -> Response | None:
    if not f:
        return None
    mode = f.get("mode")
    if mode == "slow":
        await asyncio.sleep(float(f.get("seconds", 3)))
        return None
    if mode == "ratelimit":
        return JSONResponse({"error": "rate limited", "constructed": True},
                            status_code=429, headers={"Retry-After": str(f.get("retry_after", 30))})
    if mode == "down":
        return JSONResponse({"error": "unavailable", "constructed": True}, status_code=503)
    return None   # "malformed" is applied to the body, below


def _malform(body: dict, f: dict | None) -> dict:
    """A record with its required fields missing — the worker must queue it
    for a person, not crash and not file it."""
    if not f or f.get("mode") != "malformed":
        return body
    for key in ("deposits", "results"):
        if body.get(key):
            first = dict(body[key][0])
            for k in ("title", "contributors", "creators", "doi", "ident"):
                first.pop(k, None)
            first["garbage"] = "\x00not a record"
            body[key] = [first] + body[key][1:]
    return body


# ---- shared ------------------------------------------------------------------

_TOKEN = re.compile(r"[^\w]+", re.UNICODE)


def name_matches(query: str, name: str) -> bool:
    """Every query token is a prefix of some name token.  "F. Example"
    finds "Fern Example"; that is the point of a name search, and the reason
    a name search only ever produces candidates."""
    q = [t for t in _TOKEN.split(query.casefold()) if t]
    n = [t for t in _TOKEN.split(name.casefold()) if t]
    return bool(q) and all(any(x.startswith(t) for x in n) for t in q)


def _page(items: list, request: Request) -> tuple[list, int, int]:
    try:
        offset = max(0, int(request.query_params.get("offset", 0)))
    except ValueError:
        offset = 0
    return items[offset:offset + PAGE], offset, len(items)


def _page_html(lib: Library, title: str, rows: list[tuple[str, str]]) -> HTMLResponse:
    body = "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>" for k, v in rows)
    return HTMLResponse(
        "<!doctype html><meta charset=utf-8><title>Constructed record</title>"
        f"<p style='background:#fe8;padding:.6em'><b>Constructed.</b> {html.escape(CONSTRUCTED)} "
        f"Served by the {html.escape(lib.name)} library.</p>"
        f"<h1>{html.escape(title)}</h1><table>{body}</table>")


# ---- the campus library: an institutional repository --------------------------

def campus_routes(lib: Library) -> list[Route]:
    def env(snap: int, **kw) -> dict:
        return {"library": "campus", "snapshot": snap, "constructed": True,
                "notice": CONSTRUCTED, **kw}

    async def people(request: Request):
        f = _consume_fault(lib)
        if (r := await _fault_response(f)):
            return r
        st = lib.state_now()
        d = lib.data(st["snapshot"])
        orcid = request.query_params.get("orcid", "").strip()
        name = request.query_params.get("name", "").strip()
        if not orcid and not name:
            return JSONResponse(env(st["snapshot"], error="give orcid= or name="), status_code=400)
        hits = [p for p in d["people"]
                if (orcid and p.get("orcid") == orcid) or (name and name_matches(name, p["name"]))]
        return JSONResponse(env(st["snapshot"], people=hits))

    async def deposits(request: Request):
        f = _consume_fault(lib, records=True)
        if (r := await _fault_response(f)):
            return r
        st = lib.state_now()
        d = lib.data(st["snapshot"])
        pid = request.path_params["campus_id"]
        mine = [x for x in d["deposits"]
                if any(c.get("campus_id") == pid for c in x["contributors"])]
        page, offset, total = _page(mine, request)
        nxt = offset + PAGE if offset + PAGE < total else None
        return JSONResponse(_malform(env(st["snapshot"], deposits=page, total=total,
                                         next_offset=nxt), f))

    async def record(request: Request):
        st = lib.state_now()
        key = request.path_params["key"]
        for x in lib.data(st["snapshot"])["deposits"]:
            if key in (x["id"], x.get("doi")):
                return _page_html(lib, x["title"], [
                    ("Deposit", x["id"]), ("DOI", x.get("doi") or "none"),
                    ("Issued", x["issued"]), ("Venue", x["venue"]),
                    ("Authors", "; ".join(c["name"] for c in x["contributors"]))])
        return _page_html(lib, "Not found", [("Asked for", key)])

    async def authority(request: Request):
        return JSONResponse(lib.authority())

    return [Route("/api/v1/people", people),
            Route("/api/v1/people/{campus_id}/deposits", deposits),
            Route("/authority/institutions", authority),
            Route("/record/{key:path}", record)]


# ---- the consortium library: an aggregator -------------------------------------

def consortium_routes(lib: Library) -> list[Route]:
    def env(snap: int, **kw) -> dict:
        return {"source": {"name": "consortium", "snapshot": snap, "constructed": True,
                           "notice": CONSTRUCTED}, **kw}

    async def authors(request: Request):
        f = _consume_fault(lib)
        if (r := await _fault_response(f)):
            return r
        st = lib.state_now()
        d = lib.data(st["snapshot"])
        q = request.query_params.get("q", "").strip()
        orcid = request.query_params.get("orcid", "").strip()
        hits = [c for c in d["clusters"]
                if (orcid and c.get("orcid") == orcid)
                or (q and any(name_matches(q, n) for n in c["names"]))]
        # A cluster with no records this snapshot is not an author anyone
        # can find; the aggregator only shows clusters it has papers for.
        live = {cr["cluster"] for r in d["records"] for cr in r["creators"]}
        hits = [c for c in hits if c["cluster"] in live]
        return JSONResponse(env(st["snapshot"], results=hits, total=len(hits)))

    async def records(request: Request):
        f = _consume_fault(lib, records=True)
        if (r := await _fault_response(f)):
            return r
        st = lib.state_now()
        d = lib.data(st["snapshot"])
        cid = request.path_params["cluster"]
        mine = [x for x in d["records"] if any(c["cluster"] == cid for c in x["creators"])]
        page, offset, total = _page(mine, request)
        return JSONResponse(_malform(env(st["snapshot"], results=page, total=total,
                                         offset=offset, limit=PAGE), f))

    async def record(request: Request):
        st = lib.state_now()
        key = request.path_params["key"]
        for x in lib.data(st["snapshot"])["records"]:
            if key in (x["rec"], x["ident"].get("doi")):
                return _page_html(lib, x["title"], [
                    ("Record", x["rec"]), ("DOI", x["ident"].get("doi") or "none"),
                    ("Published", x["pubdate"]), ("Outlet", x["outlet"]),
                    ("Creators", "; ".join(c["display"] for c in x["creators"][:20])
                     + (" …" if len(x["creators"]) > 20 else ""))])
        return _page_html(lib, "Not found", [("Asked for", key)])

    return [Route("/v2/search/authors", authors),
            Route("/v2/clusters/{cluster}/records", records),
            Route("/record/{key:path}", record)]


# ---- the app -------------------------------------------------------------------

def make_app(name: str, render: str | Path, state: str | Path) -> Starlette:
    if name not in ("campus", "consortium"):
        raise SystemExit(f"LIBRARY must be campus or consortium, not {name!r}")
    lib = Library(name, Path(render), Path(state))
    routes = campus_routes(lib) if name == "campus" else consortium_routes(lib)

    async def health(request: Request):
        st = lib.state_now()
        return JSONResponse({"status": "ok", "library": name, "snapshot": st["snapshot"],
                             "fault": (st["fault"] or {}).get("mode"), "constructed": True})

    return Starlette(routes=routes + [Route("/health", health)])


def _from_env():
    name = os.environ.get("LIBRARY", "")
    if not name:
        return None
    return make_app(name, os.environ.get("RENDER", "/data/render"),
                    os.environ.get("STATE", "/data/state"))


app = _from_env()
