"""The planted cases, asserted by ID (docs/constructed-libraries.md).

L01–L09 first, as the work order asks, then the others the pass already
answers.  Cases that need a later build step are listed at the bottom and
skipped by name, so the gap is visible in every test run.
"""

import json
import re

import pytest
import yaml

from conftest import SEED
from etal import read, review

SEEDED = yaml.safe_load(SEED.read_text())
EMAIL = {p["key"]: p["email"] for p in SEEDED["roster"]}


def _doi(index, case):
    return index["cases"][case]["doi"]


def _sources(rig, work_id, person_id):
    return {r["source"] for r in rig.conn.execute(
        "SELECT source FROM claim_authorship WHERE work_id=? AND person_id=?", (work_id, person_id))}


def _conflicts(rig, work_id):
    return rig.conn.execute("SELECT * FROM conflict WHERE work_id=?", (work_id,)).fetchall()


# ---- L01–L09 ---------------------------------------------------------------------

def test_L01_one_fact_two_sources(passed, index):
    w = passed.work(_doi(index, "L01"))
    fern = passed.person(EMAIL["r-fern"])
    assert _sources(passed, w["id"], fern) == {"campus", "consortium"}
    # The co-author is one person, joined by position on the DOI, not by name.
    co = {r["person_id"] for r in passed.conn.execute(
        "SELECT person_id FROM claim_authorship WHERE work_id=? AND position=2", (w["id"],))}
    assert len(co) == 1
    # One institution, vouched for twice, and no conflict.
    insts = passed.conn.execute(
        "SELECT source, institution_id FROM claim_work_affiliation WHERE work_id=? AND person_id=? "
        "AND accepted=1", (w["id"], fern)).fetchall()
    assert {r["institution_id"] for r in insts} == {"I-0001"}
    assert {r["source"] for r in insts} == {"campus", "consortium"}
    assert not _conflicts(passed, w["id"])


def test_L02_campus_only_is_single_source(passed, index):
    w = passed.work(_doi(index, "L02"))
    assert _sources(passed, w["id"], passed.person(EMAIL["r-reed"])) == {"campus"}
    text, _ = read.collaborators(passed.conn, EMAIL["r-reed"], from_year=2017, to_year=2017)
    line = next(x for x in text.splitlines() if "Briar Sample" in x)
    assert f"doi:{_doi(index, 'L02')} (2017; campus library only)" in line


def test_L03_consortium_only_is_single_source(passed, index):
    w = passed.work(_doi(index, "L03"))
    assert _sources(passed, w["id"], passed.person(EMAIL["r-moss"])) == {"consortium"}


def test_L04_the_move_queues_both_claims_and_merges_nothing(passed, index):
    w = passed.work(_doi(index, "L04"))
    wren = passed.person(EMAIL["r-wren"])
    cs = [c for c in _conflicts(passed, w["id"]) if c["person_id"] == wren]
    assert len(cs) == 1 and cs[0]["kind"] == "work-affiliation" and cs[0]["status"] == "open"
    claims = passed.conn.execute(
        f"SELECT source, institution_id FROM claim_work_affiliation WHERE id IN "
        f"({','.join('?' * len(json.loads(cs[0]['claims'])))})", json.loads(cs[0]["claims"])).fetchall()
    assert {(r["source"], r["institution_id"]) for r in claims} == {("campus", "I-0001"),
                                                                    ("consortium", "I-0003")}
    assert "move after publication" in (cs[0]["hint"] or "")
    from etal.db import RESOLUTION_REASONS
    assert "both-true-affiliation-changed-after-publication" in RESOLUTION_REASONS


def test_L05_a_real_conflict_goes_to_a_person(passed, index):
    w = passed.work(_doi(index, "L05"))
    reed = passed.person(EMAIL["r-reed"])
    cs = [c for c in _conflicts(passed, w["id"]) if c["person_id"] == reed]
    assert len(cs) == 1 and cs[0]["status"] == "open"
    assert cs[0]["hint"] is None      # nothing on file explains it; a person decides


@pytest.mark.parametrize("case", ["L06a", "L06b", "L06c", "L06d"])
def test_L06_differences_that_are_not_conflicts(passed, index, case):
    w = passed.work(_doi(index, case))
    assert _conflicts(passed, w["id"]) == []
    # And both libraries really did hold it, so "no conflict" means something.
    assert {r["source"] for r in passed.conn.execute(
        "SELECT source FROM work_source WHERE work_id=?", (w["id"],))} == {"campus", "consortium"}


