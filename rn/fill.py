"""The values behind the eval cases' `{{Lnn.key}}` placeholders.

docs/staff-portal-evals.md names people, institutions and queue items by
planted case, so no name is written in the case file.  This fills them
from whichever seed the box has: the generator's index.json for who is in
each case, and Researchnet's own database for what a pass made of it (the
queue item a case produced only exists after a pass).

Keys, for every case that has them:

    person       the roster member's name          email, department too
    coauthor     the first outside co-author's name on the case's paper
    institution  that co-author's institution on the paper, from the authority file
    country      its two-letter code               region: its UN M49 region
    lab          a national laboratory on the paper, when there is one
    item         the queue item the case produced (I4, C2, Q3, K1), when open
    doi          the paper's DOI, when it has one

A key the case doesn't have is left out, never guessed, so a placeholder
the runner can't fill fails loudly.
"""

from . import regions
from .review import PREFIX


def _item(db, case: dict, work_id: int | None, person_id: int | None) -> str | None:
    if work_id is not None:
        for kind, sql in (
                ("conflict", "SELECT id FROM conflict WHERE work_id=? AND status='open' ORDER BY id"),
                ("quarantine", "SELECT id FROM quarantine WHERE work_id=? AND status='open' ORDER BY id"),
                ("institution", "SELECT k.id FROM institution_check k JOIN claim_work_affiliation c "
                                "ON c.id=k.claim_id WHERE c.work_id=? AND k.status='open' ORDER BY k.id")):
            r = db.execute(sql, (work_id,)).fetchone()
            if r:
                return f"{PREFIX[kind]}{r[0]}"
    if person_id is not None:
        r = db.execute("SELECT id FROM identity_candidate WHERE person_id=? AND status='open' ORDER BY id",
                       (person_id,)).fetchone()
        if r:
            return f"I{r[0]}"
    return None


def fill(db, index: dict) -> dict:
    people = index["people"]
    out = {}
    for case, c in sorted(index["cases"].items()):
        v: dict = {}
        keys = [c["person_key"]] if c.get("person_key") else list(c.get("authors") or [])
        home = next((k for k in keys if people.get(k, {}).get("home")), None)
        outside = next((k for k in keys if k in people and not people[k]["home"]), None)
        pid = None
        if home:
            v.update(person=people[home]["name"], email=people[home]["email"],
                     department=people[home]["department"])
            r = db.execute("SELECT person_id FROM roster_entry WHERE email=?", (people[home]["email"],)).fetchone()
            pid = r[0] if r else None
        if outside:
            v["coauthor"] = people[outside]["name"]
        work_id = None
        if c.get("doi"):
            v["doi"] = c["doi"]
            r = db.execute("SELECT id FROM work WHERE doi=?", (c["doi"].lower(),)).fetchone()
            work_id = r[0] if r else None
        if work_id is not None:
            insts = db.execute(
                "SELECT DISTINCT i.name, i.country, i.type, a.position FROM claim_work_affiliation a "
                "JOIN institution i ON i.id=a.institution_id WHERE a.work_id=? AND a.accepted=1 "
                "ORDER BY a.position, i.name", (work_id,)).fetchall()
            if outside and outside in keys:
                pos = keys.index(outside) + 1
                mine = [i for i in insts if i["position"] == pos]
                if mine:
                    v.update(institution=mine[0]["name"], country=mine[0]["country"],
                             region=regions.region_of(mine[0]["country"])[0])
            lab = next((i["name"] for i in insts if i["type"] == "national-laboratory"), None)
            if lab:
                v["lab"] = lab
        item = _item(db, c, work_id, pid)
        if item:
            v["item"] = item
        out[case] = v
    out["personas"] = dict(index.get("personas") or {})
    return out
