"""People staff add to the roster, and the co-authors a pass finds who might
belong on it (ruled by @xram, 12-02).

The institution's roster file is one way onto the roster.  This is the other:
research compliance adds people on the review door (`add_people`, a few at a
time) or an operator adds a list from a file (`etal.cli add`).  Either way the
entries carry `listed_by = 'staff'` and the `roster_addition` that made them, so
the institution's next load leaves them be, and `withdraw_addition` is the undo.

An entry takes an email, because Et Al keys a roster member on it: the faculty
door matches the sign-in, and the notice goes to it.  A first pass still waits
for the notice, whoever added the person.

An ORCID given with an entry is checked at the person's first pass the way a
person's own is: used only when exactly one campus library profile carries it
and the profile's name is the entry's (`Worker._given_orcid`).  Without one the
person is name-only, and the pass gathers identity candidates for staff, as for
anyone else.  Nothing is ever matched by name.

A pass also looks along each roster member's papers for co-authors listed at the
home institution (ETAL_HOME_INSTITUTION, an authority ID) who aren't on the
roster, and queues each once as a roster candidate (R).  Adding one goes through
`add_people` with the candidate's ID and an email, and keeps the papers already
on file for them; `decide` turns one away.
"""

import csv
import re

from . import db as D
from .chamber import safe_name, sanitize
from .faculty import _orcid_ok
from .read import same_name
from .review import Declined, _inst, _who, _work

ROWS_MAX = 50       # on the review door; a model retyping a long list is how a row goes wrong
FIELDS = ("name", "email", "department", "college", "orcid", "candidate")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SHOWN_ROWS = 3


# ---- what a pass finds ----------------------------------------------------------------

def discover(db, person_id: int, home: str, pass_id: int | None) -> int:
    """Queue every co-author on this roster member's papers who is listed at
    the home institution (an accepted resolution) and isn't on the roster.
    A person is queued once, ever: a decided candidate is never asked again."""
    rows = db.execute(
        "SELECT DISTINCT a.person_id FROM claim_authorship mine "
        "JOIN claim_authorship a ON a.work_id=mine.work_id AND a.person_id<>mine.person_id "
        "JOIN person p ON p.id=a.person_id "
        "JOIN claim_work_affiliation f ON f.person_id=a.person_id AND f.work_id=a.work_id "
        "WHERE mine.person_id=? AND p.kind='coauthor' AND p.withdrawn_at IS NULL "
        "AND f.accepted=1 AND f.institution_id=?", (person_id, home)).fetchall()
    n = 0
    for r in rows:
        n += db.execute("INSERT INTO roster_candidate (person_id, institution_id, opened_pass) VALUES (?,?,?) "
                        "ON CONFLICT(person_id) DO NOTHING", (r["person_id"], home, pass_id or 0)).rowcount
    return n


def _home_works(db, c) -> list[int]:
    return [r[0] for r in db.execute(
        "SELECT DISTINCT work_id FROM claim_work_affiliation WHERE person_id=? AND accepted=1 "
        "AND institution_id=? ORDER BY work_id", (c["person_id"], c["institution_id"]))]


