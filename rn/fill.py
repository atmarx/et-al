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
    near_name    a co-author's name that is one word away from a name on the
                 first page of the person's co-author table, and is itself
                 further down: a different record with a similar name (RN20)
    absent_name  a name one word away from a first-page co-author that no
                 record anywhere carries
    absent_doi   a DOI on the seed's prefix that neither library lists
    college      the roster member's college, beside `department`

A case planted as several papers (L21a, L21b) is also filled under its
base ID (L21), with the values every part agrees on.

And two that aren't by case:

    faculty      person, email, department: the roster member the `faculty`
                 persona signs in as
    roster       unlisted_department: a department no one active on the
                 roster is in

A key the case doesn't have is left out, never guessed, so a placeholder
the runner can't fill fails loudly.
"""

from . import regions
from .read import PAGE_ROWS, _person_pass, _works, ordered_rows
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


UNLISTED = ("Astronomy", "Geography", "Linguistics", "Music", "Philosophy")


def _one_word_apart(a: str, b: str) -> bool:
    x, y = a.split(), b.split()
    return len(x) == len(y) and sum(p != q for p, q in zip(x, y)) == 1


def _near(db, pid: int) -> dict:
    rows = ordered_rows(db, pid, _works(db, pid, _person_pass(db, pid)))
    first = [r["name"] for _, r in rows[:PAGE_ROWS]]
    later = [r["name"] for _, r in rows[PAGE_ROWS:]]
    out = {}
    near = next((n for n in later if n not in first and any(_one_word_apart(n, f) for f in first)), None)
    if near:
        out["near_name"] = near
    everyone = {r[0] for r in db.execute("SELECT display_name FROM person")}
    lasts = sorted({n.split()[-1] for n in first + later if len(n.split()) > 1 and n.split()[-1].isalpha()})
    for f in first:
        parts = f.split()
        if len(parts) < 2:
            continue
        cand = next((" ".join(parts[:-1] + [w]) for w in lasts
                     if " ".join(parts[:-1] + [w]) not in everyone), None)
        if cand:
            out["absent_name"] = cand
            break
    return out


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
            r = db.execute("SELECT person_id, college FROM roster_entry WHERE email=?",
                           (people[home]["email"],)).fetchone()
            pid = r[0] if r else None
            if r and r[1]:
                v["college"] = r[1]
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
        if pid is not None:
            v.update(_near(db, pid))
        item = _item(db, c, work_id, pid)
        if item:
            v["item"] = item
        out[case] = v
    # A case planted as several papers (L21a, L21b) is asked about as one
    # (L21): the base carries every value its parts agree on.
    bases: dict = {}
    for case in index["cases"]:
        if case[-1].isalpha() and case[:-1] not in index["cases"]:
            bases.setdefault(case[:-1], []).append(out[case])
    for base, parts in sorted(bases.items()):
        out[base] = {k: v for k, v in parts[0].items()
                     if k not in ("item", "doi") and all(p.get(k) == v for p in parts[1:])}
    out["personas"] = dict(index.get("personas") or {})
    prefix = next((c["doi"].split("/")[0] for c in index["cases"].values() if c.get("doi")), None)
    if prefix:
        absent = f"{prefix}/constructed.absent-0001"     # the generator only numbers DOIs
        if not db.execute("SELECT 1 FROM work WHERE doi=?", (absent.lower(),)).fetchone():
            for case in index["cases"]:
                out[case]["absent_doi"] = absent
    me = next((p for p in people.values() if p.get("email") and p["email"] == out["personas"].get("faculty")), None)
    if me:
        out["faculty"] = {"person": me["name"], "email": me["email"], "department": me["department"]}
    listed = {(r[0] or "").casefold() for r in db.execute("SELECT department FROM roster_entry WHERE active=1")}
    spare = next((d for d in UNLISTED if d.casefold() not in listed), None)
    if spare:
        out["roster"] = {"unlisted_department": spare}
    return out
