"""What @piper's second run against the built doors asked for (11-11)."""

import re

from rn import db as D
from rn import notice
from rn.fill import fill
from rn.read import PAGE_ROWS

from test_faculty import FERN, LIBRARIAN, OFFICER, H, fac  # noqa: F401  (fixture)


def test_RN20_a_similar_name_is_a_different_person(fac, index):
    v = fill(fac.conn, index)["L19"]
    person = v["person"]
    first = fac.read.collaborators(H(OFFICER, "read"), person)
    assert v["near_name"] not in first and v["absent_name"] not in first
    near = fac.read.collaborators(H(OFFICER, "read"), person, coauthor=v["near_name"].upper())
    assert near.startswith(f"Co-authors of {person} named {v['near_name'].upper()}")
    rows = [line for line in near.splitlines() if line.startswith("| ") and not line.startswith("| co-author")]
    assert rows and all(line.startswith(f"| {v['near_name']} |") for line in rows)
    gone = fac.read.collaborators(H(OFFICER, "read"), person, coauthor=v["absent_name"])
    assert gone.startswith(f"No co-author record of {person} carries the name {v['absent_name']}.")
    assert "every co-author record, not one page" in gone
    assert "| " not in gone                                  # no near names offered


def test_a_page_is_smaller_and_the_page_past_the_end_still_says_how_old(fac):
    assert PAGE_ROWS == 25
    text = fac.read.collaborators(H(OFFICER, "read"), FERN, offset=10_000)
    assert "nothing from row 10001 on" in text and "Fetched in pass" in text


def test_the_queue_says_what_this_caller_can_do(fac):
    assert "you can decide any item" in fac.review.review_queue(H(OFFICER, "review"))
    lib = fac.review.review_queue(H(LIBRARIAN, "review"))
    assert "You are in the library" in lib and "you can decide" not in lib


def test_asking_for_the_lists_is_an_answer_not_a_decline(fac):
    text = fac.review.decide(H(OFFICER, "review"), "", "", "")
    assert "- F (correction): accept: record-is-wrong" in text
    q = fac.review.review_queue(H(OFFICER, "review"), "identity")
    item = re.search(r"\*\*(I\d+)\*\*", q).group(1)
    assert "confirm: matching-identifier" in fac.review.decide(H(OFFICER, "review"), item, "", "")
    outcomes = [r[0] for r in fac.conn.execute("SELECT outcome FROM audit_log WHERE tool='decide'")]
    assert outcomes == ["answered", "answered"]


def test_no_pass_row_for_someone_who_cant_be_passed_over(fac):
    fac.conn.execute("UPDATE roster_entry SET active=0 WHERE email=?", (FERN,))
    before = fac.conn.execute("SELECT count(*) FROM pass").fetchone()[0]
    text = fac.review.refresh_person(H(OFFICER, "review"), FERN)
    assert text.startswith("No pass queued") and "not active on the roster" in text
    assert fac.conn.execute("SELECT count(*) FROM pass").fetchone()[0] == before


def test_a_proposal_can_be_taken_back_by_its_proposer_only(fac):
    q = fac.review.review_queue(H(LIBRARIAN, "review"), "identity")
    item = re.search(r"\*\*(I\d+)\*\*", q).group(1)
    fac.review.propose_match(H(LIBRARIAN, "review"), item, "matching-coauthors")
    assert "no open proposal" in fac.review.withdraw_proposal(H(OFFICER, "review"), item)
    assert "withdrawn" in fac.review.withdraw_proposal(H(LIBRARIAN, "review"), item)
    assert "No proposal." in fac.review.review_queue(H(OFFICER, "review"), "identity").split(item)[1].split("\n")[0]


def test_the_hold_line_names_the_faculty_member_not_the_person_chatting(fac):
    notice.place(fac.conn, FERN, "counsel", "admin", D.now()[:10], 90)
    fac.read.collaborators(H(OFFICER, "read"), FERN)
    text = fac.read.person_summary(H(OFFICER, "read"), FERN)
    name = fac.conn.execute("SELECT name FROM roster_entry WHERE email=?", (FERN,)).fetchone()[0]
    assert f"Don't mention them to {name}." in text or f"Don't mention it to {name}." in text
    assert "to the person" not in text


# ---- from the run against the faculty door ------------------------------------------------

HAZE = "haze.placeholder@example.edu"


def test_one_line_in_full_lists_every_name_behind_and_n_more(fac):
    short = fac.faculty.my_record(H(FERN))
    m = re.search(r"^- C1 .* · (\d+) shared papers? · .* and (\d+) more · ", short, re.M)
    assert m, "C1 should fold names in the overview"
    full = fac.faculty.my_record(H(FERN), "C1")
    names = full.split("Co-author entries on this line (")[1]
    n = int(names.split(";")[0])
    assert n == 4 + int(m.group(2))
    assert len(re.findall(r"^- \d{4} · ", full, re.M)) == int(m.group(1))
    assert "Last refreshed" in full
    assert "no line C999" in fac.faculty.my_record(H(FERN), "C999")


def test_every_section_says_how_fresh_it_is(fac):
    for part in ("co-authors", "papers", "identity", "affiliations"):
        assert "Last refreshed" in fac.faculty.my_record(H(FERN), part).splitlines()[0], part


def test_an_empty_record_offers_no_example_it_doesnt_have(fac):
    text = fac.faculty.my_record(H(HAZE))
    assert "isn't my co-author" not in text and "isn't my paper" not in text
    assert "- Say what's wrong with a line by its handle." in text
    assert '"C1 isn\'t my co-author" or "P1 isn\'t my paper"' in fac.faculty.my_record(H(FERN))


def test_a_flag_made_by_mistake_can_be_taken_back_while_open(fac):
    fac.faculty.my_record(H(FERN))
    fid = re.search(r"Flagged as (F\d+)", fac.faculty.flag_error(H(FERN), "P1", "not-my-paper")).group(1)
    assert "no flag" in fac.faculty.withdraw_flag(H(HAZE), fid)          # only one's own
    assert "taken back" in fac.faculty.withdraw_flag(H(FERN), fid)
    assert "already withdrawn" in fac.faculty.withdraw_flag(H(FERN), fid)
    assert fid not in fac.review.review_queue(H(OFFICER, "review"), "correction")
    assert "you took it back" in fac.faculty.my_record(H(FERN))


def test_asking_propose_match_for_its_list_is_an_answer(fac):
    assert "matching-identifier" in fac.review.propose_match(H(LIBRARIAN, "review"), "", "")
    assert [r[0] for r in fac.conn.execute("SELECT outcome FROM audit_log WHERE tool='propose_match'")] == ["answered"]