def candidate_lines(db, link_base: str) -> list[str]:
    out = []
    for c in db.execute("SELECT * FROM roster_candidate WHERE status='open' ORDER BY id"):
        works = _home_works(db, c)
        with_ = [r[0] for r in db.execute(
            f"SELECT DISTINCT a.person_id FROM claim_authorship a JOIN person p ON p.id=a.person_id "
            f"WHERE p.kind='roster' AND a.work_id IN ({','.join('?' * len(works)) or 'NULL'}) "
            "ORDER BY a.person_id", tuple(works))]
        orcids = sorted({r[0] for r in db.execute(
            "SELECT value FROM claim_identifier WHERE person_id=? AND scheme='orcid' AND source<>'staff'",
            (c["person_id"],))})
        people = ", ".join(_who(db, p) for p in with_[:SHOWN_ROWS]) + (
            f" and {len(with_) - SHOWN_ROWS} more" if len(with_) > SHOWN_ROWS else "")
        papers = "; ".join(_work(db, w, link_base) for w in works[:SHOWN_ROWS]) + (
            f"; and {len(works) - SHOWN_ROWS} more" if len(works) > SHOWN_ROWS else "")
        # Never a match, only a pointer: a roster member with no settled
        # identity files nothing, so their papers can surface them here.
        held = db.execute("SELECT display_name FROM person WHERE id=?", (c["person_id"],)).fetchone()
        unsettled = [r for r in db.execute(
            "SELECT e.name, e.email, e.person_id FROM roster_entry e WHERE e.orcid IS NULL AND NOT EXISTS "
            "(SELECT 1 FROM claim_identifier i WHERE i.person_id=e.person_id AND i.source IN ('staff','self'))")
            if held and same_name(r["name"], held["display_name"])]
        hint = ("  Computed note: the roster has " + ", ".join(f"{r['name']} ({r['email']})" for r in unsettled)
                + " under this name, with no settled identity yet, so this may be them: their identity "
                "candidates (I) settle it, and already-on-the-roster turns this one away.") if unsettled else ""
        out.append(
            f"- **R{c['id']}** roster candidate.  {_who(db, c['person_id']).removeprefix('co-author ')}, "
            f"listed at {_inst(db, c['institution_id'])} on {len(works)} paper{'s' * (len(works) != 1)} "
            f"with {people or 'no roster member now'}: {papers or 'none on file now'}.  "
            f"ORCID on a paper: {', '.join(orcids) or 'none'}.  Not on the roster.{hint}")
    return out


# ---- adding --------------------------------------------------------------------------

def _rows_problems(db, rows: list) -> tuple[list[dict], list[str]]:
    clean, problems, emails, orcids, cands = [], [], set(), set(), set()
    for n, raw in enumerate(rows, 1):
        if not isinstance(raw, dict):
            problems.append(f"row {n}: a row is name, email, department, college, orcid and candidate")
            continue
        extra = sorted(set(raw) - set(FIELDS))
        if extra:
            problems.append(f"row {n}: {', '.join(extra)} isn't a field; the fields are {', '.join(FIELDS)}")
            continue
        r = {k: str(raw.get(k) or "").strip() for k in FIELDS}
        email = r["email"].lower()
        if not EMAIL.match(email):
            problems.append(f"row {n}: an email is required, and {r['email'] or 'an empty one'} isn't one")
        elif email in emails:
            problems.append(f"row {n}: {email} is in the list twice")
        else:
            e = db.execute("SELECT active FROM roster_entry WHERE email=?", (email,)).fetchone()
            if e:
                problems.append(f"row {n}: {email} is already on the roster"
                                + ("" if e["active"] else ", inactive (they left; their record stays)"))
        emails.add(email)
        cand = None
        if r["candidate"]:
            s = r["candidate"].upper()
            cand = (db.execute("SELECT * FROM roster_candidate WHERE id=?", (int(s[1:]),)).fetchone()
                    if s[:1] == "R" and s[1:].isdigit() else None)
            if cand is None:
                problems.append(f"row {n}: {r['candidate']} isn't a roster candidate; review_queue lists them as R and "
                                "a number")
            elif cand["status"] != "open":
                problems.append(f"row {n}: {s} is already {cand['status']}")
            elif cand["id"] in cands:
                problems.append(f"row {n}: {s} is in the list twice")
            if cand is not None:
                cands.add(cand["id"])
        name = r["name"]
        if not name and cand is not None:
            held = db.execute("SELECT display_name FROM person WHERE id=?", (cand["person_id"],)).fetchone()
            name = held["display_name"] if held and safe_name(held["display_name"]) else ""
        shown = safe_name(name) if name else None
        if not name:
            problems.append(f"row {n}: a name is required")
        elif shown is None:
            problems.append(f"row {n}: the name fails the character check; type it as letters, spaces, "
                            "hyphens and apostrophes")
        orcid = None
        if r["orcid"]:
            orcid = _orcid_ok(r["orcid"])
            if orcid is None:
                problems.append(f"row {n}: {r['orcid']} isn't an ORCID (sixteen digits in four groups, the last "
                                "a check digit)")
            elif orcid in orcids or db.execute("SELECT 1 FROM roster_entry WHERE orcid=? OR orcid_pending=?",
                                               (orcid, orcid)).fetchone():
                problems.append(f"row {n}: ORCID {orcid} is already on the roster or in this list")
            orcids.add(orcid or "")
        clean.append({"name": shown, "email": email, "orcid": orcid, "candidate": cand,
                      "department": sanitize(r["department"], cap=120)[0] or None,
                      "college": sanitize(r["college"], cap=120)[0] or None})
    return clean, problems


