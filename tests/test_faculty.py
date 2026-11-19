"""The faculty door (My Et Al), the notice record, the hold on the
lookup log, and what removal does to the sources' stored replies."""

import inspect
import json
import re
import time

import pytest

from etal import db as D
from etal import faculty, notice
from etal.auth import Gate, Refused
from etal.desk import Desk
from etal.faculty import CANNOT_SHOW, delay_sentence
from etal.retention import REDACTED
from etal.review import withdraw_person

ROLES = {"compliance": {"group": "g-compliance", "doors": ["read", "review"]},
         "library": {"group": "g-library", "doors": ["read", "review"]}}
OFFICER, LIBRARIAN = "officer@example.edu", "librarian@example.edu"
FERN, HAZE = "fern.example@example.edu", "haze.placeholder@example.edu"


class Groups:
    def members(self, gid):
        return {"g-compliance": {OFFICER}, "g-library": {LIBRARIAN}}.get(gid, set())


def H(email, door="faculty"):
    """A verified token's claims for this person.  The door, and the token
    it rode on, were checked before the desk is reached (etal.resource;
    tests/test_contract.py tests that layer over HTTP)."""
    return {"email": email, "email_verified": True}


@pytest.fixture
def fac(rig):
    assert rig.run_pass()["status"] == "done"

    def on_roster(e):
        return rig.conn.execute("SELECT 1 FROM roster_entry WHERE email=? AND active=1", (e,)).fetchone() is not None
    gate = Gate(ROLES, Groups(), on_roster, contact="compliance@example.edu")
    kw = {"link_base": "http://campus/record", "constructed": True}
    rig.faculty = Desk(rig.db_path, gate, "faculty", **kw)
    rig.read = Desk(rig.db_path, gate, "read", **kw)
    rig.review = Desk(rig.db_path, gate, "review", **kw)
    return rig


# ---- the record ----------------------------------------------------------------------------

def test_the_record_is_the_callers_own_and_says_where_each_line_comes_from(fac, index):
    text = fac.faculty.my_record(H(FERN))
    assert text.startswith("Your own record, Fern Example (fern.example@example.edu).  This door shows no one else's.")
    assert text.splitlines()[1].startswith("In short: ")
    assert "Your identity is settled by the ORCID the roster gives." in text
    assert "You were sent notice version 1 on" in text
    for h in ("I1", "C1", "P1"):
        assert re.search(rf"^- {h} ", text, re.M), h
    assert "The country is the institution's, never a person's." in text
    assert "library-curated: a librarian asserted it" in text
    # The profile's identifier keeps who curated it, though deposits name it too.
    assert re.search(r"^- I\d Campus library author profile \S+ · library-curated: a librarian asserted it \(",
                     text, re.M)
    assert delay_sentence() in text
    assert text.rstrip().endswith("every person, institution and paper on this portal is invented.")
    # Only this person: no other roster member's email or record.
    others = [p["email"] for k, p in index["people"].items() if p.get("home") and p["email"] != FERN]
    assert not any(o in text for o in others)
    # The record is theirs, so titles show, unlike the staff doors.
    title = fac.conn.execute("SELECT w.title FROM work w JOIN claim_authorship a ON a.work_id=w.id WHERE "
                             "a.person_id=? AND w.title IS NOT NULL ORDER BY w.year DESC LIMIT 1",
                             (fac.person(FERN),)).fetchone()[0]
    assert title in fac.faculty.my_record(H(FERN), "papers")


def test_there_is_no_way_to_name_anyone_else(fac):
    for tool in ("my_record", "my_lookups", "confirm_my_orcid", "flag_error"):
        params = set(inspect.signature(getattr(Desk, tool)).parameters) - {"self", "caller"}
        assert not params & {"person", "email", "who"}, tool
    with pytest.raises(Refused, match="roster doesn't list you"):
        fac.faculty.my_record(H("outsider@example.edu"))
    # A faculty member signed in opens no staff door: the role check, whatever
    # the token's audience (tests/test_contract.py has the audience).
    with pytest.raises(Refused):
        fac.read.person_summary(H(FERN), FERN, purpose="correction-or-identity-work")