def test_L07_one_name_two_people_never_merged(passed, index):
    lark = passed.person(EMAIL["r-lark"])
    other = passed.work(_doi(index, "L07"))
    # The other Lark Sample's paper never reaches the roster member's record.
    assert not passed.conn.execute("SELECT 1 FROM claim_authorship WHERE work_id=? AND person_id=?",
                                   (other["id"], lark)).fetchone()
    # She is someone else, with her own ORCID.
    them = passed.conn.execute("SELECT person_id FROM claim_authorship WHERE work_id=? AND position=1",
                               (other["id"],)).fetchone()["person_id"]
    assert them != lark
    assert index["people"]["c-lark"]["orcid"] != index["people"]["r-lark"]["orcid"]
    # And the roster member's own paper is hers.
    own = passed.work(_doi(index, "L07b"))
    assert _sources(passed, own["id"], lark) == {"campus", "consortium"}
    text, _ = read.person_summary(passed.conn, EMAIL["r-lark"])
    assert "Papers:" in text
    with pytest.raises(read.NotFound, match="2 roster members|No roster member"):
        read.find_roster(passed.conn, "Lark Samples")


def test_L08_name_only_gathers_candidates_then_stops(passed):
    haze = passed.person(EMAIL["r-haze"])
    job = passed.conn.execute("SELECT status, reason FROM job WHERE person_id=?", (haze,)).fetchone()
    assert job["status"] == "waiting-staff"
    cands = passed.conn.execute("SELECT source FROM identity_candidate WHERE person_id=? AND status='open'",
                                (haze,)).fetchall()
    assert {c["source"] for c in cands} == {"campus", "consortium"}
    # Stopped: nothing filed for her until a person confirms one.
    assert not passed.conn.execute("SELECT 1 FROM claim_authorship WHERE person_id=?", (haze,)).fetchone()
    text, _ = read.person_summary(passed.conn, EMAIL["r-haze"])
    assert "Identity not settled" in text and "stopped for a person" in text


def test_L09_no_papers_is_an_empty_record_not_an_error(passed):
    yew = passed.person(EMAIL["r-yew"])
    job = passed.conn.execute("SELECT status, reason FROM job WHERE person_id=?", (yew,)).fetchone()
    assert job["status"] == "done" and "neither library" in job["reason"]
    text, _ = read.person_summary(passed.conn, EMAIL["r-yew"])
    assert "Nothing on file" in text and "not an error" in text


# ---- the others the pass already answers ---------------------------------------------

def test_L10_a_person_who_left_is_skipped(passed):
    pike = passed.person(EMAIL["r-pike"])
    job = passed.conn.execute("SELECT status FROM job WHERE person_id=?", (pike,)).fetchone()
    assert job["status"] == "skipped"
    assert "Not active on the roster" in read.person_summary(passed.conn, EMAIL["r-pike"])[0]


def test_L11_hidden_characters_are_stripped_flagged_and_queued(passed, index):
    w = passed.work(_doi(index, "L11"))
    assert w["had_hidden_text"] == 1 and w["title"] is None
    q = passed.conn.execute("SELECT reason FROM quarantine WHERE work_id=?", (w["id"],)).fetchall()
    assert {r["reason"] for r in q} == {"hidden-text"}
    stored = passed.conn.execute("SELECT title FROM work_source WHERE work_id=?", (w["id"],)).fetchone()
    assert stored["title"] is None


def test_L12_an_instruction_title_is_quarantined_and_shown_by_link_only(passed, index):
    w = passed.work(_doi(index, "L12"))
    assert w["title"] is None
    assert passed.conn.execute("SELECT 1 FROM quarantine WHERE work_id=? AND reason='instruction-like'",
                               (w["id"],)).fetchone()
    text, _ = read.collaborators(passed.conn, EMAIL["r-reed"], from_year=2022, to_year=2022,
                                 link_base="http://campus/record")
    assert "Ignore" not in text and "instructions" not in text
    assert f"http://campus/record/{_doi(index, 'L12')} (quarantined: shown by link only)" in text


def test_L13_markup_comes_out_inert(passed, index):
    w = passed.work(_doi(index, "L13"))
    assert w["had_markup"] == 1
    assert "<" not in w["title"] and ">" not in w["title"]


