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

The owner opens this through a door of their own (rn.desk, the owner door),
and each reading is logged under their name.  An operator can still run it
(`python -m rn.cli lookups`), and the report then says so, and that run is
logged too.
"""

from collections import Counter

from . import db as D
from .notice import oversight, release_of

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


def lookup_log(db, start: str, end: str, now: str | None = None, reader: str | None = None) -> str:
    """Every staff call in [start, end) that answered, oldest first.
    `reader` is the owner reading through their door; None is an operator."""
    now = now or D.now()
    rows = db.execute("SELECT a.at, a.actor, a.role, a.door, a.tool, a.subject_person_id, a.purpose, a.cites, "
                      "r.name, r.email FROM audit_log a LEFT JOIN roster_entry r ON r.person_id=a.subject_person_id "
                      "WHERE a.outcome='answered' AND a.role IN ('compliance','library') AND a.at>=? AND a.at<? "
                      "ORDER BY a.at, a.id", (start, end)).fetchall()
    out, first, held, by = [], [], 0, Counter()
    for r in rows:
        when = r["at"][:16].replace("T", " ")
        office = OFFICE.get(r["role"], r["role"])
        if r["subject_person_id"] is not None or r["cites"]:
            release = release_of(db, r["subject_person_id"], r["at"], r["cites"])
            if release and release > now:
                held += 1
                out.append(f"- {when} · {office} · held")
                continue
        by[(office, _what(r))] += 1
        about = (f"{r['name']} ({r['email']})" if r["name"] else
                 "no one person" if r["subject_person_id"] is None else f"person {r['subject_person_id']}")
        why = ""
        if r["purpose"]:
            why = f" · {r['purpose']}" + (f" ({r['cites']})" if r["cites"] else
                                          ", naming no flag" if r["purpose"] == "person-asked" else "")
        line = f"- {when} · {office} · {r['actor']} · {r['tool']} on the {r['door']} door · {about}{why}"
        out.append(line)
        if r["purpose"] == "person-asked" and not r["cites"]:
            first.append(line)
    o = oversight(db)
    made = (f"Read through the owner's door by {reader}.  This reading is logged." if reader else
            "Made by an operator's command (rn.cli lookups), not read through the owner's door.  "
            "The run is logged.")
    head = [f"The lookup log from {start} to {end}: {len(rows)} entr{'y' if len(rows) == 1 else 'ies'}, "
            f"{held} of them held.",
            made,
            f"Holds: {o['active']} active" + (f", the oldest {o['oldest_days']} days old." if o["active"] else "."),
            "", "By office and purpose"]
    head += [f"- {office} · {what}: {n}" for (office, what), n in sorted(by.items())] or ["- None."]
    head.append(f"- Held, not counted by office or purpose until the hold ends: {held}")
    if first:
        head += ["", f"person-asked, naming no flag ({len(first)}), to read first"] + first
    # Refused attempts: nothing was opened, but what was stated and about whom
    # is the owner's to see (counsel's no-swap ruling).  Under a hold, held.
    tried = db.execute("SELECT a.at, a.actor, a.role, a.tool, a.subject_person_id, a.purpose, a.cites, r.name, "
                       "r.email FROM audit_log a LEFT JOIN roster_entry r ON r.person_id=a.subject_person_id "
                       "WHERE a.outcome='declined' AND a.role IN ('compliance','library') AND a.at>=? AND a.at<? "
                       "AND a.tool IN ('person_summary','collaborators','who_published_with') ORDER BY a.at, a.id",
                       (start, end)).fetchall()
    refused = []
    for r in tried:
        when, office = r["at"][:16].replace("T", " "), OFFICE.get(r["role"], r["role"])
        if r["subject_person_id"] is not None:
            release = release_of(db, r["subject_person_id"], r["at"])
            if release and release > now:
                refused.append(f"- {when} · {office} · held")
                continue
        about = f"{r['name']} ({r['email']})" if r["name"] else "no one person named"
        stated = f"stated {r['purpose']!r}" if r["purpose"] else "no purpose stated"
        refused.append(f"- {when} · {office} · {r['actor']} · {r['tool']} · {about} · {stated}"
                       + (f" with {r['cites']}" if r["cites"] else ""))
    tail_refused = ["", f"Refused attempts ({len(refused)}): the tool said no and opened nothing"] + (
        refused or ["- None."])
    readings = db.execute("SELECT at, actor, role FROM audit_log WHERE tool IN ('lookup_log','lookups') "
                          "AND at>=? AND at<? ORDER BY at, id", (start, end)).fetchall()
    tail = ["", "Readings of this log in the period"] + (
        [f"- {x['at'][:16].replace('T', ' ')} · {x['actor']} ({'owner' if x['role'] == 'owner' else 'operator'})"
         for x in readings] or ["- None before this one."])
    return "\n".join(head + ["", "A held entry shows its date and office only.  It shows in full once its hold "
                                 "ends.", ""] + (out or ["- Nothing in this period."]) + tail_refused + tail)
