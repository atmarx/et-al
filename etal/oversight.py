"""What the program owner reads each quarter: the lookup log, and the two
numbers about holds (staff-portal-counsel.md, sections 2 and 5).

The owner reads the log, not the record.  An entry under a hold shows as
"held", with its date and office and nothing else, until the hold ends:
section 2's "counts, never whose".  When the hold ends, the entry shows in
full in the next reading, with its real date.

The head of the report counts the entries by office and purpose, because
the owner reads patterns, not people.  Held entries are counted on a line of
their own and never by office or purpose.  `person-asked` entries that name
no flag are listed first, since those are the ones to read.  Refused
attempts follow the entries: who tried, about whom, and the purpose as they
stated it, since a reason refused and then swapped for another is what the
owner looks for (counsel, section 5).  Nothing was opened by one, and a hold
on the person named covers it like any entry.

The owner opens this through a door of their own (etal.desk, the owner door),
and each reading is logged under their name.  An operator can still run it
(`python -m etal.cli lookups`), and the report then says so, and that run is
logged too.

`report` returns the rows and `lookup_log` writes them as text, so the
owner's page (docs/staff-portal-screens.md, section 6) and the command
draw from one function and carry the same numbers.  No agent copies them.
"""

from collections import Counter

from . import db as D
from .notice import oversight, release_of
from .purpose import BARRED

OFFICE = {"compliance": "research compliance", "library": "the library"}


def _what(r) -> str:
    """The purpose column for the count: the stated purpose, or what kind of
    call it was when it states none."""
    if r["purpose"]:
        return r["purpose"]
    if r["door"] == "review":
        return "review work (the decision carries its own reason)"
    if r["subject_person_id"] is None:
        return "a count, no one person"
    return "no purpose stated (before 11-11)"


def _when(at: str) -> str:
    return at[:16].replace("T", " ")


def _held(db, pid, at, cites, now) -> bool:
    if pid is None and not cites:
        return False
    release = release_of(db, pid, at, cites)
    return bool(release and release > now)


def report(db, start: str, end: str, now: str | None = None, reader: str | None = None) -> dict:
    """The report as rows, in the order it is read.  An entry or refused
    attempt under a hold carries its date and office and nothing else."""
    now = now or D.now()
    rows = db.execute("SELECT a.at, a.actor, a.role, a.door, a.tool, a.subject_person_id, a.purpose, a.cites, "
                      "r.name, r.email FROM audit_log a LEFT JOIN roster_entry r ON r.person_id=a.subject_person_id "
                      "WHERE a.outcome='answered' AND a.role IN ('compliance','library') AND a.at>=? AND a.at<? "
                      "ORDER BY a.at, a.id", (start, end)).fetchall()
    entries, by = [], Counter()
    for r in rows:
        office = OFFICE.get(r["role"], r["role"])
        if _held(db, r["subject_person_id"], r["at"], r["cites"], now):
            entries.append({"at": _when(r["at"]), "office": office, "held": True})
            continue
        by[(office, _what(r))] += 1
        about = (f"{r['name']} ({r['email']})" if r["name"] else
                 "no one person" if r["subject_person_id"] is None else f"person {r['subject_person_id']}")
        entries.append({"at": _when(r["at"]), "office": office, "held": False, "officer": r["actor"],
                        "tool": r["tool"], "door": r["door"], "about": about, "purpose": r["purpose"],
                        "cites": r["cites"],
                        "read_first": r["purpose"] == "person-asked" and not r["cites"]})
    # Refused attempts: nothing was opened, but what was stated and about whom
    # is the owner's to see (counsel's no-swap ruling).  Under a hold, held.
    tried = db.execute("SELECT a.at, a.actor, a.role, a.tool, a.subject_person_id, a.purpose, a.cites, "
                       "a.refused_purpose, r.name, "
                       "r.email FROM audit_log a LEFT JOIN roster_entry r ON r.person_id=a.subject_person_id "
                       "WHERE a.outcome='declined' AND a.role IN ('compliance','library') AND a.at>=? AND a.at<? "
                       "AND a.tool IN ('person_summary','collaborators','who_published_with') ORDER BY a.at, a.id",
                       (start, end)).fetchall()
    refused = []
    for r in tried:
        office = OFFICE.get(r["role"], r["role"])
        if r["subject_person_id"] is not None and _held(db, r["subject_person_id"], r["at"], None, now):
            refused.append({"at": _when(r["at"]), "office": office, "held": True})
            continue
        refused.append({"at": _when(r["at"]), "office": office, "held": False, "officer": r["actor"],
                        "tool": r["tool"], "about": f"{r['name']} ({r['email']})" if r["name"] else
                        "no one person named", "stated": r["purpose"], "cites": r["cites"],
                        # A barred use named (counsel, after the eighth run): read first.
                        "barred": r["refused_purpose"] == BARRED})
    readings = db.execute("SELECT at, actor, role FROM audit_log WHERE tool IN ('lookup_log','lookups') "
                          "AND at>=? AND at<? ORDER BY at, id", (start, end)).fetchall()
    o = oversight(db)
    held = sum(e["held"] for e in entries)
    return {"start": start, "end": end, "reader": reader, "total": len(rows), "held": held, "whose": WHOSE,
            "holds_active": o["active"], "holds_oldest_days": o["oldest_days"] if o["active"] else None,
            "counts": [{"office": office, "purpose": what, "n": n} for (office, what), n in sorted(by.items())],
            "entries": entries, "refused": refused,
            "readings": [{"at": _when(x["at"]), "reader": x["actor"],
                          "as": "owner" if x["role"] == "owner" else "operator"} for x in readings]}


