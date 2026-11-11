"""The sources' stored replies: what removal reaches, and how long they last.

Counsel, 11-11 (docs/staff-portal-counsel.md, section 5, "Raw replies and a
removal"): a removal that leaves the name in a table no tool reads is still
a copy.  So:

  * A withdrawn co-author's entry is redacted in place in every stored
    reply: the name and the listed institutions, on the exact record and
    position the claim came from, and on any author entry that carries one
    of their identifiers.  Replies fetched by later passes are redacted the
    same way when the pass finishes, because the source still sends the name.
  * Replies expire: for each request (source and address), the latest and
    the one before it are kept, enough for the next pass to diff, and older
    ones are deleted.  A source purge still deletes by source.

Redaction never matches on a name alone.  A name-only co-author is one
entry per paper, so the record and position are what identify them.
"""

import json

REDACTED = "[withdrawn]"
KEEP = 2

# Wire keys, by source: a work's id, its author list, an author's position,
# name and identifier, and where the affiliations sit.
WIRE = {
    "campus": {"rec": "id", "authors": "contributors", "pos": "seq", "name": "name",
               "ids": ("campus_id", "orcid"), "aff": "affiliations"},
    "consortium": {"rec": "rec", "authors": "creators", "pos": "rank", "name": "display",
                   "ids": ("cluster", "orcid"), "aff": "inst"},
}


def _targets(db, person_id: int) -> dict:
    """{source: {"places": {(record id, position)}, "ids": {identifier}}}"""
    out: dict = {}
    for r in db.execute("SELECT source, source_record_id, position FROM claim_authorship WHERE person_id=?",
                        (person_id,)):
        out.setdefault(r["source"], {"places": set(), "ids": set()})["places"].add(
            (str(r["source_record_id"]), int(r["position"])))
    for r in db.execute("SELECT scheme, value FROM claim_identifier WHERE person_id=? AND source<>'staff'",
                        (person_id,)):
        for src in WIRE:
            out.setdefault(src, {"places": set(), "ids": set()})["ids"].add(str(r["value"]))
    return out


def _redact_body(body, source: str, t: dict) -> tuple[object, int]:
    w = WIRE[source]
    n = 0

    def scrub(author: dict) -> None:
        nonlocal n
        if w["name"] in author:
            author[w["name"]] = REDACTED
        if w["aff"] in author:
            author[w["aff"]] = []
        n += 1

    def walk(x):
        if isinstance(x, dict):
            authors = x.get(w["authors"])
            if isinstance(authors, list):
                rid = str(x.get(w["rec"]))
                for a in authors:
                    if isinstance(a, dict) and (rid, a.get(w["pos"])) in t["places"]:
                        scrub(a)
            if any(str(x.get(k)) in t["ids"] for k in w["ids"] if x.get(k) is not None):
                if w["name"] in x or w["aff"] in x:
                    scrub(x)
                if isinstance(x.get("names"), list):      # a consortium author cluster
                    x["names"] = [REDACTED for _ in x["names"]]
                    n += 1
                if "name" in x and source == "campus":    # a campus profile
                    x["name"] = REDACTED
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(body)
    return body, n


def redact(db, person_id: int, since_id: int = 0) -> int:
    """Redact one person's entries in the stored replies (from `since_id` on).
    Returns how many author entries were scrubbed."""
    total = 0
    for source, t in _targets(db, person_id).items():
        if source not in WIRE or not (t["places"] or t["ids"]):
            continue
        for r in db.execute("SELECT id, body FROM raw_response WHERE source=? AND id>?", (source, since_id)).fetchall():
            try:
                body = json.loads(r["body"])
            except ValueError:
                continue
            body, n = _redact_body(body, source, t)
            if n:
                db.execute("UPDATE raw_response SET body=? WHERE id=?", (json.dumps(body), r["id"]))
                total += n
    return total


def redact_withdrawn(db, since_id: int = 0) -> int:
    return sum(redact(db, r[0], since_id) for r in
               db.execute("SELECT id FROM person WHERE withdrawn_at IS NOT NULL").fetchall())


def expire(db, keep: int = KEEP) -> int:
    """Keep the latest `keep` replies per request; delete older ones."""
    return db.execute(
        "DELETE FROM raw_response WHERE id IN (SELECT id FROM (SELECT id, row_number() OVER "
        "(PARTITION BY source, url ORDER BY id DESC) AS n FROM raw_response) WHERE n > ?)", (keep,)).rowcount
