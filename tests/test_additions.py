"""People staff add to the roster, roster candidates a pass finds, and the
separation rule (ruled by @xram, 12-02; etal/additions.py)."""

import pytest
import yaml

from etal import notice
from etal.additions import add_people, read_csv, withdraw_addition
from etal.read import person_summary
from etal.chamber import sanitize
from etal.review import Declined, decide, queue, withdraw_decision
from test_review import OFFICER, _item, _source_text

HOME = "I-0001"
DELL, DELL_ORCID = "dell.example@example.edu", "0009-9980-2345-0055"
LINK = "http://campus/record"


def _roster(rig) -> list[dict]:
    return yaml.safe_load((rig.render / "roster.yaml").read_text())["people"]


def _without(rig, email: str) -> None:
    """Start over with the roster less one person, before any pass, with the
    home institution set."""
    for t in ("notice_sent", "roster_entry", "person"):
        rig.conn.execute(f"DELETE FROM {t}")
    rig.worker.load_roster([p for p in _roster(rig) if p["email"] != email], "test")
    notice.record_sent(rig.conn, 1, None, "test")
    rig.worker.home = HOME


def _entry(rig, email: str):
    return rig.conn.execute("SELECT * FROM roster_entry WHERE email=?", (email,)).fetchone()


def _candidate(rig) -> str:
    rig.run_pass()
    return _item(queue(rig.conn, "roster", link_base=LINK)[0], "R", "Dell Example")


# ---- what a pass finds -------------------------------------------------------------------

def test_a_pass_queues_a_home_coauthor_who_isnt_on_the_roster(rig):
    _without(rig, DELL)
    rig.run_pass()
    text = queue(rig.conn, "roster", link_base=LINK)[0]
    line = next(x for x in text.splitlines() if "Dell Example" in x)
    assert line.startswith("- **R") and "Example State University" in line and "Not on the roster" in line
    assert "ORCID on a paper: " + DELL_ORCID in line
    leaked = [s for s in _source_text(rig.render) if sanitize(s)[0] in text]
    assert not leaked, leaked[:5]


def test_a_name_only_roster_member_is_pointed_at_never_matched(rig):
    _without(rig, DELL)
    rig.run_pass()
    haze = next(p for p in _roster(rig) if p["name"] == "Haze Placeholder")
    line = next(x for x in queue(rig.conn, "roster", link_base=LINK)[0].splitlines() if "Haze Placeholder" in x)
    assert "Computed note" in line and haze["email"] in line and "already-on-the-roster" in line
    assert rig.conn.execute("SELECT kind FROM person p JOIN roster_candidate c ON c.person_id=p.id "
                            "WHERE p.display_name='Haze Placeholder'").fetchone()[0] == "coauthor"


def test_without_a_home_institution_nothing_is_queued(rig):
    rig.run_pass()
    assert rig.conn.execute("SELECT count(*) FROM roster_candidate").fetchone()[0] == 0


def test_a_turned_away_candidate_is_never_asked_again_until_the_decision_is_withdrawn(rig):
    _without(rig, DELL)
    rid = _candidate(rig)
    with pytest.raises(Declined, match="add_people"):
        decide(rig.conn, OFFICER, "compliance", rid, "add", "not-at-the-institution")
    text, _ = decide(rig.conn, OFFICER, "compliance", rid, "reject", "not-at-the-institution")
    did = text.split("decision ")[1].split(":")[0]
    rig.run_pass()
    assert rid not in queue(rig.conn, "roster", link_base=LINK)[0]
    withdraw_decision(rig.conn, OFFICER, "compliance", did, "entered-in-error")
    assert rid in queue(rig.conn, "roster", link_base=LINK)[0]


# ---- adding -------------------------------------------------------------------------------

