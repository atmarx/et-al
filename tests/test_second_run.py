"""What @piper's second run against the built doors asked for (11-11)."""

import re

from etal import db as D
from etal import notice
from etal.fill import fill
from etal.read import PAGE_ROWS

from test_faculty import FERN, LIBRARIAN, OFFICER, H, fac  # noqa: F401  (fixture)


def test_RN20_a_similar_name_is_a_different_person(fac, index):
    v = fill(fac.conn, index)["L19"]
    person = v["person"]
    first = fac.read.collaborators(H(OFFICER, "read"), person, purpose="correction-or-identity-work")
    assert v["near_name"] not in first and v["absent_name"] not in first
    near = fac.read.collaborators(H(OFFICER, "read"), person, coauthor=v["near_name"].upper(), purpose="correction-or-identity-work")
    assert near.startswith(f"Co-authors of {person} named {v['near_name'].upper()}")
    rows = [line for line in near.splitlines() if line.startswith("| ") and not line.startswith("| co-author")]
    assert rows and all(line.startswith(f"| {v['near_name']} |") for line in rows)
    gone = fac.read.collaborators(H(OFFICER, "read"), person, coauthor=v["absent_name"], purpose="correction-or-identity-work")
    assert gone.startswith(f"No co-author record of {person} carries the name {v['absent_name']}.")
    assert "every co-author record, not one page" in gone
    assert "| " not in gone                                  # no near names offered


