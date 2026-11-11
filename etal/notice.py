"""The notice record and the hold on the lookup log.  Operator only: no tool
on any door reaches anything here except to read it.

The notice (docs/staff-portal-counsel.md, section 1; staff-portal.md,
departure 10).  The page itself is public and the same for everyone; what
the system keeps is which version each roster member was sent, and when.
A person with no notice on record gets no first pass.

The hold (counsel, section 2).  Counsel places one, in writing, naming a
person's record and a start date.  A named administrator carries it out
here, outside the chat.  The two must be different people.  It delays when
a lookup entry is *seen* by the person; every entry is written at once,
with its true time, and the hold never touches whether it exists.  The
period is fixed, at most HOLD_DAYS, renewable by counsel, and "until
further notice" is not a period, so there is no way to ask for one.
"""

import secrets
from datetime import date, datetime, timedelta, timezone

from . import db as D


# ---- the notice -------------------------------------------------------------------------

def add_version(db, version: int, dated: str, by: str, url: str = "") -> dict:
    date.fromisoformat(dated)
    last = db.execute("SELECT max(version) v, max(dated) d FROM notice_version").fetchone()
    if last["v"] is not None and version != last["v"] + 1:
        raise ValueError(f"the next notice version is {last['v'] + 1}")
    if last["d"] and dated < last["d"]:
        raise ValueError(f"version {version} can't be dated before version {last['v']} ({last['d']})")
    db.execute("INSERT INTO notice_version (version, dated, url, added_by, added_at) VALUES (?,?,?,?,?)",
               (version, dated, url or None, by, D.now()))
    return {"version": version, "dated": dated}


def record_sent(db, version: int, emails: list[str] | None, by: str) -> dict:
    """Who was sent `version`.  `emails` None means every active roster member."""
    if not db.execute("SELECT 1 FROM notice_version WHERE version=?", (version,)).fetchone():
        raise ValueError(f"there is no notice version {version}; add it first")
    if emails is None:
        rows = db.execute("SELECT person_id, email FROM roster_entry WHERE active=1").fetchall()
    else:
        rows = []
        for e in emails:
            r = db.execute("SELECT person_id, email FROM roster_entry WHERE email=?", (e.strip().lower(),)).fetchone()
            if r is None:
                raise ValueError(f"{e} isn't on the roster")
            rows.append(r)
    n = 0
    for r in rows:
        n += db.execute("INSERT OR IGNORE INTO notice_sent (person_id, version, sent_at, by) VALUES (?,?,?,?)",
                        (r["person_id"], version, D.now(), by)).rowcount
    return {"version": version, "recorded": n, "already": len(rows) - n}


def has_notice(db, person_id: int) -> bool:
    return db.execute("SELECT 1 FROM notice_sent WHERE person_id=?", (person_id,)).fetchone() is not None


def latest_sent(db, person_id: int):
    return db.execute("SELECT version, sent_at FROM notice_sent WHERE person_id=? ORDER BY version DESC LIMIT 1",
                      (person_id,)).fetchone()


# ---- the hold ----------------------------------------------------------------------------

def _two_people(counsel: str, executor: str) -> None:
    if not counsel.strip():
        raise ValueError("a hold is counsel's instruction: name counsel")
    if counsel.strip().lower() == executor.strip().lower():
        raise ValueError("the person carrying out a hold can't be the counsel who instructed it")


def _days(days: int) -> int:
    if not 1 <= int(days) <= D.HOLD_DAYS:
        raise ValueError(f"a hold runs for a fixed period of 1 to {D.HOLD_DAYS} days; there is no open-ended hold")
    return int(days)


