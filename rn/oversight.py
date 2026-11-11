"""What the program owner reads each quarter: the lookup log, and the two
numbers about holds (staff-portal-counsel.md, sections 2 and 5).

The owner reads the log, not the record.  An entry under a hold shows as
"held", with its date and office and nothing else, until the hold ends:
section 2's "counts, never whose".  When the hold ends, the entry shows in
full in the next reading, with its real date.

This is an operator's report today (`python -m rn.cli lookups`).  No door
serves it, because the owner holds no door; whether one should is open.
"""

from . import db as D
from .notice import oversight, release_of

OFFICE = {"compliance": "research compliance", "library": "the library"}


def lookup_log(db, start: str, end: str, now: str | None = None) -> str:
    """Every staff call in [start, end) that answered, oldest first."""
    now = now or D.now()
    rows = db.execute("SELECT a.at, a.actor, a.role, a.door, a.tool, a.subject_person_id, r.name, r.email "
                      "FROM audit_log a LEFT JOIN roster_entry r ON r.person_id=a.subject_person_id "
                      "WHERE a.outcome='answered' AND a.role IN ('compliance','library') AND a.at>=? AND a.at<? "
                      "ORDER BY a.at, a.id", (start, end)).fetchall()
    out, held = [], 0
    for r in rows:
        when = r["at"][:16].replace("T", " ")
        office = OFFICE.get(r["role"], r["role"])
        if r["subject_person_id"] is not None:
            release = release_of(db, r["subject_person_id"], r["at"])
            if release and release > now:
                held += 1
                out.append(f"- {when} · {office} · held")
                continue
        about = (f"{r['name']} ({r['email']})" if r["name"] else
                 "no one person" if r["subject_person_id"] is None else f"person {r['subject_person_id']}")
        out.append(f"- {when} · {office} · {r['actor']} · {r['tool']} on the {r['door']} door · {about}")
    o = oversight(db)
    head = [f"The lookup log from {start} to {end}: {len(rows)} entr{'y' if len(rows) == 1 else 'ies'}, "
            f"{held} of them held.",
            f"Holds: {o['active']} active" + (f", the oldest {o['oldest_days']} days old." if o["active"] else "."),
            "A held entry shows its date and office only.  It shows in full once its hold ends.", ""]
    return "\n".join(head + (out or ["- Nothing in this period."]))