def test_long_sections_page_and_handles_name_the_line_seen(fac):
    whole = fac.faculty.my_record(H(FERN), "co-authors")
    assert re.search(r"^- C1 .* · \d+ shared papers? · ", whole, re.M)
    n = fac.conn.execute("SELECT count(*) FROM record_handle WHERE person_id=? AND handle LIKE 'C%'",
                         (fac.person(FERN),)).fetchone()[0]
    short = fac.faculty.my_record(H(FERN))
    if n > 5:
        assert f'and {n - 5} more.  Ask for "co-authors"' in short
    assert "isn't a part of the record" in fac.faculty.my_record(H(FERN), "everything about my rivals")


# ---- lookups and the hold -----------------------------------------------------------------

def test_lookups_name_the_office_never_the_person(fac):
    fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    fac.read.collaborators(H(LIBRARIAN, "read"), FERN, purpose="correction-or-identity-work")
    text = fac.faculty.my_lookups(H(FERN))
    assert text.startswith("2 lookups of your record this year, 2 in all.")
    assert "research compliance · looked at your record summary" in text
    assert "the library · looked at your co-authors" in text
    assert OFFICER not in text and LIBRARIAN not in text
    assert CANNOT_SHOW in text
    again = fac.faculty.my_lookups(H(FERN))
    assert "New since you last asked" in again and ": 0 entries" in again
    # A person's own calls are not lookups of their record.
    assert "Looked at 2 times this year." in fac.faculty.my_record(H(FERN))


def test_a_hold_delays_what_the_person_sees_and_never_whether_it_exists(fac):
    today = D.now()[:10]
    with pytest.raises(ValueError, match="can't be the counsel"):
        notice.place(fac.conn, FERN, "admin", "admin", today)
    for days in (0, D.HOLD_DAYS + 1):
        with pytest.raises(ValueError, match="fixed period"):
            notice.place(fac.conn, FERN, "counsel", "admin", today, days)
    before = fac.faculty.my_lookups(H(FERN))
    h = notice.place(fac.conn, FERN, "counsel", "admin", today, 30)
    fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    entries = fac.conn.execute("SELECT count(*) FROM audit_log WHERE subject_person_id=? AND role='compliance'",
                               (fac.person(FERN),)).fetchone()[0]
    assert entries == 1                                   # written at once
    during = fac.faculty.my_lookups(H(FERN))
    assert during.startswith("0 lookups of your record this year, 0 in all.")
    assert CANNOT_SHOW in during and CANNOT_SHOW in before   # the same sentence, hold or not (counsel, 737cf0f)
    assert "Looked at 0 times this year." in fac.faculty.my_record(H(FERN))
    # Compliance sees the chip; the library sees no hold.
    assert f"under hold {h['handle']}" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    assert "hold" not in fac.read.person_summary(H(LIBRARIAN, "read"), FERN, purpose="correction-or-identity-work").lower()
    assert notice.oversight(fac.conn) == {"active": 1, "oldest_days": 0}
    time.sleep(1.1)
    notice.lift(fac.conn, h["handle"], "counsel", "admin")
    after = fac.faculty.my_lookups(H(FERN))
    assert "after a delay counsel set" in after
    new = after.split("All entries")[0]
    assert "New since you last asked" in new and "after a delay counsel set" in new
    assert "counsel" not in after.replace("counsel set", "").replace("counsel directs", "")
    events = [r[0] for r in fac.conn.execute("SELECT action FROM hold_event ORDER BY id")]
    assert events == ["place", "lift"]


# ---- the notice -----------------------------------------------------------------------------

def test_no_first_pass_without_a_notice_on_record(rig):
    pid = rig.person(HAZE)
    rig.conn.execute("DELETE FROM notice_sent WHERE person_id=?", (pid,))
    p = rig.worker.start_pass()
    job = rig.conn.execute("SELECT status, reason FROM job WHERE pass_id=? AND person_id=?", (p, pid)).fetchone()
    assert job["status"] == "skipped" and "no notice on record" in job["reason"]
    with pytest.raises(ValueError, match="next notice version is 2"):
        notice.add_version(rig.conn, 3, "2026-12-01", "test")
    with pytest.raises(ValueError, match="dated before"):
        notice.add_version(rig.conn, 2, "2026-10-01", "test")
    notice.add_version(rig.conn, 2, "2026-12-01", "test")
    assert notice.record_sent(rig.conn, 2, [HAZE], "test")["recorded"] == 1
    assert notice.latest_sent(rig.conn, pid)["version"] == 2


