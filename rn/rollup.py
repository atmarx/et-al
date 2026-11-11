"""Rollups: counts across many people at once (researchnet-spec.md,
"Rollups"; docs/staff-portal.md, departure 7, and the library's read).

One tool, fixed options, no free-form query.  The rules it keeps:

- **Only confirmed identities count.**  A roster member counts when the
  roster gives an ORCID, or the person supplied one the campus library bore
  out, or staff confirmed who they are.  The answer says how many in the
  group aren't confirmed yet, so a thin number isn't read as a small one.
  Name-only co-author entries never count toward a group's size.
- **An unresolved affiliation is never dropped.**  Where no library's
  resolution of a partner's affiliation checked out against the authority
  file, that partner on that paper is counted as unresolved: its own row
  when the rollup groups by place, and a line under the total otherwise.
- **The floor of five** applies to every count shown to anyone but research
  compliance, the library included (counsel and research compliance, 11-11:
  a count of two in a department is a list of two).  A cell under five
  people reads "fewer than 5", and when only one cell would be held back,
  the next smallest is held back with it, so the first can't be worked out
  by subtraction.  Compliance keeps exact counts, since for compliance a
  count is a logged lookup; a librarian who needs a small exact number asks
  by name, and that lookup is logged where the person can see it.
- **Location is the institution's**, never a person's.

The question that returns names ("who here has published with anyone at a
given laboratory") is `who_published_with`, below: compliance only, a
reason from a fixed list, a laboratory from the list compliance keeps, and
answered for none while that list has no counsel's approval on it.  The door
writes one audit row per person returned (departure 8).
"""

import json

from . import db as D
from . import exclusions, regions
from .chamber import norm_institution
from .read import _age, _footer, _person_pass, _works
from .review import Declined

GROUPS = ("institution", "country", "region", "department", "college", "year", "journal")
FLOOR = 5
UNFLOORED = ("compliance",)                # who sees counts under five (departure 7, 11-11 sixth round)
PAGE = 25
UNRESOLVED = "unresolved (matched nothing in the authority file)"


def confirmed(db, e) -> bool:
    if e["orcid"]:
        return True
    return db.execute("SELECT 1 FROM claim_identifier WHERE person_id=? AND source IN ('roster','self','staff') "
                      "LIMIT 1", (e["person_id"],)).fetchone() is not None


def _institution(db, text: str) -> str:
    t = (text or "").strip()
    r = db.execute("SELECT id FROM institution WHERE id=?", (t,)).fetchone()
    if r:
        return r["id"]
    want = norm_institution(t)
    for r in db.execute("SELECT id, name, variants FROM institution ORDER BY id"):
        if want in {norm_institution(n) for n in [r["name"], *json.loads(r["variants"])]}:
            return r["id"]
    raise Declined(f"No institution in the authority file is named '{text}'.  Give its authorized name, a "
                   "listed variant, or its ID.")


def _partners(db, wid: int, pid: int, gone: set) -> list[dict]:
    """Each other author on the paper, with the institutions whose resolution
    checked out.  None checked out, but some affiliation was given: unresolved."""
    out = {}
    for r in db.execute(
            "SELECT c.person_id, c.accepted, i.id, i.name, i.country FROM claim_work_affiliation c "
            "LEFT JOIN institution i ON i.id=c.institution_id WHERE c.work_id=? AND c.person_id<>?", (wid, pid)):
        if (r["person_id"], wid) in gone:
            continue
        p = out.setdefault(r["person_id"], {"insts": {}})
        if r["accepted"] and r["id"]:
            p["insts"][r["id"]] = (r["name"], r["country"])
    return list(out.values())


def _waiting(count: str, one: bool) -> str:
    who = (f"{count} more person in it is" if one else f"{count[0].upper() + count[1:]} more people in it are")
    return (f"{who} on the roster with an identity not yet confirmed, and not counted, so a thin number may "
            "not be a small one.")