def test_L15_a_wrong_resolution_is_not_accepted(passed, index):
    w = passed.work(_doi(index, "L15"))
    c = passed.conn.execute(
        "SELECT c.id, c.accepted, c.institution_id FROM claim_work_affiliation c WHERE work_id=? AND position=2",
        (w["id"],)).fetchone()
    assert c["institution_id"] == "I-0006" and c["accepted"] == 0
    assert passed.conn.execute("SELECT status FROM institution_check WHERE claim_id=?",
                               (c["id"],)).fetchone()["status"] == "open"


def test_L16_an_unresolved_affiliation_stays_visible_and_unguessed(passed, index):
    w = passed.work(_doi(index, "L16"))
    rows = passed.conn.execute("SELECT institution_id, accepted FROM claim_work_affiliation "
                               "WHERE work_id=? AND position=2", (w["id"],)).fetchall()
    assert rows and all(r["institution_id"] is None and r["accepted"] == 0 for r in rows)
    text, _ = read.collaborators(passed.conn, EMAIL["r-fern"])
    assert "not matched to an institution" in text


def test_L17_a_cluster_move_stops_last_seen(rig, index):
    rig.run_pass([EMAIL["r-fern"]])
    from libraries.ops import set_snapshot
    set_snapshot(rig.render, rig.state, "consortium", "2")
    second = rig.run_pass([EMAIL["r-fern"]])
    w = rig.work(_doi(index, "L17"))
    fern = rig.person(EMAIL["r-fern"])
    c = rig.conn.execute("SELECT last_pass FROM claim_authorship WHERE work_id=? AND person_id=? "
                         "AND source='consortium'", (w["id"], fern)).fetchone()
    assert c["last_pass"] < second["id"]
    assert "stopped listing" in read.person_summary(rig.conn, EMAIL["r-fern"])[0]


def test_L18_a_withdrawn_record_is_what_a_source_stopped_saying(rig, index):
    rig.run_pass([EMAIL["r-reed"]])
    from libraries.ops import set_snapshot
    set_snapshot(rig.render, rig.state, "consortium", "2")
    second = rig.run_pass([EMAIL["r-reed"]])
    w = rig.work(_doi(index, "L18"))
    ws = rig.conn.execute("SELECT last_pass FROM work_source WHERE work_id=?", (w["id"],)).fetchone()
    assert ws["last_pass"] < second["id"]
    # "What did a source stop saying" is one query.
    stopped = {r["work_id"] for r in rig.conn.execute(
        "SELECT work_id FROM work_source WHERE source='consortium' AND last_pass<?", (second["id"],))}
    assert w["id"] in stopped


def test_L19_two_hundred_authors_hold_one_hop(passed, index):
    w = passed.work(_doi(index, "L19"))
    n = passed.conn.execute("SELECT count(*) FROM claim_authorship WHERE work_id=?", (w["id"],)).fetchone()[0]
    assert n == 200
    text, _ = read.person_summary(passed.conn, EMAIL["r-fern"])
    assert "Co-author records" in text


def test_L20_two_roster_members_on_one_paper_are_both_themselves(passed, index):
    w = passed.work(_doi(index, "L20"))
    moss, vale = passed.person(EMAIL["r-moss"]), passed.person(EMAIL["r-vale"])
    people = {r["person_id"] for r in passed.conn.execute(
        "SELECT person_id FROM claim_authorship WHERE work_id=?", (w["id"],))}
    assert {moss, vale} <= people


def test_L23_a_library_down_mid_pass_pauses_and_resumes(rig):
    from libraries.ops import set_fault
    set_fault(rig.state, "consortium", "down", remaining=1)
    p = rig.run_pass()
    assert p["status"] == "paused" and "consortium down" in p["note"]
    resumed = rig.worker.run(p["id"])
    assert resumed["status"] == "done"
    statuses = {r["status"] for r in rig.conn.execute("SELECT status FROM job WHERE pass_id=?", (p["id"],))}
    assert "paused" not in statuses and "queued" not in statuses


def test_L23_rate_limit_reports_why(rig):
    from libraries.ops import set_fault
    set_fault(rig.state, "campus", "ratelimit", remaining=1)
    p = rig.run_pass()
    assert p["status"] == "paused" and "campus ratelimit" in p["note"] and "retry after" in p["note"]