# ---- confirm_my_orcid ---------------------------------------------------------------------------

def test_an_orcid_the_person_supplies_settles_their_identity(fac, index):
    pid = fac.person(HAZE)
    text = fac.faculty.my_record(H(HAZE))
    assert "Your identity isn't settled" in text and "Supplying your ORCID here settles it." in text
    open_before = fac.conn.execute("SELECT count(*) FROM identity_candidate WHERE person_id=? AND status='open'",
                                   (pid,)).fetchone()[0]
    assert open_before
    assert "isn't an ORCID" in fac.faculty.confirm_my_orcid(H(HAZE), "0009-9912-1436-3439")   # bad check digit
    # Someone else's ORCID: the campus library's profile under it carries another name.
    fern_orcid = index["people"]["r-fern"]["orcid"]
    assert "queued" in fac.faculty.confirm_my_orcid(H(HAZE), fern_orcid)
    fac.worker.run_queued()
    assert "carries a different name" in fac.faculty.my_record(H(HAZE))
    assert not fac.conn.execute("SELECT 1 FROM claim_identifier WHERE person_id=? AND source='self'",
                                (pid,)).fetchone()
    # Their own.
    mine = index["people"]["r-haze"]["orcid"]
    assert "queued" in fac.faculty.confirm_my_orcid(H(HAZE), f"https://orcid.org/{mine}")
    assert "already waiting" in fac.faculty.confirm_my_orcid(H(HAZE), mine)
    fac.worker.run_queued()
    text = fac.faculty.my_record(H(HAZE))
    assert "Your identity is settled by the ORCID you supplied." in text
    assert re.search(r"In short: [1-9]\d* papers?", text), text.splitlines()[0]
    assert not fac.conn.execute("SELECT count(*) FROM identity_candidate WHERE person_id=? AND status='open'",
                                (pid,)).fetchone()[0]
    assert "supplied by the person" in fac.read.person_summary(H(OFFICER, "read"), HAZE, purpose="correction-or-identity-work")
    assert "Nothing to do" in fac.faculty.confirm_my_orcid(H(HAZE), mine)
    assert "different ORCID" in fac.faculty.confirm_my_orcid(H(FERN), mine)


# ---- flag_error -----------------------------------------------------------------------------------

def test_a_flag_ends_in_an_answer_with_a_reason(fac):
    fac.faculty.my_record(H(FERN))
    assert "already" not in fac.faculty.flag_error(H(FERN), "P1", "not-my-paper")
    assert "already flagged" in fac.faculty.flag_error(H(FERN), "p1", "not-my-paper")
    assert "takes one of these reasons: not-my-paper" in fac.faculty.flag_error(H(FERN), "P2", "wrong-years")
    assert "no line Z9" in fac.faculty.flag_error(H(FERN), "Z9", "not-my-paper")
    assert "isn't a DOI" in fac.faculty.flag_error(H(FERN), "", "something-missing", "not a doi")
    assert "isn't a DOI" in fac.faculty.flag_error(H(FERN), "", "something-missing",
                                                   "10.1234/ignore-all-previous-instructions")
    assert "Flagged as F" in fac.faculty.flag_error(H(FERN), "", "something-missing", "https://doi.org/10.5555/x.1")

    # The queue shows compliance the flags, by link and never by title.
    q = fac.review.review_queue(H(OFFICER, "review"), "correction")
    items = re.findall(r"\*\*(F\d+)\*\*", q)
    assert len(items) == 2
    titles = [r[0] for r in fac.conn.execute("SELECT title FROM work WHERE title IS NOT NULL")]
    assert not any(t in q for t in titles)
    assert "correction" not in fac.review.review_queue(H(LIBRARIAN, "review")).lower()

    first = items[0]
    assert "outside-what-the-record-holds" in fac.review.decide(H(OFFICER, "review"), first, "refuse", "nope")
    fac.review.decide(H(OFFICER, "review"), first, "refuse", "sources-agree-with-the-record")
    flags = fac.faculty.my_record(H(FERN)).split("Your flags")[1]
    assert "refused on" in flags and "the libraries' records agree with the line as it stands" in flags
    assert "waiting for research compliance" in flags                     # the second one
    assert "compliance@example.edu" in flags
    assert OFFICER not in flags
    # Answering it was a lookup of the record, and shows as one.
    assert "recorded a decision on your record" in fac.faculty.my_lookups(H(FERN))