def rollup(db, group_by: str, department: str = "", college: str = "", institution: str = "",
           place: str = "", from_year: int | None = None, to_year: int | None = None, offset: int = 0,
           role: str = "compliance", constructed: bool = False) -> tuple[str, None]:
    g = (group_by or "").strip().lower()
    if g not in GROUPS:
        raise Declined(f"A rollup groups by one of: {', '.join(GROUPS)}.  A grouping is how the rows are "
                       "split, never what is counted: every row counts shared papers, faculty involved and "
                       "partner institutions, and no grouping returns people.")
    group = [e for e in db.execute("SELECT * FROM roster_entry WHERE active=1 ORDER BY person_id")
             if (not department or (e["department"] or "").casefold() == department.strip().casefold())
             and (not college or (e["college"] or "").casefold() == college.strip().casefold())]
    if not group:
        known = sorted({r[0] for r in db.execute("SELECT department FROM roster_entry WHERE active=1") if r[0]})
        raise Declined("No one active on the roster is in that "
                       + ("department" if department else "college") + ".  Departments on the roster: "
                       + ", ".join(known) + ".")
    want_inst = _institution(db, institution) if institution else None
    counted = [e for e in group if confirmed(db, e)]
    waiting = len(group) - len(counted)

    cells: dict[str, dict] = {}
    unresolved = {"entries": 0, "works": set(), "faculty": set()}
    total = {"works": set(), "faculty": set(), "insts": set()}

    def add(key, pid, wid, insts=()):
        c = cells.setdefault(key, {"works": set(), "faculty": set(), "insts": set()})
        c["works"].add(wid)
        c["faculty"].add(pid)
        c["insts"].update(insts)

    for e in counted:
        pid = e["person_id"]
        gone = exclusions.of(db, pid).pairs
        for wid, w in _works(db, pid, _person_pass(db, pid)).items():
            if w["quarantined"]:
                continue
            if from_year and (w["year"] or 0) < from_year or to_year and (w["year"] or 9999) > to_year:
                continue
            partners = _partners(db, wid, pid, gone)
            located = [(iid, nc) for p in partners for iid, nc in p["insts"].items()
                       if (not want_inst or iid == want_inst) and (not place or regions.matches(nc[1], place))]
            loose = sum(1 for p in partners if not p["insts"])
            if (want_inst or place) and not located:
                continue
            insts = {iid for iid, _ in located}
            total["works"].add(wid)
            total["faculty"].add(pid)
            total["insts"].update(insts)
            if loose and not (want_inst or place):
                unresolved["entries"] += loose
                unresolved["works"].add(wid)
                unresolved["faculty"].add(pid)
            if g in ("institution", "country", "region"):
                for iid, (name, country) in located:
                    key = (f"{name} ({country})" if g == "institution" else
                           country or "no country" if g == "country" else regions.region_of(country)[0])
                    add(key, pid, wid, {iid})
                if loose and not (want_inst or place):
                    add(UNRESOLVED, pid, wid)
            elif g == "department":
                add(e["department"] or "no department on the roster", pid, wid, insts)
            elif g == "college":
                add(e["college"] or "no college on the roster", pid, wid, insts)
            elif g == "year":
                add(str(w["year"] or "no year"), pid, wid, insts)
            else:
                venue = db.execute("SELECT venue FROM work WHERE id=?", (wid,)).fetchone()["venue"]
                add(venue or "no journal recorded", pid, wid, insts)

    rows = sorted(cells.items(), key=lambda kv: (kv[0] == UNRESOLVED, -len(kv[1]["works"]),
                                                 -len(kv[1]["faculty"]), kv[0]))
    floored = role not in UNFLOORED
    held, also = set(), set()
    if floored:
        held = {k for k, c in rows if 0 < len(c["faculty"]) < FLOOR}
        if len(held) == 1 and len(rows) > 1:
            rest = sorted((len(c["faculty"]), k) for k, c in rows if k not in held)
            also = {rest[0][1]}

    def n(x: int) -> str:
        return f"fewer than {FLOOR}" if floored and 0 < x < FLOOR else str(x)

    where = [f"department {department}" if department else "", f"college {college}" if college else "",
             f"partners at {institution}" if institution else "", f"partners in {place}" if place else "",
             f"from {from_year}" if from_year else "", f"to {to_year}" if to_year else ""]
    where = [x for x in where if x]
    out = [f"Rollup by {g}" + (f", {', '.join(where)}" if where else "") + ".  "
           f"Counted over {n(len(counted))} confirmed faculty in the group.  "
           + (_waiting(n(waiting), waiting == 1 and not floored) if waiting else
              "Everyone in the group has a confirmed identity."), ""]
    if not rows:
        out.append("No shared papers match.")
    else:
        out += [f"| {g} | shared papers | faculty involved | partner institutions |", "|---|---|---|---|"]
        page = rows[max(0, int(offset or 0)):max(0, int(offset or 0)) + PAGE]
        for k, c in page:
            if k in held:
                out.append(f"| {k} | held back: fewer than {FLOOR} people | held back | held back |")
            elif k in also:
                out.append(f"| {k} | held back with the other, so neither can be worked out | held back | "
                           "held back |")
            else:
                pi = "not resolved" if k == UNRESOLVED else str(len(c["insts"]))
                out.append(f"| {k} | {len(c['works'])} | {len(c['faculty'])} | {pi} |")
        left = len(rows) - (max(0, int(offset or 0)) + len(page))
        if left > 0:
            out.append(f"\n{left} more row{'s' * (left != 1)}; ask again with offset "
                       f"{max(0, int(offset or 0)) + len(page)}.")
    tf, uf = len(total["faculty"]), len(unresolved["faculty"])
    if not tf:
        out += ["", "Total: nothing matched."]
    elif floored and tf < FLOOR:
        out += ["", f"Total: held back (fewer than {FLOOR} people)."]
    else:
        out += ["", f"Total: {len(total['works'])} shared papers, {tf} faculty, {len(total['insts'])} partner "
                    "institutions."]
    if floored and 0 < tf < FLOOR and g not in ("institution", "country", "region"):
        # Held with the total, and said whether or not anything is unresolved,
        # so the line can't tell a small group's one paper apart (Odette, 11-11).
        out.append("Unresolved: held back with the total.")
    elif uf and g not in ("institution", "country", "region"):
        if floored and uf < FLOOR:
            out.append(f"Unresolved: some partner affiliations matched nothing in the authority file; how many "
                       f"is held back (fewer than {FLOOR} people).")
        else:
            m = unresolved["entries"]
            out.append(f"Unresolved: {m} partner affiliation entr{'y' if m == 1 else 'ies'} on "
                       f"{len(unresolved['works'])} papers matched nothing in the authority file.  They are "
                       "counted in the papers above and in no institution.")
    if held or (floored and 0 < tf < FLOOR):
        out.append(f"A count under {FLOOR} people is held back so a small group isn't singled out, and the "
                   "number isn't available from any other question.")
    out += ["Location is the institution's, never a person's.", _age(db)]
    return "\n".join(out + _footer(constructed)), None