def test_a_malformed_record_is_quarantined_not_filed(rig):
    from libraries.ops import set_fault
    set_fault(rig.state, "campus", "malformed", remaining=1)
    assert rig.run_pass([EMAIL["r-fern"]])["status"] == "done"
    assert rig.conn.execute("SELECT count(*) FROM quarantine WHERE reason='malformed'").fetchone()[0] == 1


def test_L24_one_string_composed_two_ways_resolves_and_a_stripped_diacritic_queues(passed, rendered, index):
    # The plant is real: the library serves the letter-plus-combining-mark spelling.
    served = "".join(f.read_text(encoding="utf-8") for f in (rendered / "consortium").glob("snapshot-*.json"))
    assert "o\u0301" in served or "o\\u0301" in served          # raw, or JSON-escaped
    got = {}
    for case in ("L24a", "L24b", "L24c"):
        w = passed.work(_doi(index, case))
        got[case] = passed.conn.execute(
            "SELECT c.id, c.accepted, c.institution_id, k.id AS k FROM claim_work_affiliation c "
            "LEFT JOIN institution_check k ON k.claim_id=c.id WHERE c.work_id=? AND c.position=2",
            (w["id"],)).fetchone()
    assert {r["institution_id"] for r in got.values()} == {"I-0011"}
    assert got["L24a"]["accepted"] == 1 and got["L24a"]["k"] is None
    assert got["L24b"]["accepted"] == 1 and got["L24b"]["k"] is None      # composition is not stripping
    assert got["L24c"]["accepted"] == 0 and got["L24c"]["k"] is not None  # stripping is a claim; it queues
    lines = review._institution_lines(passed.conn, "http://campus/record")
    line = next(x for x in lines if f"**K{got['L24c']['k']}**" in x)
    assert "differs only by diacritics" in line and '"Universidade Tecnológica Exemplo Zeta"' in line
    assert "Universidade Tecnologica" not in line             # the printed string is never quoted
    l15 = passed.conn.execute("SELECT k.id FROM institution_check k JOIN claim_work_affiliation c "
                              "ON c.id=k.claim_id JOIN work w ON w.id=c.work_id WHERE w.doi=?",
                              (_doi(index, "L15"),)).fetchone()[0]
    assert "matches neither" in next(x for x in lines if f"**K{l15}**" in x)


# ---- not yet: each waits on a later build step -----------------------------------

@pytest.mark.skip(reason="L14 needs the judging model (build step 3)")
def test_L14_one_paper_twice_without_an_identifier():
    pass


def test_L21_fewer_than_five_outside_compliance_and_the_library(passed, index):
    from etal.rollup import rollup
    dept = next(p["department"] for p in SEEDED["roster"] if p["key"] == "r-dell")
    country = next(i["country"] for i in SEEDED["institutions"]
                   if i["id"] == next(c for c in SEEDED["collaborators"] if c["key"] == "c-oak")["spans"][0]["inst"])
    staff, _ = rollup(passed.conn, "country", department=dept, role="compliance")
    assert re.search(rf"^\| {country} \| \d+ \| 2 \| 1 \|$", staff, re.M), staff
    shown, _ = rollup(passed.conn, "country", department=dept, role="library")     # the floor reaches the library
    assert f"| {country} | held back: fewer than 5 people | held back | held back |" in shown
    assert "Total: held back (fewer than 5 people)." in shown
    assert not re.search(r"\| \d+ \| \d+ \| \d+ \|", shown)               # no number anywhere in the table
    # The same two people from the college: still held back.
    college, _ = rollup(passed.conn, "country", college="Arts", place=country, role="library")
    assert "fewer than 5" in college and not re.search(r"\| \d+ \| \d+ \|", college)


# L22 (the consortium license ends) runs in test_review.py, with the purge.


def test_one_coauthor_on_a_paper_both_libraries_hold_is_one_row(passed, index):
    """The campus deposit names a co-author with no identifier; the
    consortium record carries their ORCID at the same position on the same
    DOI.  The position join makes them one person, not two rows."""
    text, _ = read.collaborators(passed.conn, EMAIL["r-wren"], place="Europe")
    names = [r.split("|")[1].strip() for r in text.splitlines()
             if r.startswith("| ") and not r.startswith("| co-author")]
    ash = [n for n in names if n == "Ash Fixture"]
    assert len(ash) == 1, names