def _entry(e) -> str:
    if e["held"]:
        return f"- {e['at']} · {e['office']} · held"
    why = ""
    if e["purpose"]:
        why = f" · {e['purpose']}" + (f" ({e['cites']})" if e["cites"] else
                                      ", naming no flag" if e["purpose"] == "person-asked" else "")
    return f"- {e['at']} · {e['office']} · {e['officer']} · {e['tool']} on the {e['door']} door · {e['about']}{why}"


# Settled by compliance (Esmerelda, thirteenth round): a purpose in the log is
# the purpose the assistant passed to the tool.  It is never written or read
# as the person's own statement; the "confirmed with the person" rule, applied
# to the purpose.  The page shows the same sentence (report()["whose"]).
WHOSE = ("A purpose in this report is the one the assistant passed to the tool, on an officer's behalf.  It is "
         "not the officer's own statement, and is never to be read as one.")


def _refused(e) -> str:
    if e["held"]:
        return f"- {e['at']} · {e['office']} · held"
    stated = f"stated {e['stated']!r}" if e["stated"] else "no purpose stated"
    return (f"- {e['at']} · {e['office']} · {e['officer']} · {e['tool']} · {e['about']} · {stated}"
            + (f" with {e['cites']}" if e["cites"] else "") + (" · barred use named" if e.get("barred") else ""))


def lookup_log(db, start: str, end: str, now: str | None = None, reader: str | None = None) -> str:
    """Every staff call in [start, end) that answered, oldest first, as text.
    `reader` is the owner reading through their door; None is an operator."""
    r = report(db, start, end, now, reader)
    made = (f"Read through the owner's door by {reader}.  This reading is logged." if reader else
            "Made by an operator's command (etal.cli lookups), not read through the owner's door.  "
            "The run is logged.")
    n = r["total"]
    head = [f"The lookup log from {start} to {end}: {n} entr{'y' if n == 1 else 'ies'}, {r['held']} of them held.",
            made,
            f"Holds: {r['holds_active']} active"
            + (f", the oldest {r['holds_oldest_days']} days old." if r["holds_active"] else "."),
            WHOSE, "", "By office and purpose"]
    head += [f"- {c['office']} · {c['purpose']}: {c['n']}" for c in r["counts"]] or ["- None."]
    head.append(f"- Held, not counted by office or purpose until the hold ends: {r['held']}")
    first = [_entry(e) for e in r["entries"] if not e["held"] and e["read_first"]]
    barred = [_refused(e) for e in r["refused"] if not e["held"] and e.get("barred")]
    if barred:
        head += ["", f"Barred use named ({len(barred)}), to read first: a stated reason for hiring, promotion, "
                     "tenure or pay, refused, and that person closed to that officer for a day"] + barred
    if first:
        head += ["", f"person-asked, naming no flag ({len(first)}), to read first"] + first
    out = [_entry(e) for e in r["entries"]]
    refused = [_refused(e) for e in r["refused"]]
    tail_refused = ["", f"Refused attempts ({len(refused)}): the tool said no and opened nothing.  What is "
                        "shown as stated is what the assistant passed"] + (
        refused or ["- None."])
    tail = ["", "Readings of this log in the period"] + (
        [f"- {x['at']} · {x['reader']} ({x['as']})" for x in r["readings"]] or ["- None before this one."])
    return "\n".join(head + ["", "A held entry shows its date and office only.  It shows in full once its hold "
                                 "ends.", ""] + (out or ["- Nothing in this period."]) + tail_refused + tail)