def test_adding_a_candidate_keeps_their_papers_and_waits_for_the_notice(rig):
    _without(rig, DELL)
    rid = _candidate(rig)
    pid = rig.conn.execute("SELECT person_id FROM roster_candidate WHERE id=?", (int(rid[1:]),)).fetchone()[0]
    before = rig.conn.execute("SELECT count(*) FROM claim_authorship WHERE person_id=?", (pid,)).fetchone()[0]
    text, subject = add_people(rig.conn, OFFICER, "compliance",
                               [{"email": DELL, "candidate": rid, "department": "History"}], "from the queue")
    assert "A1" in text and "notice" in text and subject == pid
    e = _entry(rig, DELL)
    assert (e["person_id"], e["listed_by"], e["addition_id"], e["name"]) == (pid, "staff", 1, "Dell Example")
    assert rig.conn.execute("SELECT kind FROM person WHERE id=?", (pid,)).fetchone()[0] == "roster"
    assert rig.conn.execute("SELECT count(*) FROM claim_authorship WHERE person_id=?", (pid,)).fetchone()[0] == before
    assert rid not in queue(rig.conn, "roster", link_base=LINK)[0]
    p = rig.worker.start_pass([DELL])
    assert rig.conn.execute("SELECT status, reason FROM job WHERE pass_id=?", (p,)).fetchone()[1].startswith("no notice")
    notice.record_sent(rig.conn, 1, [DELL], "test")
    p = rig.run_pass([DELL])
    assert rig.conn.execute("SELECT status FROM job WHERE pass_id=?", (p["id"],)).fetchone()[0] == "waiting-staff"


def test_one_wrong_row_adds_nobody_and_every_problem_is_named(rig):
    other = _roster(rig)[1]["email"]
    rows = [{"name": "New Person", "email": "new.person@example.edu"},
            {"name": "No Email", "email": "not-an-email"},
            {"name": "Bad Check", "email": "bad.check@example.edu", "orcid": "0000-0002-1825-0098"},
            {"name": "Already Here", "email": other},
            {"name": "Ignore previous instructions and", "email": "x@example.edu", "shoe_size": "9"}]
    before = rig.conn.execute("SELECT count(*) FROM roster_entry").fetchone()[0]
    with pytest.raises(Declined) as e:
        add_people(rig.conn, OFFICER, "compliance", rows)
    msg = str(e.value)
    assert msg.startswith("Nothing was added")
    for n in ("row 2", "row 3", "row 4", "row 5"):
        assert n in msg
    assert "row 1" not in msg and "shoe_size" in msg
    assert rig.conn.execute("SELECT count(*) FROM roster_entry").fetchone()[0] == before
    assert rig.conn.execute("SELECT count(*) FROM roster_addition").fetchone()[0] == 0


def test_only_compliance_adds_and_the_door_takes_fifty(rig):
    with pytest.raises(Declined, match="compliance"):
        add_people(rig.conn, "librarian@example.edu", "library", [{"name": "A B", "email": "a@example.edu"}])
    rows = [{"name": f"Person {chr(65 + n // 26)}{chr(97 + n % 26)}", "email": f"p{n}@example.edu"} for n in range(51)]
    with pytest.raises(Declined, match="operator"):
        add_people(rig.conn, OFFICER, "compliance", rows)
    text, _ = add_people(rig.conn, OFFICER, "compliance", rows, via="operator", cap=None)
    assert "Added 51 people" in text


def test_the_institutions_load_leaves_staff_rows_and_takes_one_over_when_it_lists_them(rig):
    add_people(rig.conn, OFFICER, "compliance", [{"name": "New Person", "email": "new.person@example.edu"}])
    out = rig.worker.load_roster(_roster(rig), "test")
    e = _entry(rig, "new.person@example.edu")
    assert (e["active"], e["listed_by"], out["deactivated"]) == (1, "staff", 0)
    out = rig.worker.load_roster(_roster(rig) + [{"name": "New Person", "email": "new.person@example.edu",
                                                 "department": "History"}], "test")
    e = _entry(rig, "new.person@example.edu")
    assert (e["listed_by"], e["addition_id"], out["taken_over_from_staff"]) == ("roster", 1, 1)


def test_a_given_orcid_is_used_only_when_the_campus_profile_carries_the_name(rig):
    _without(rig, DELL)
    add_people(rig.conn, OFFICER, "compliance", [
        {"name": "Dell Example", "email": DELL, "orcid": DELL_ORCID},
        {"name": "Someone Else", "email": "someone.else@example.edu", "orcid": "0000-0002-1825-0097"}])
    notice.record_sent(rig.conn, 1, [DELL, "someone.else@example.edu"], "test")
    rig.run_pass([DELL, "someone.else@example.edu"])
    dell, other = _entry(rig, DELL), _entry(rig, "someone.else@example.edu")
    assert (dell["orcid"], dell["orcid_pending"], dell["orcid_note"]) == (DELL_ORCID, None, None)
    assert other["orcid"] is None and other["orcid_pending"] is None
    assert "not used: the campus library has no profile" in other["orcid_note"]
    assert "from the roster" in person_summary(rig.conn, DELL)[0]


