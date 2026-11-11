"""The question that returns names (docs/staff-portal.md, departure 8):
compliance only, a fixed reason, a laboratory from the list counsel signs,
and one audit row per person returned."""

from pathlib import Path

import yaml

from etal import db as D
from etal.rollup import load_laboratories

from test_review import H, LIBRARIAN, OFFICER, reviewed  # noqa: F401  (fixture)

LIST = yaml.safe_load((Path(__file__).resolve().parents[1] / "libraries" / "laboratory-list.example.yaml").read_text())
LAB = "Example National Laboratory Gamma"


def test_with_no_counsel_on_the_list_it_answers_for_no_laboratory(reviewed):
    assert load_laboratories(reviewed.conn, LIST, "test") == {"laboratories": 1, "in_force": False}
    said = reviewed.read.who_published_with(H(OFFICER, "read"), LAB, "disclosure-review")
    assert "answered for none" in said


def test_compliance_gets_names_and_each_name_is_a_logged_lookup_of_that_person(reviewed):
    load_laboratories(reviewed.conn, {**LIST, "counsel": "General Counsel, 2026-11-12"}, "test")
    said = reviewed.read.who_published_with(H(OFFICER, "read"), LAB)     # compliance's own reasons, no others
    assert "your office may cite" in said and all(p in said for p in D.PURPOSES[:4])
    assert not any(p in said for p in D.PURPOSES[4:])
    said = reviewed.read.who_published_with(H(OFFICER, "read"), LAB, "disclosure-review")
    names = [x for x in said.splitlines() if x.startswith("- ")]
    assert names and "General Counsel, 2026-11-12" in said
    rows = reviewed.conn.execute("SELECT subject_person_id FROM audit_log WHERE tool='who_published_with' "
                                 "AND subject_person_id IS NOT NULL").fetchall()
    assert len(rows) == len(names)
    fern = reviewed.conn.execute("SELECT person_id FROM roster_entry WHERE email='fern.example@example.edu'").fetchone()[0]
    assert ("fern.example@example.edu" in said) == (fern in {r[0] for r in rows})


def test_no_one_else_asks_and_nothing_else_is_asked_about(reviewed):
    load_laboratories(reviewed.conn, {**LIST, "counsel": "General Counsel, 2026-11-12"}, "test")
    assert "Only research compliance" in reviewed.read.who_published_with(H(LIBRARIAN, "read"), LAB,
                                                                          "disclosure-review")
    assert "isn't a purpose on the list" in reviewed.read.who_published_with(H(OFFICER, "read"), LAB, "curiosity")
    assert "isn't on the laboratory list" in reviewed.read.who_published_with(
        H(OFFICER, "read"), "Example University Alpha", "award-condition")
    assert not reviewed.conn.execute("SELECT 1 FROM audit_log WHERE tool='who_published_with' AND "
                                     "subject_person_id IS NOT NULL").fetchone()