def add_people(db, actor: str, role: str, rows: list, note: str = "", via: str = "review-door",
               cap: int | None = ROWS_MAX) -> tuple[str, int | None]:
    if role != "compliance":
        raise Declined("Adding people to the roster is research compliance's.")
    if not rows:
        return ("add_people takes a list of rows, each with a name and an email, and optionally a department, a "
                "college, an ORCID and a roster candidate's ID (R and a number, from review_queue).  `note` says "
                f"where the list came from.  Up to {cap} rows here; a longer list is an operator's, from a file."), None
    if cap and len(rows) > cap:
        raise Declined(f"That's {len(rows)} rows; this tool takes up to {cap}.  A longer list goes to an operator, "
                       "who adds it from a file with the same checks.")
    clean, problems = _rows_problems(db, rows)
    if problems:
        shown = problems[:20]
        raise Declined("Nothing was added.  Fix these and send the whole list again:\n- " + "\n- ".join(shown)
                       + (f"\n- and {len(problems) - 20} more" if len(problems) > 20 else ""))
    at = D.now()
    note = sanitize(note, cap=200)[0] or None
    aid = db.execute("INSERT INTO roster_addition (at, by, role, via, note) VALUES (?,?,?,?,?)",
                     (at, actor, role, via, note)).lastrowid
    subject = None
    for r in clean:
        if r["candidate"] is not None:
            pid = r["candidate"]["person_id"]
            db.execute("UPDATE person SET kind='roster', display_name=? WHERE id=?", (r["name"], pid))
            db.execute("UPDATE roster_candidate SET status='added' WHERE id=?", (r["candidate"]["id"],))
        else:
            pid = db.execute("INSERT INTO person (display_name, kind) VALUES (?, 'roster')", (r["name"],)).lastrowid
        db.execute("INSERT INTO roster_entry (person_id, email, name, department, college, orcid, active, added_by, "
                   "updated_at, listed_by, addition_id, orcid_pending) VALUES (?,?,?,?,?,NULL,1,?,?,'staff',?,?)",
                   (pid, r["email"], r["name"], r["department"], r["college"], actor, at, aid, r["orcid"]))
        subject = pid
    n = len(clean)
    from_cands = sum(1 for r in clean if r["candidate"] is not None)
    given = sum(1 for r in clean if r["orcid"])
    return (f"Added {n} {'person' if n == 1 else 'people'} to the roster as addition A{aid}, by {actor}"
            + (f" ({from_cands} from roster candidates, whose papers on file stay with them)" if from_cands else "")
            + ".  Nobody is looked up yet: a first pass waits until the notice is recorded as sent to them, which "
            "an operator does.  "
            + (f"The {given} ORCID{'s' * (given != 1)} given {'are' if given != 1 else 'is'} checked at the first "
               "pass and used only if the campus library's profile under it carries the name; the rest are "
               "name-only, so the pass gathers identity candidates for you to check.  " if given else
               "With no ORCID given, the first pass gathers identity candidates for you to check.  ")
            + f"To undo it, withdraw_addition A{aid}."), (subject if n == 1 else None)


def _has_record(db, pid: int) -> bool:
    """Whether anything beyond the entry itself is on file: a pass that looked
    them up, their own act on the faculty door, or a hold.  A candidate's papers
    don't count; they were on file as a co-author's before the addition."""
    if db.execute("SELECT 1 FROM job WHERE person_id=? AND status IN ('done','waiting-staff')", (pid,)).fetchone():
        return True
    return any(db.execute(f"SELECT 1 FROM {t} WHERE person_id=?", (pid,)).fetchone()
               for t in ("correction", "orcid_offer", "lookup_hold", "review", "identity_candidate"))


