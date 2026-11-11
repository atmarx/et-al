"""Removing a source whose terms have ended (researchnet-spec.md, "Removable").

On this portal the consortium library takes the licensed source's rules
(docs/staff-portal.md, departure 1), so it is the one a purge is written
for, but the code takes any source name.

  * A fact only the purged source vouched for is deleted.
  * A fact another source also vouches for stays, with one fewer source.
  * No per-fact marker remains.  What remains is a `purge_event`: the date
    and counts.
  * An identity decision made while looking at the purged source's evidence
    keeps the decision and gains the note "some evidence since removed".
  * A dry run counts and changes nothing.

Where the database's reach ends, and this cannot help: chat history, gateway
logs, exports and backups.  No conversation is kept by default on this
portal, and exports leave out what only this source vouches for.
"""

from . import db as D

CLAIMS = ("claim_identifier", "claim_authorship", "claim_work_affiliation", "claim_affiliation_span")
NOTE = "some evidence since removed"


def purge(db, source: str, by: str, dry_run: bool = True) -> dict:
    if source in ("staff", "roster", "self"):
        raise ValueError("staff decisions, the roster and what a person supplied are not a source "
                         "that can be purged")
    q = lambda sql, *a: db.execute(sql, a).fetchone()[0]  # noqa: E731
    touched = {r[0] for r in db.execute("SELECT work_id FROM work_source WHERE source=?", (source,))}
    other = {r[0] for r in db.execute("SELECT work_id FROM work_source WHERE source<>?", (source,))}
    surviving, deleted = touched & other, touched - other
    counts = {"source": source,
              "claims_removed": sum(q(f"SELECT count(*) FROM {t} WHERE source=?", source) for t in CLAIMS),
              "works_deleted": len(deleted), "works_surviving": len(surviving),
              "raw_responses": q("SELECT count(*) FROM raw_response WHERE source=?", source)}
    if dry_run:
        counts["dry_run"] = True
        return counts

    db.execute("BEGIN")
    try:
        # Decisions that looked at this source's evidence keep their note.
        cands = [r[0] for r in db.execute("SELECT id FROM identity_candidate WHERE source=?", (source,))]
        for cid in cands:
            for d in db.execute("SELECT id FROM decision WHERE item_kind='identity' AND item_id=?", (cid,)):
                db.execute("UPDATE decision SET note=? WHERE id=?", (NOTE, d[0]))
        aff = [r[0] for r in db.execute("SELECT id FROM claim_work_affiliation WHERE source=?", (source,))]
        for chunk in _chunks(aff):
            db.execute(f"DELETE FROM institution_check WHERE claim_id IN ({','.join('?' * len(chunk))})", chunk)
        # A conflict needs two sources; with one gone it is no longer a disagreement.
        for c in db.execute("SELECT id, work_id FROM conflict").fetchall():
            if c["work_id"] in touched:
                db.execute("DELETE FROM conflict WHERE id=?", (c["id"],))
        for d in db.execute("SELECT id, item_id FROM decision WHERE item_kind='conflict'").fetchall():
            if not db.execute("SELECT 1 FROM conflict WHERE id=?", (d["item_id"],)).fetchone():
                db.execute("UPDATE decision SET note=? WHERE id=?", (NOTE, d["id"]))
        # Staff claims that carry this source's identifiers came from its evidence.
        db.execute("DELETE FROM claim_identifier WHERE source='staff' AND scheme=?",
                   ("consortium-cluster" if source == "consortium" else source,))
        for t in CLAIMS:
            db.execute(f"DELETE FROM {t} WHERE source=?", (source,))
        db.execute("DELETE FROM identity_proposal WHERE candidate_id IN "
                   "(SELECT id FROM identity_candidate WHERE source=?)", (source,))
        db.execute("DELETE FROM identity_candidate WHERE source=?", (source,))
        db.execute("DELETE FROM quarantine WHERE source=?", (source,))
        db.execute("DELETE FROM work_source WHERE source=?", (source,))
        db.execute("DELETE FROM raw_response WHERE source=?", (source,))
        for chunk in _chunks(sorted(deleted)):
            ph = ",".join("?" * len(chunk))
            for t in ("claim_authorship", "claim_work_affiliation"):
                db.execute(f"DELETE FROM {t} WHERE work_id IN ({ph})", chunk)   # staff rows on those works
            db.execute(f"DELETE FROM quarantine WHERE work_id IN ({ph})", chunk)
            db.execute(f"DELETE FROM work WHERE id IN ({ph})", chunk)
        # A co-author nothing else vouches for is gone with the source.
        orphans = [r[0] for r in db.execute(
            "SELECT id FROM person p WHERE kind='coauthor' AND withdrawn_at IS NULL AND NOT EXISTS "
            "(SELECT 1 FROM claim_authorship a WHERE a.person_id=p.id) AND NOT EXISTS "
            "(SELECT 1 FROM claim_identifier i WHERE i.person_id=p.id)")]
        for chunk in _chunks(orphans):
            db.execute(f"DELETE FROM person WHERE id IN ({','.join('?' * len(chunk))})", chunk)
        counts["people_deleted"] = len(orphans)
        db.execute("INSERT INTO purge_event (source, at, by, claims_removed, works_deleted, works_surviving, "
                   "people_deleted) VALUES (?,?,?,?,?,?,?)",
                   (source, D.now(), by, counts["claims_removed"], len(deleted), len(surviving), len(orphans)))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return counts


def _chunks(xs, n=500):
    xs = list(xs)
    for i in range(0, len(xs), n):
        yield xs[i:i + n]
