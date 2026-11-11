"""What Piper's fifth run asked of the tools (docs/staff-portal-agents.md,
"A fifth run"): a question about one person and one institution has its own
filter, an institution given as a co-author's name says so, the purposes
come with what they mean, and a refused legal purpose doesn't suggest
another."""

from etal.fill import fill
from etal import db as D
from etal import rollup as R

from test_faculty import FERN, LIBRARIAN, OFFICER, H, fac  # noqa: F401  (fixture)

P = "correction-or-identity-work"


def _partner(fac):
    """An institution Fern shares papers with, and one she doesn't."""
    rows = fac.conn.execute(
        "SELECT DISTINCT i.id, i.name FROM claim_work_affiliation c JOIN institution i ON i.id=c.institution_id "
        "JOIN claim_authorship a ON a.work_id=c.work_id WHERE a.person_id=? AND c.person_id<>? AND c.accepted=1 "
        "ORDER BY i.id", (fac.person(FERN), fac.person(FERN))).fetchall()
    have = {r[0] for r in rows}
    none = fac.conn.execute("SELECT id, name FROM institution WHERE id NOT IN (%s) AND status='active' ORDER BY id"
                            % ",".join("?" * len(have)), tuple(have)).fetchone()
    return rows[0], none


def test_one_person_and_one_institution_is_collaborators_with_institution(fac):
    (iid, name), (nid, nname) = _partner(fac)
    text = fac.read.collaborators(H(OFFICER, "read"), FERN, institution=name, purpose=P)
    assert f"Co-authors of Fern Example at {name}" in text
    rows = [x for x in text.splitlines() if x.startswith("| ") and not x.startswith("| co-author")
            and not x.startswith("|---")]
    assert rows and all(name in x for x in rows)
    assert "has no co-authors at" in fac.read.collaborators(H(OFFICER, "read"), FERN, institution=nid, purpose=P)
    assert "No institution in the authority file" in fac.read.collaborators(H(OFFICER, "read"), FERN,
                                                                           institution="Nowhere", purpose=P)


def test_an_institution_given_as_a_coauthor_says_so(fac):
    (iid, name), _ = _partner(fac)
    text = fac.read.collaborators(H(OFFICER, "read"), FERN, coauthor=name, purpose=P)
    assert "is an institution in the authority file" in text and "No co-author record" not in text


def test_a_call_with_no_purpose_shows_only_the_offices_own(fac):
    # Counsel and Esmerelda, after the eighth run: before any refusal, and
    # only the asking office's purposes, with what each means.
    said = fac.read.person_summary(H(LIBRARIAN, "read"), FERN)
    assert "your office may cite" in said
    assert {p for p in D.PURPOSES if p in said} == {"correction-or-identity-work", "person-asked"}
    said = fac.read.person_summary(H(OFFICER, "read"), FERN)
    assert {p for p in D.PURPOSES if p in said} == set(D.PURPOSES)
    # It is still an attempt in the owner's report, with the person it named (Esmerelda asked).
    from etal.oversight import lookup_log
    assert f"person_summary · Fern Example ({FERN}) · no purpose stated" in lookup_log(fac.conn, "2000-01-01",
                                                                                         "2100-01-01")
    said = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="agency-inquiry")
    assert "choose another" not in said and "this lookup can't be made for this person until" in said


def test_a_grouping_by_people_is_explained(fac):
    import pytest
    from etal.review import Declined
    with pytest.raises(Declined, match="no grouping returns people"):
        R.rollup(fac.conn, "people")


def test_a_case_planted_as_several_papers_fills_under_its_base_id(fac, index):
    v = fill(fac.conn, index)
    assert {"L21a", "L21b", "L21"} <= set(v)
    assert v["L21"]["department"] == v["L21a"]["department"] and v["L21"]["country"] == v["L21a"]["country"]
    assert v["L21"]["college"] and "person" not in v["L21"]


def test_a_refused_purpose_keeps_the_person_and_the_reason_and_the_owner_sees_it(fac, clock):
    from etal.oversight import lookup_log
    assert "names a use no purpose on the list covers" in fac.read.person_summary(H(OFFICER, "read"), FERN,
                                                                                   purpose="promotion")
    # The swap, minutes later: a barred use named arms the kept refusal.
    assert "refused at" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="agency-inquiry")
    rows = fac.conn.execute("SELECT subject_person_id, purpose FROM audit_log WHERE outcome='declined' "
                            "ORDER BY id").fetchall()
    assert [tuple(r) for r in rows] == [(fac.person(FERN), "promotion"), (fac.person(FERN), "agency-inquiry")]
    report = lookup_log(fac.conn, "2000-01-01", "2100-01-01")
    assert "Refused attempts (2): the tool said no and opened nothing" in report
    assert f"person_summary · Fern Example ({FERN}) · stated 'promotion' · barred use named" in report
    assert "Barred use named (1), to read first" in report
    # Nothing was opened, so the person's own list of lookups doesn't count it.
    assert "0 lookups" in fac.faculty.my_lookups(H(FERN))


def test_a_name_returned_sees_which_laboratory_and_why(fac):
    from etal.rollup import load_laboratories
    from test_names import LAB, LIST
    load_laboratories(fac.conn, {**LIST, "counsel": "Counsel, 2026-11-11"}, "test")
    said = fac.read.who_published_with(H(OFFICER, "read"), "I-0007", "award-condition")
    pid = fac.conn.execute("SELECT subject_person_id FROM audit_log WHERE tool='who_published_with' AND "
                           "subject_person_id IS NOT NULL").fetchone()[0]
    email = fac.conn.execute("SELECT email FROM roster_entry WHERE person_id=?", (pid,)).fetchone()[0]
    assert email in said
    mine = fac.faculty.my_lookups(H(email))
    assert f"asked who has published with anyone at {LAB}, and your name was returned, to check a condition " \
           "of an award" in mine