def withdraw_addition(db, actor: str, role: str, addition: str, reason: str = "",
                      people: list[str] | None = None) -> tuple[str, int | None]:
    """Undo an addition, or some of its people.  Someone not yet passed over
    leaves as if never added (a candidate goes back to being a co-author, and
    the candidate reopens).  Someone already passed over is set inactive: passes
    stop and the record stays, as for anyone who leaves."""
    if role != "compliance":
        raise Declined("Withdrawing an addition is research compliance's.")
    reason = (reason or "").strip().lower()
    if not reason:
        return ("A withdrawal takes an addition's ID (A and a number, as add_people answered), one of these "
                "reasons: " + ", ".join(D.WITHDRAW_REASONS) + ", and optionally the emails of the people "
                "to take out; with none, everyone it added."), None
    if reason not in D.WITHDRAW_REASONS:
        raise Declined("A withdrawal takes one of these reasons: " + ", ".join(D.WITHDRAW_REASONS) + ".")
    s = (addition or "").strip().upper().lstrip("A")
    a = db.execute("SELECT * FROM roster_addition WHERE id=?", (int(s),)).fetchone() if s.isdigit() else None
    if a is None:
        raise Declined(f"'{addition}' isn't an addition.  An addition's ID is A and a number, as add_people answered.")
    entries = db.execute("SELECT * FROM roster_entry WHERE addition_id=? ORDER BY email", (a["id"],)).fetchall()
    if people:
        want = {p.strip().lower() for p in people}
        missing = sorted(want - {e["email"] for e in entries})
        if missing:
            raise Declined(f"A{a['id']} didn't add {', '.join(missing)}.")
        entries = [e for e in entries if e["email"] in want]
    removed, stopped, kept = [], [], []
    for e in entries:
        if e["listed_by"] != "staff":
            kept.append(e["email"])
            continue
        pid = e["person_id"]
        if _has_record(db, pid):
            if e["active"]:
                db.execute("UPDATE roster_entry SET active=0, updated_at=? WHERE person_id=?", (D.now(), pid))
            stopped.append(e["email"])
            continue
        db.execute("DELETE FROM job WHERE person_id=?", (pid,))
        db.execute("DELETE FROM record_handle WHERE person_id=?", (pid,))
        db.execute("DELETE FROM notice_sent WHERE person_id=?", (pid,))
        db.execute("DELETE FROM roster_entry WHERE person_id=?", (pid,))
        cand = db.execute("SELECT id FROM roster_candidate WHERE person_id=?", (pid,)).fetchone()
        if cand:
            db.execute("UPDATE person SET kind='coauthor' WHERE id=?", (pid,))
            db.execute("UPDATE roster_candidate SET status='open' WHERE id=?", (cand["id"],))
        else:
            db.execute("DELETE FROM person WHERE id=?", (pid,))
        removed.append(e["email"])
    if not people or not db.execute("SELECT 1 FROM roster_entry WHERE addition_id=? AND listed_by='staff' AND active=1",
                                    (a["id"],)).fetchone():
        db.execute("UPDATE roster_addition SET withdrawn_at=?, withdrawn_by=?, withdrawn_reason=? WHERE id=? "
                   "AND withdrawn_at IS NULL", (D.now(), actor, reason, a["id"]))
    parts = []
    if removed:
        parts.append(f"{len(removed)} taken off the roster as if never added, since no pass had looked them up "
                     f"({', '.join(removed[:10])}{', ...' if len(removed) > 10 else ''})")
    if stopped:
        parts.append(f"{len(stopped)} set inactive: a pass had already looked them up, so their record stays and "
                     f"passes stop, as for anyone who leaves ({', '.join(stopped[:10])}"
                     f"{', ...' if len(stopped) > 10 else ''})")
    if kept:
        parts.append(f"{len(kept)} left as they are, because the institution's roster now lists them "
                     f"({', '.join(kept[:10])})")
    return (f"A{a['id']} withdrawn ({reason}): " + ("; ".join(parts) or "nobody left to take out") + "."), None


def read_csv(path) -> list[dict]:
    """An operator's list: a CSV with a header row naming any of FIELDS."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if rows and not {"name", "email"} <= set(rows[0]):
        raise ValueError("the CSV needs a header row with at least name and email")
    return [{k: v for k, v in r.items() if k in FIELDS and v} for r in rows]