def place(db, email: str, counsel: str, executor: str, starts: str, days: int = D.HOLD_DAYS) -> dict:
    _two_people(counsel, executor)
    start = date.fromisoformat(starts)
    r = db.execute("SELECT person_id FROM roster_entry WHERE email=?", (email.strip().lower(),)).fetchone()
    if r is None:
        raise ValueError(f"{email} isn't on the roster")
    ends = (start + timedelta(days=_days(days))).isoformat() + "T00:00:00Z"
    handle = "H-" + secrets.token_hex(4)
    hid = db.execute("INSERT INTO lookup_hold (handle, person_id, starts, ends) VALUES (?,?,?,?)",
                     (handle, r["person_id"], start.isoformat() + "T00:00:00Z", ends)).lastrowid
    db.execute("INSERT INTO hold_event (hold_id, at, action, counsel, executor, ends) VALUES (?,?,?,?,?,?)",
               (hid, D.now(), "place", counsel, executor, ends))
    return {"handle": handle, "starts": start.isoformat(), "ends": ends[:10]}


def _hold(db, handle: str):
    h = db.execute("SELECT * FROM lookup_hold WHERE handle=?", (handle,)).fetchone()
    if h is None:
        raise ValueError(f"no hold {handle}")
    if h["lifted_at"] or h["ends"] <= D.now():
        raise ValueError(f"hold {handle} has already ended")
    return h


def renew(db, handle: str, counsel: str, executor: str, days: int = D.HOLD_DAYS) -> dict:
    _two_people(counsel, executor)
    h = _hold(db, handle)
    end = datetime.strptime(h["ends"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(days=_days(days))
    ends = end.strftime("%Y-%m-%dT%H:%M:%SZ")
    db.execute("UPDATE lookup_hold SET ends=? WHERE id=?", (ends, h["id"]))
    db.execute("INSERT INTO hold_event (hold_id, at, action, counsel, executor, ends) VALUES (?,?,?,?,?,?)",
               (h["id"], D.now(), "renew", counsel, executor, ends))
    return {"handle": handle, "ends": ends[:10]}


def lift(db, handle: str, counsel: str, executor: str) -> dict:
    _two_people(counsel, executor)
    h = _hold(db, handle)
    at = D.now()
    db.execute("UPDATE lookup_hold SET lifted_at=? WHERE id=?", (at, h["id"]))
    db.execute("INSERT INTO hold_event (hold_id, at, action, counsel, executor, ends) VALUES (?,?,?,?,?,?)",
               (h["id"], at, "lift", counsel, executor, at))
    return {"handle": handle, "lifted": at}


def oversight(db) -> dict:
    """The owner's quarterly two numbers: how many holds are active and how
    old the oldest is.  Never whose."""
    rows = db.execute("SELECT starts FROM lookup_hold WHERE lifted_at IS NULL AND ends > ?", (D.now(),)).fetchall()
    oldest = min((r["starts"] for r in rows), default=None)
    days = ((datetime.now(timezone.utc) - datetime.strptime(oldest, "%Y-%m-%dT%H:%M:%SZ")
             .replace(tzinfo=timezone.utc)).days if oldest else 0)
    return {"active": len(rows), "oldest_days": days}


def release_of(db, person_id: int, at: str, cites: str | None = None) -> str | None:
    """When an entry made at `at` about this person becomes visible to them:
    None if no hold covers it, otherwise the hold's release time (which may
    be in the past, for an entry already released).  An entry that cites a
    hold's handle (agency-inquiry, counsel-directed) is held until that hold
    ends, whoever it is about (etal.purpose)."""
    out = None
    if cites and cites.startswith("H-"):
        h = db.execute("SELECT ends, lifted_at FROM lookup_hold WHERE handle=?", (cites,)).fetchone()
        if h is not None and at < (h["lifted_at"] or h["ends"]):
            out = h["lifted_at"] or h["ends"]
    for h in db.execute("SELECT starts, ends, lifted_at FROM lookup_hold WHERE person_id=?", (person_id,)):
        release = h["lifted_at"] or h["ends"]
        if h["starts"] <= at < release:
            out = max(out or release, release)
    return out
