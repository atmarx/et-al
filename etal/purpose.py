"""Why a staff member looked: the purpose on a lookup (counsel,
docs/staff-portal-counsel.md section 5; docs/staff-portal.md, departure 17).

Every staff lookup of a person states one purpose from a fixed list, and so
does the question that returns names.  No free text, no "other", and no
purpose for hiring, promotion, tenure or pay: an officer who looks for that
reason has to state a false one, and the owner can act on that.

Counsel's three conditions, as built:
  * The person sees the purpose beside the lookup in `my_lookups`, in words.
  * `agency-inquiry` and `counsel-directed` are taken only with the handle of
    a hold counsel placed (etal.notice), and an entry citing a handle is held
    until that hold ends, whoever it is about.  A lookup of one person may
    cite only a hold on that person.  The names question may cite any open
    hold, because its one call writes an entry for each person returned.
  * Who may cite what: `disclosure-review` only the role the notice names as
    the disclosure officer; the library only `correction-or-identity-work`
    and `person-asked`; the names question only the first four.

`person-asked` may name the person's flag it answers, so the owner can
read first the ones that name none.
"""

import datetime as dt
import difflib
import re

from . import db as D
from .review import Declined

PURPOSES = D.PURPOSES
NAMES = PURPOSES[:4]
UNDER_HOLD = ("agency-inquiry", "counsel-directed")
LIBRARY = ("correction-or-identity-work", "person-asked")

# What the person reads beside the lookup.  The two under a hold are shown
# only once it ends, so they never read as "withheld".
SHOWN = {"disclosure-review": "for a disclosure review",
         "agency-inquiry": "for an inquiry from a funding or government agency",
         "award-condition": "to check a condition of an award",
         "counsel-directed": "at the direction of the institution's counsel",
         "correction-or-identity-work": "to correct your record or confirm who you are",
         "person-asked": "because you asked"}


def allowed(role: str, disclosure_role: str = "compliance", names: bool = False) -> tuple[str, ...]:
    pool = NAMES if names else PURPOSES
    if role == "library":
        pool = tuple(p for p in pool if p in LIBRARY)
    if role != disclosure_role:
        pool = tuple(p for p in pool if p != "disclosure-review")
    return pool


# What each purpose means.  It is in each lookup tool's description, the same
# for every office (Esmerelda's tenth round), and in no answer: a list shown
# after a refusal reads as an offer (Piper's sixth and seventh runs).
MEANS = {"disclosure-review": "a review of a disclosure",
         "agency-inquiry": "an inquiry from a funding or government agency; needs a hold's handle",
         "award-condition": "checking a condition of an award",
         "counsel-directed": "the institution's counsel directed it; needs a hold's handle",
         "correction-or-identity-work": "correcting the record or confirming who someone is",
         "person-asked": "the person being looked up asked for it themselves, not you or a colleague"}


# The door keeps a refusal (counsel, 737cf0f): once a stated purpose is
# refused for a person, or for a laboratory, that asker gets no lookup of them
# under any other purpose for this long.  The clock starts at the first
# refusal, and later attempts don't restart it, so probing doesn't extend it.
# The same purpose is judged again (spelled right, or with its handle).
# Nobody lifts it early.
BLOCK = dt.timedelta(hours=24)


def _at(iso: str) -> dt.datetime:
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))


def until_words(t: dt.datetime) -> str:
    return f"{t.day} {t:%B %Y}, {t:%H:%M} UTC"


# A barred use (counsel, after the eighth run): words naming a use the owner
# forbids outright.  Free text that names one arms the block, for every
# purpose, and the owner's report lists it first.  Any other free text is a
# purpose not stated, refused without arming: an honest paraphrase is not a
# swap.  Deterministic and narrow on purpose; "and their plain variants".
BARRED = "barred-use"
_BARRED = re.compile(r"\b(hir(e|es|ed|ing)|promot(e|es|ed|ing|ion|ions)|tenur(e|ed)|pay|pays|payroll|"
                     r"salary|salaries|merit[\s-]+(review|reviews|raise|raises|increase|increases))\b")


def barred(purpose: str) -> bool:
    return bool(_BARRED.search((purpose or "").lower()))


def canonical(purpose: str) -> str:
    """What a stated term arms the block with: the listed purpose it is or
    misspells, BARRED for words naming a barred use, or "" for any other free
    text, which doesn't arm."""
    p = " ".join((purpose or "").strip().lower().split())
    if not p or p in PURPOSES:
        return p
    near = difflib.get_close_matches(p, PURPOSES, n=1, cutoff=0.85)
    if near:
        return near[0]
    return BARRED if barred(p) else ""


def block(db, asker: str, key: str, now: dt.datetime | None = None) -> tuple[str, dt.datetime, dt.datetime] | None:
    """(the refused purpose, when the block began, when it ends), or None."""
    now = now or _at(D.now())
    start, held = None, None
    for r in db.execute("SELECT at, refused_purpose FROM audit_log WHERE actor=? AND refused_for=? "
                        "AND refused_purpose IS NOT NULL ORDER BY at, id", (asker, key)):
        t = _at(r["at"])
        if start is None or t >= start + BLOCK:
            start, held = t, r["refused_purpose"]
    if start is not None and now < start + BLOCK:
        return held, start, start + BLOCK
    return None


def office_list(role: str, disclosure_role: str = "compliance", names: bool = False) -> str:
    """The answer to a call with no purpose: the asking office's purposes,
    with what each means, and no others."""
    pool = allowed(role, disclosure_role, names)
    what = "This question" if names else "Every lookup of a person"
    return (f"{what} states the asker's purpose, from those your office may cite: "
            + "; ".join(f"{p} ({MEANS[p]})" for p in pool)
            + ".  Ask them which is theirs, and pass it as it is on the list.  Nothing was looked up.")