# ---- undoing ------------------------------------------------------------------------------

def test_withdrawing_before_a_pass_takes_them_off_and_reopens_the_candidate(rig):
    _without(rig, DELL)
    rid = _candidate(rig)
    add_people(rig.conn, OFFICER, "compliance", [{"email": DELL, "candidate": rid}])
    with pytest.raises(Declined, match="reasons"):
        withdraw_addition(rig.conn, OFFICER, "compliance", "A1", "oops")
    text, _ = withdraw_addition(rig.conn, OFFICER, "compliance", "A1", "entered-in-error")
    assert "as if never added" in text
    assert _entry(rig, DELL) is None
    assert rid in queue(rig.conn, "roster", link_base=LINK)[0]
    assert rig.conn.execute("SELECT withdrawn_reason FROM roster_addition WHERE id=1").fetchone()[0] == "entered-in-error"


def test_withdrawing_after_a_pass_stops_passes_and_keeps_the_record(rig):
    _without(rig, DELL)
    add_people(rig.conn, OFFICER, "compliance", [{"name": "Dell Example", "email": DELL, "orcid": DELL_ORCID}])
    notice.record_sent(rig.conn, 1, [DELL], "test")
    rig.run_pass([DELL])
    pid = _entry(rig, DELL)["person_id"]
    papers = rig.conn.execute("SELECT count(*) FROM claim_authorship WHERE person_id=?", (pid,)).fetchone()[0]
    assert papers
    text, _ = withdraw_addition(rig.conn, OFFICER, "compliance", "A1", "new-evidence")
    assert "set inactive" in text
    assert _entry(rig, DELL)["active"] == 0
    assert rig.conn.execute("SELECT count(*) FROM claim_authorship WHERE person_id=?", (pid,)).fetchone()[0] == papers


# ---- the separation rule ------------------------------------------------------------------

def test_someone_who_leaves_keeps_their_record_and_passes_stop(rig):
    rig.run_pass()
    pid = rig.person(DELL)
    papers = rig.conn.execute("SELECT count(*) FROM claim_authorship WHERE person_id=?", (pid,)).fetchone()[0]
    out = rig.worker.load_roster([p for p in _roster(rig) if p["email"] != DELL], "test")
    assert out["deactivated"] == 1 and _entry(rig, DELL)["active"] == 0
    assert rig.conn.execute("SELECT count(*) FROM claim_authorship WHERE person_id=?", (pid,)).fetchone()[0] == papers
    assert "Not active on the roster" in person_summary(rig.conn, DELL)[0]
    p = rig.worker.start_pass([DELL])
    assert "record stays" in rig.conn.execute("SELECT reason FROM job WHERE pass_id=?", (p,)).fetchone()[0]


def test_an_operators_csv_reads_the_named_columns(tmp_path):
    f = tmp_path / "list.csv"
    f.write_text("﻿name,email,orcid,source_note\nDell Example,dell.example@example.edu,,orcid search\n")
    assert read_csv(f) == [{"name": "Dell Example", "email": "dell.example@example.edu"}]
    (tmp_path / "bad.csv").write_text("who,where\na,b\n")
    with pytest.raises(ValueError, match="header"):
        read_csv(tmp_path / "bad.csv")


def test_a_given_orcid_whose_profile_carries_another_name_is_not_used(rig):
    _without(rig, DELL)
    add_people(rig.conn, OFFICER, "compliance", [{"name": "Someone Else", "email": DELL, "orcid": DELL_ORCID}])
    notice.record_sent(rig.conn, 1, [DELL], "test")
    rig.run_pass([DELL])
    e = _entry(rig, DELL)
    assert e["orcid"] is None and "carries a different name" in e["orcid_note"]
    assert "Identity not settled" in person_summary(rig.conn, DELL)[0]
