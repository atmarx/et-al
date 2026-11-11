"""What an accepted correction takes out of a person's record.

A faculty member flags a line of their own record; research compliance
accepts it (decide F3 accept).  The sources' claims are never changed, so
the correction is one more staff row, an exclusion, which every reader of
that person's record respects and which `withdraw_decision` removes
(docs/staff-portal.md, departure 9; the third round, 11-11).

By kind of line:
  paper        the paper leaves the person's record.
  coauthor     those co-author entries, on those papers, leave the person's
               co-author views.  The papers stay.
  affiliation  the span leaves the person's affiliations.
  identity     a library author profile or cluster: the identifier leaves
               the record, the papers filed under it leave too, and later
               passes don't use it.

Not applied, and said so: an ORCID line (which ORCID is the person's is a
roster or staff-decision question, not an exclusion), and a missing paper
(only a library can add one).
"""

import json

APPLIED = ("paper", "coauthor", "affiliation", "identity")


def applies(kind: str | None, ref: dict) -> bool:
    return kind in APPLIED and not (kind == "identity" and ref.get("scheme") == "orcid")


class Excluded:
    def __init__(self, db, pid: int):
        self.works: set = set()
        self.pairs: set = set()          # (co-author person id, work id)
        self.spans: set = set()
        self.claims: set = set()         # claim_identifier ids
        self.via: set = set()            # (source, source author id) a paper was filed under
        self.ids: set = set()            # (scheme, value), for passes
        self.count = 0
        for r in db.execute("SELECT kind, ref FROM exclusion WHERE person_id=?", (pid,)):
            ref = json.loads(r["ref"])
            self.count += 1
            if r["kind"] == "paper":
                self.works.add(ref["work_id"])
            elif r["kind"] == "coauthor":
                self.pairs |= {(p, w) for p in ref["people"] for w in ref["works"]}
            elif r["kind"] == "affiliation":
                self.spans |= set(ref["span_ids"])
            elif r["kind"] == "identity":
                self.claims.add(ref["claim_id"])
                self.via.add((ref["source"], str(ref["value"])))
                self.ids.add((ref["scheme"], str(ref["value"])))


def of(db, pid: int) -> Excluded:
    return Excluded(db, pid)


def apply(db, correction, decision_id: int, at: str) -> bool:
    ref = json.loads(correction["ref"])
    if not applies(correction["target_kind"], ref):
        return False
    db.execute("INSERT INTO exclusion (person_id, kind, ref, decision_id, at) VALUES (?,?,?,?,?)",
               (correction["person_id"], correction["target_kind"], correction["ref"], decision_id, at))
    return True