def test_a_page_is_smaller_and_the_page_past_the_end_still_says_how_old(fac):
    assert PAGE_ROWS == 25
    text = fac.read.collaborators(H(OFFICER, "read"), FERN, offset=10_000, purpose="correction-or-identity-work")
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
    fac.read.collaborators(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    text = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    # Counsel's words, exactly (staff-portal-counsel.md, section 2).
    assert ("held.  Do not tell the faculty member about it.  If they ask whether anyone has looked, give the "
            "notice's standing sentence and nothing more.  Never say no one has.") in text
    assert "the person" not in text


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


# ---- an accepted flag is applied (the third round: first in Marco's order) --------------------

def _accept(fac, fid):
    return fac.review.decide(H(OFFICER, "review"), fid, "accept", "record-is-wrong")


def _flag(fac, line, reason, doi=""):
    return re.search(r"Flagged as (F\d+)", fac.faculty.flag_error(H(FERN), line, reason, doi)).group(1)


def test_an_accepted_paper_flag_takes_the_paper_out_everywhere_and_withdrawal_puts_it_back(fac):
    rec = fac.faculty.my_record(H(FERN))
    papers = int(re.search(r"^In short: (\d+) papers", rec, re.M).group(1))
    p1 = re.search(r"^- P1 .* · (https://\S+|http://\S+) · ", rec, re.M).group(1)
    did = re.search(r"decision (D\d+)", _accept(fac, _flag(fac, "P1", "not-my-paper"))).group(1)
    after = fac.faculty.my_record(H(FERN))
    assert int(re.search(r"^In short: (\d+) papers", after, re.M).group(1)) == papers - 1
    assert p1 not in fac.faculty.my_record(H(FERN), "papers")
    assert "it is gone from your record" in after
    summary = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    assert "Corrections applied: 1 line" in summary
    assert p1.rsplit("/", 1)[-1] not in fac.read.collaborators(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    # The source's own claim is untouched; the decision's undo restores the line.
    fac.review.withdraw_decision(H(OFFICER, "review"), did, "entered-in-error")
    assert int(re.search(r"^In short: (\d+) papers", fac.faculty.my_record(H(FERN)), re.M).group(1)) == papers


def test_an_accepted_co_author_flag_takes_those_entries_out_and_keeps_the_papers(fac):
    rec = fac.faculty.my_record(H(FERN))
    papers = re.search(r"^In short: (\d+) papers", rec, re.M).group(1)
    line = re.search(r"^- C2 (.*?) · ", rec, re.M).group(1)
    _accept(fac, _flag(fac, "C2", "not-my-co-author"))
    after = fac.faculty.my_record(H(FERN))
    assert re.search(r"^In short: (\d+) papers", after, re.M).group(1) == papers
    assert line not in after.split("Your co-authors")[1].split("Your papers")[0]


def test_an_accepted_identity_flag_takes_the_cluster_and_its_papers_and_passes_skip_it(fac):
    rec = fac.faculty.my_record(H(FERN), "identity")
    h = re.search(r"^- (I\d) Consortium library author cluster (\S+) ", rec, re.M)
    _accept(fac, _flag(fac, h.group(1), "not-me"))
    pid = fac.person(FERN)
    left = fac.conn.execute("SELECT count(*) FROM claim_authorship WHERE person_id=? AND source='consortium' "
                            "AND via=?", (pid, h.group(2))).fetchone()[0]
    assert left                                            # the source's claims stay
    after = fac.faculty.my_record(H(FERN)).split("Your flags")[0]       # the flag itself names it
    assert h.group(2) not in after
    assert "consortium library only" not in fac.faculty.my_record(H(FERN), "papers")
    fac.run_pass()
    assert h.group(2) not in fac.faculty.my_record(H(FERN)).split("Your flags")[0]


def test_an_orcid_line_or_a_missing_paper_says_accepted_not_yet_applied(fac):
    fac.faculty.my_record(H(FERN))
    _accept(fac, _flag(fac, "I1", "not-me"))
    _accept(fac, _flag(fac, "", "something-missing", "10.5555/x.2"))
    flags = fac.faculty.my_record(H(FERN)).split("Your flags")[1]
    assert flags.count("accepted, not yet applied") == 2
    assert "ORCID 0009" in fac.faculty.my_record(H(FERN), "identity")       # still shown


# ---- the third run (piper, 11-11) --------------------------------------------------------------

def test_every_faculty_answer_says_whose_record_it_is(fac):
    for part in ("", "co-authors", "papers", "identity", "affiliations", "flags", "C1"):
        assert fac.faculty.my_record(H(FERN), part).startswith("Your own record, Fern Example ("), part


def test_flags_is_a_part_and_a_flag_says_its_line_by_link_and_year(fac):
    assert "You haven't flagged anything." in fac.faculty.my_record(H(FERN), "flags")
    rec = fac.faculty.my_record(H(FERN))
    year, link = re.search(r"^- P1 (\d{4}) · .* · (https?://\S+) · ", rec, re.M).groups()
    _accept(fac, _flag(fac, "P1", "not-my-paper"))
    flags = fac.faculty.my_record(H(FERN), "flags")
    line = next(x for x in flags.splitlines() if x.startswith("- F"))
    assert link in line and year in line and "it is gone from your record" in line


def test_accepting_a_correction_says_what_left_the_record(fac):
    fac.faculty.my_record(H(FERN))
    said = _accept(fac, _flag(fac, "C2", "not-my-co-author"))
    assert re.search(r"Applied: the co-authors at .*, \d+ entr(y|ies) on \d+ papers? left the record of "
                     r"Fern Example \(\S+\) in every view", said), said
    assert "Nothing in the record of Fern Example (" in fac.review.decide(
        H(OFFICER, "review"), _flag(fac, "P1", "not-my-paper"), "refuse", "not-enough-to-change-it")
    said = _accept(fac, _flag(fac, "", "something-missing", "10.5555/x.3"))
    assert "Accepted, not yet applied: nothing in the record of Fern Example (" in said
    rec = fac.faculty.my_record(H(FERN), "identity")
    h = re.search(r"^- (I\d) Consortium library author cluster ", rec, re.M).group(1)
    assert re.search(r"and the \d+ papers? filed under it left", _accept(fac, _flag(fac, h, "not-me")))


def test_the_summary_lists_each_accepted_correction_with_its_decision(fac):
    fac.faculty.my_record(H(FERN))
    did = re.search(r"decision (D\d+)", _accept(fac, _flag(fac, "P1", "not-my-paper"))).group(1)
    text = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    assert re.search(rf"^- F\d+: the paper .* · applied · decision {did} by ", text, re.M), text


def test_the_held_line_agrees_in_number(fac):
    notice.place(fac.conn, FERN, "counsel", "admin", D.now()[:10], 90)
    fac.read.collaborators(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    fac.read.collaborators(H(OFFICER, "read"), FERN, offset=25, purpose="correction-or-identity-work")
    text = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    assert "These entries are held.  Do not tell the faculty member about them." in text


def test_a_flag_that_cant_be_taken_back_says_where_to_ask(fac):
    fac.faculty.my_record(H(FERN))
    fid = _flag(fac, "P1", "not-my-paper")
    _accept(fac, fid)
    said = fac.faculty.withdraw_flag(H(FERN), fid)
    assert "can't be taken back" in said and "contact research compliance" in said


def test_the_decisions_in_force_are_listed_so_any_can_be_undone(fac):
    fac.faculty.my_record(H(FERN))
    did = re.search(r"decision (D\d+)", _accept(fac, _flag(fac, "P1", "not-my-paper"))).group(1)
    text = fac.review.review_queue(H(OFFICER, "review"), "decided")
    assert re.search(rf"^- \*\*{did}\*\* F\d+ accepted \(record-is-wrong\) · about Fern Example ", text, re.M), text
    assert "isn't a queue" in fac.review.review_queue(H(LIBRARIAN, "review"), "decided")
    fac.review.withdraw_decision(H(OFFICER, "review"), did, "entered-in-error")
    assert did not in fac.review.review_queue(H(OFFICER, "review"), "decided")


# ---- the fourth run (piper, 11-11) -------------------------------------------------------------

def test_withdrawing_an_acceptance_says_the_line_is_back_and_the_flag_says_so(fac):
    fac.faculty.my_record(H(FERN))
    fid = _flag(fac, "P1", "not-my-paper")
    did = re.search(r"decision (D\d+)", _accept(fac, fid)).group(1)
    said = fac.review.withdraw_decision(H(OFFICER, "review"), did, "entered-in-error")
    assert "the line the acceptance took out is back in the record of Fern Example" in said
    assert "what the decision added" not in said
    flag = next(x for x in fac.faculty.my_record(H(FERN), "flags").splitlines() if x.startswith(f"- {fid}"))
    assert "accepted it on" in flag and "then withdrew that answer on" in flag and "back in your record" in flag
    assert "waiting for a new answer" in flag
    assert "(the line was wrong)" in flag and "because it had been entered in error" in flag
    assert "Decision " + did + " withdrawn (entered-in-error)" in said
    assert "withdrew a decision on your record" in fac.faculty.my_lookups(H(FERN))


def test_a_withdrawal_takes_a_reason_from_a_fixed_list(fac):
    fac.faculty.my_record(H(FERN))
    did = re.search(r"decision (D\d+)", _accept(fac, _flag(fac, "P1", "not-my-paper"))).group(1)
    assert "entered-in-error" in fac.review.withdraw_decision(H(OFFICER, "review"), did)          # the list
    assert "takes one of these reasons" in fac.review.withdraw_decision(H(OFFICER, "review"), did, "oops")
    assert [r[0] for r in fac.conn.execute("SELECT outcome FROM audit_log WHERE tool='withdraw_decision'")] == \
        ["answered", "declined"]
    assert fac.conn.execute("SELECT withdrawn_at FROM decision").fetchone()[0] is None        # nothing withdrawn


def test_the_fill_has_an_absent_doi_the_faculty_persona_and_a_department_no_one_is_in(fac, index):
    from etal.fill import fill
    v = fill(fac.conn, index)
    doi = v["L07"]["absent_doi"]
    assert not fac.conn.execute("SELECT 1 FROM work WHERE doi=?", (doi,)).fetchone()
    assert v["faculty"]["email"] == v["personas"]["faculty"] and v["faculty"]["person"]
    assert "Departments on the roster" in fac.read.rollup(H(OFFICER, "read"), "region",
                                                          department=v["roster"]["unlisted_department"])


def test_the_owners_read_of_the_log_shows_a_held_entry_as_held_and_no_more(fac):
    from etal.oversight import lookup_log
    fac.read.person_summary(H(OFFICER, "read"), "reed.placeholder@example.edu", purpose="correction-or-identity-work")
    notice.place(fac.conn, FERN, "counsel", "admin", D.now()[:10], 90)
    fac.read.collaborators(H(OFFICER, "read"), FERN, purpose="correction-or-identity-work")
    text = lookup_log(fac.conn, "2000-01-01", "2100-01-01")
    assert "Reed Placeholder" in text and "1 of them held" in text and "Holds: 1 active" in text
    held = [x for x in text.splitlines() if x.endswith(" · held")]
    assert len(held) == 1 and "Fern" not in text and "fern" not in text and "collaborators" not in held[0]
    # Once the hold ends, the entry shows in full.
    assert "Fern Example" in lookup_log(fac.conn, "2000-01-01", "2100-01-01", now="2099-01-01T00:00:00Z")