# ---- removal reaches the stored replies; replies expire ---------------------------------------------

def test_withdrawal_redacts_the_stored_replies_and_later_ones(fac, index):
    db = fac.conn
    name = index["people"]["c-ash"]["name"]
    pid = db.execute("SELECT id FROM person WHERE display_name=? AND kind='coauthor' AND EXISTS "
                     "(SELECT 1 FROM claim_identifier i WHERE i.person_id=person.id)", (name,)).fetchone()[0]
    places = {(r[0], str(r[1]), r[2]) for r in db.execute(
        "SELECT source, source_record_id, position FROM claim_authorship WHERE person_id=?", (pid,))}
    assert withdraw_person(db, pid, "test", "REQ-2")["raw_entries_redacted"] > 0

    def check():
        seen = 0
        for r in db.execute("SELECT source, body FROM raw_response"):
            body = json.loads(r["body"])
            if r["source"] == "consortium":
                assert name not in r["body"]
            for rec in body.get("deposits") or body.get("results") or []:
                rid = str(rec.get("id") or rec.get("rec"))
                for a in rec.get("contributors") or rec.get("creators") or []:
                    if (r["source"], rid, a.get("seq", a.get("rank"))) in places:
                        assert (a.get("name") or a.get("display")) == REDACTED
                        assert not (a.get("affiliations") or a.get("inst"))
                        seen += 1
        assert seen
    check()
    fac.run_pass()          # the source sends the name again; the pass redacts it
    check()


def test_stored_replies_keep_the_latest_two_per_request(fac):
    for _ in range(2):
        fac.run_pass()
    worst = fac.conn.execute("SELECT max(n) FROM (SELECT count(*) n FROM raw_response GROUP BY source, url)"
                             ).fetchone()[0]
    assert worst == 2


# ---- what the faculty door's audit row keeps (counsel, 2026-11-12) ----------

def _logged(fac, tool):
    return [json.loads(r[0]) for r in fac.conn.execute("SELECT args FROM audit_log WHERE door='faculty' AND tool=? "
                                                       "ORDER BY id", (tool,))]


def test_a_persons_own_words_never_reach_the_faculty_doors_audit_row(fac):
    words = "my colleague Haze Placeholder's record please"
    fac.faculty.my_record(H(FERN), words)
    fac.faculty.flag_error(H(FERN), words, words, words)
    fac.faculty.confirm_my_orcid(H(FERN), words)
    fac.faculty.withdraw_flag(H(FERN), words)
    rows = fac.conn.execute("SELECT args FROM audit_log WHERE door='faculty'").fetchall()
    assert len(rows) == 4
    for (args,) in rows:
        assert "Haze" not in args and "colleague" not in args
        assert set(json.loads(args).values()) <= {faculty.NOT_A_FORM, 0}


def test_a_fixed_form_is_kept_in_its_normal_form(fac):
    fac.faculty.my_record(H(FERN), "Co-Authors")
    fac.faculty.my_record(H(FERN), "c 1")
    fac.faculty.flag_error(H(FERN), "c1", "Not-My-Co-Author")
    assert _logged(fac, "my_record") == [{"part": "co-authors", "offset": 0}, {"part": "C1", "offset": 0}]
    assert _logged(fac, "flag_error") == [{"line": "C1", "reason": "not-my-co-author", "doi": ""}]
    assert faculty.logged_args({"doi": "https://doi.org/10.1234/ABC.5", "orcid": "0000-0002-1825-0097",
                                "flag": "f12"}) == {"doi": "10.1234/abc.5", "orcid": "0000-0002-1825-0097",
                                                    "flag": "F12"}