# ---- the question that returns names (departure 8) ----------------------------------------

def load_laboratories(db, doc: dict, by: str) -> dict:
    """The list compliance keeps, as written (its own file, beside the seed).
    The whole list is replaced; `counsel` is the list's, and while it is
    empty no laboratory can be asked about."""
    c = doc.get("counsel")
    counsel = (" ".join(str(v) for v in c.values() if v) if isinstance(c, dict) else str(c).strip()) if c else None
    rows = doc.get("laboratories") or []
    for r in rows:
        if not db.execute("SELECT 1 FROM institution WHERE id=?", (r.get("institution_id"),)).fetchone():
            raise ValueError(f"laboratory {r.get('institution_id')!r} is not in the authority file")
    db.execute("DELETE FROM laboratory")
    for r in rows:
        db.execute("INSERT INTO laboratory (institution_id, added, added_because, counsel, loaded_at, loaded_by) "
                   "VALUES (?,?,?,?,?,?)", (r["institution_id"], str(r.get("added") or ""),
                                            r.get("added_because"), counsel or None, D.now(), by))
    return {"laboratories": len(rows), "in_force": bool(counsel)}


def who_published_with(db, laboratory: str, reason: str, from_year: int | None = None,
                       to_year: int | None = None, link_base: str = "",
                       constructed: bool = False, held: str | None = None) -> tuple[str, list[int]]:
    """Roster members who share a paper with someone whose affiliation on it
    resolved, and checked out, to a listed laboratory.  Compliance only; the
    door writes one audit row per person returned."""
    reason = (reason or "").strip().lower()
    if not reason:
        return ("This question takes a laboratory from the list counsel signs and one of these reasons: "
                + ", ".join(D.NAMES_REASONS) + "."), []
    if reason not in D.NAMES_REASONS:
        raise Declined("The reason has to be one of: " + ", ".join(D.NAMES_REASONS) + ".  There is no other.")
    listed = db.execute("SELECT * FROM laboratory").fetchall()
    if not listed or not any(r["counsel"] for r in listed):
        raise Declined("No laboratory can be asked about yet: the list compliance keeps has no counsel's "
                       "approval on it, so this question is answered for none.")
    iid = _institution(db, laboratory)
    lab = next((r for r in listed if r["institution_id"] == iid), None)
    if lab is None or not lab["counsel"]:
        raise Declined("That institution isn't on the laboratory list counsel signs, so it can't be asked "
                       "about by name.  Counts by institution are in `rollup`.")
    name, country = db.execute("SELECT name, country FROM institution WHERE id=?", (iid,)).fetchone()
    found = []
    for e in db.execute("SELECT * FROM roster_entry WHERE active=1 ORDER BY name, person_id"):
        pid = e["person_id"]
        gone = exclusions.of(db, pid).pairs
        hits = []
        for wid, w in _works(db, pid, _person_pass(db, pid)).items():
            if w["quarantined"]:
                continue
            if from_year and (w["year"] or 0) < from_year or to_year and (w["year"] or 9999) > to_year:
                continue
            if any(iid in p["insts"] for p in _partners(db, wid, pid, gone)):
                hits.append(w)
        if hits:
            found.append((e, hits))
    from .read import _link
    years = "".join([f" from {from_year}" if from_year else "", f" to {to_year}" if to_year else ""])
    out = [f"Faculty who share a paper with someone at {name} ({country}){years}, asked for {reason} under the "
           f"list counsel signed ({lab['counsel']}): {len(found)}.  Each name returned is a lookup of that "
           "person, logged where they can see it"
           + (f", once hold {held} ends.  Until then each entry is held, and it shows with its true date"
              if held else ", with the reason") + ".", ""]
    for e, hits in found:
        hits.sort(key=lambda w: -(w["year"] or 0))
        links = "; ".join(f"{w['year'] or 'no year'} {_link(link_base, w['doi'], *next(iter(w['records'].items())))}"
                          for w in hits[:3])
        out.append(f"- {e['name']} ({e['email']}), {e['department'] or 'no department'} · {len(hits)} shared "
                   f"paper{'s' * (len(hits) != 1)} · {links}" + (" · and more" if len(hits) > 3 else ""))
    if not found:
        out.append("- No one on the roster.")
    out += ["", "A shared paper is a fact about a paper, not a finding about a person.", _age(db)]
    return "\n".join(out + _footer(constructed)), [e["person_id"] for e, _ in found]