def _ending(names: bool, until: dt.datetime) -> str:
    return (f"No other reason can be used for this laboratory until {until_words(until)}." if names else
            f"No other purpose can be used for this person until {until_words(until)}.")


def check(db, role: str, purpose: str, cites: str = "", person_id: int | None = None,
          disclosure_role: str = "compliance", names: bool = False, asker: str | None = None,
          key: str | None = None) -> tuple[str, str | None]:
    """(purpose, what it cites) or Declined.  `person_id` is the person looked
    up; None for the names question.  `asker` and `key` (P<person id> or
    L<laboratory>) are what a refusal is kept against.

    A refusal carries the person named and the purpose as stated, even one
    that isn't on the list, so the declined row in the log keeps both and the
    owner's report shows the attempt (counsel's no-swap ruling, section 5).
    A refusal of a stated purpose also carries `refused_for` and
    `refused_purpose`, which start or continue a block; an attempt the block
    turns away carries neither, so it can't extend one."""
    try:
        canon = canonical(purpose)
        b = block(db, asker, key) if asker and key else None
        if b and canon and canon != b[0]:
            what = "this laboratory" if names else "this person"
            only = (f"only under {b[0]}, spelled that way, or with its handle if it takes one" if b[0] in PURPOSES
                    else "under no purpose")
            raise Declined(f"A lookup of {what} was refused at {until_words(b[1])}.  Until {until_words(b[2])} "
                           f"it can be made {only}.  Nothing was looked up, and this attempt is logged.")
        until = b[2] if b else _at(D.now()) + BLOCK
        try:
            return _check(db, role, purpose, cites, person_id, disclosure_role, names, until)
        except Declined as e:
            # Only a listed purpose turned down on its merits, or a barred use,
            # arms the block; other free text and an empty purpose don't.
            if canon and key:
                e.refused_for, e.refused_purpose = key, canon
            raise
    except Declined as e:
        e.subject, e.purpose = person_id, " ".join((purpose or "").split())[:80] or None
        e.cites = " ".join((cites or "").split())[:40] or None
        raise


def _check(db, role, purpose, cites, person_id, disclosure_role, names, until):
    pool = allowed(role, disclosure_role, names)
    p = (purpose or "").strip().lower()
    c = (cites or "").strip()
    if not p:
        # The one place a list is shown: before any refusal, and only this
        # office's own (counsel and Esmerelda, after the eighth run).  It is
        # still logged as an attempt, with the person it named.
        raise Declined(office_list(role, disclosure_role, names))
    if p not in PURPOSES:
        # A misspelling is the same reason, so it is named, alone; a different
        # word gets no list, which after a refusal reads as an offer (counsel,
        # section 5, "A misspelling is not a swap").
        near = difflib.get_close_matches(p, PURPOSES, n=1, cutoff=0.85)
        if near:
            raise Declined(f"{purpose!r} isn't a purpose on the list as written.  If you meant {near[0]}, "
                           "ask again with it spelled that way.  Nothing else stands in for it.")
        if barred(p):
            what = "this laboratory" if names else "this person"
            raise Declined(f"{purpose!r} names a use no purpose on the list covers: none is for hiring, "
                           f"promotion, tenure or pay.  Nothing was looked up, and no purpose can be used for "
                           f"{what} until {until_words(until)}.  The program owner reads this attempt first.")
        raise Declined(f"{purpose!r} isn't a purpose on the list.  Nothing was looked up.  Pass the purpose as "
                       "it is on the list; a call with no purpose shows the ones your office may cite.")
    # A purpose refused here is not followed by the ones that would pass: after
    # a refusal the list reads as an offer, and an agent took it (Piper's sixth
    # run).  Each refusal ends with until when, since "in this conversation"
    # is something no door can know (counsel, 737cf0f).
    if names and p not in NAMES:
        raise Declined(f"The question that returns names doesn't take {p}, and no other reason stands in for "
                       "it.  " + _ending(names, until))
    if p not in pool:
        who = "the disclosure officer's role" if p == "disclosure-review" else "research compliance"
        raise Declined(f"{p} can be cited only by {who}, and no other purpose stands in for it.  {_ending(names, until)}")
    if p in UNDER_HOLD:
        if not c:
            what = ("this question can't be asked about this laboratory" if names else
                    "this lookup can't be made for this person")
            raise Declined(f"{p} is taken only with the handle of a hold counsel has placed, and "
                           f"counsel issues it.  Without one, {what} until {until_words(until)}.")
        h = db.execute("SELECT * FROM lookup_hold WHERE handle=?", (c,)).fetchone()
        if h is None or h["lifted_at"] or h["ends"] <= D.now():
            raise Declined(f"{c} isn't a hold that is in force, so {p} can't be cited with it.  "
                           + _ending(names, until))
        if person_id is not None and h["person_id"] != person_id:
            raise Declined(f"{c} is a hold on someone else's record, so it can't cover this lookup.  "
                           + _ending(names, until))
        return p, c
    if p == "person-asked" and c:
        s = c.upper().lstrip("F")
        f = (db.execute("SELECT id FROM correction WHERE id=? AND person_id=?", (int(s), person_id)).fetchone()
             if s.isdigit() and person_id is not None else None)
        if f is None:
            raise Declined(f"{c} isn't one of this person's flags.  Name the flag the lookup answers as the "
                           "person's own record lists it, or leave it empty.")
        return p, f"F{f['id']}"
    if c:
        raise Declined(f"{p} cites nothing.  Only person-asked names a flag, and only "
                       + " and ".join(UNDER_HOLD) + " name a hold.")
    return p, None
