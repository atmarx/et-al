"""Rollups (researchnet-spec.md, "Rollups"; staff-portal.md, departure 7;
the library's read: the unresolved bucket and confirmed identities only)."""

import re

import pytest

from etal import rollup as R
from etal.review import Declined

from test_review import H, OFFICER, reviewed  # noqa: F401  (fixture)


def _rows(text):
    return {m.group(1): m.groups()[1:] for m in re.finditer(r"^\| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", text, re.M)
            if m.group(1) not in ("---", "department", "country", "region", "institution", "year", "college",
                                  "journal")}


def test_only_confirmed_identities_count_and_the_rest_are_named_as_a_number(passed):
    text, _ = R.rollup(passed.conn, "department", department="Nursing")
    # L08 (name only on the roster) and L09 (never published): one confirmed, one not.
    assert "Counted over 1 confirmed faculty" in text and "1 more person in it is on the roster" in text


def test_an_unresolved_affiliation_is_counted_never_dropped(passed):
    by_place, _ = R.rollup(passed.conn, "region")
    assert R.UNRESOLVED in _rows(by_place)
    by_dept, _ = R.rollup(passed.conn, "department")
    assert re.search(r"^Unresolved: \d+ partner affiliation entr(y|ies) on \d+ papers? matched nothing", by_dept, re.M)
    # A filter on place keeps only partners that resolved there; nothing unresolved is guessed into it.
    europe, _ = R.rollup(passed.conn, "country", place="Europe")
    assert R.UNRESOLVED not in _rows(europe)


def test_one_held_cell_takes_the_next_smallest_with_it(passed, monkeypatch):
    monkeypatch.setattr(R, "FLOOR", 2)
    text, _ = R.rollup(passed.conn, "department", role="library")
    rows = _rows(text)
    held = [k for k, v in rows.items() if v[0] == "held back: fewer than 2 people"]
    also = [k for k, v in rows.items() if v[0].startswith("held back with the other")]
    assert len(held) == 1 and len(also) == 1, text
    assert R.rollup(passed.conn, "department", role="compliance")[0].count("held back") == 0


def test_a_rollup_asks_from_fixed_options(passed):
    with pytest.raises(Declined, match="groups by one of"):
        R.rollup(passed.conn, "nationality")
    with pytest.raises(Declined, match="Departments on the roster"):
        R.rollup(passed.conn, "country", department="Astrology")
    with pytest.raises(Declined, match="No institution in the authority file"):
        R.rollup(passed.conn, "year", institution="Nowhere In Particular")
    named, _ = R.rollup(passed.conn, "year", institution="Universidade Tecnológica Exemplo Zeta")
    assert "partners at Universidade Tecnológica Exemplo Zeta" in named


def test_the_read_door_serves_it_and_logs_it(reviewed):
    said = reviewed.read.rollup(H(OFFICER, "read"), "region")
    assert "Nothing was counted" in said and "everyone" in said        # the scope is asked for, never assumed
    text = reviewed.read.rollup(H(OFFICER, "read"), "region", everyone=True)
    assert text.startswith("Rollup by region.")
    assert reviewed.conn.execute("SELECT outcome FROM audit_log WHERE tool='rollup' ORDER BY id DESC").fetchone()[0] \
        == "answered"


def test_the_unresolved_line_is_held_with_a_held_total(passed):
    """Odette's check: filtered to a small department, "N entries matched
    nothing" points at a person.  When the total is held back the line is
    held with it, and reads the same whether anything is unresolved or not."""
    depts = [r[0] for r in passed.conn.execute("SELECT DISTINCT department FROM roster_entry")]
    held = []
    for d in depts:
        text, _ = R.rollup(passed.conn, "year", department=d, role="library")
        if "Total: held back" in text:
            held.append(d)
            assert "Unresolved: held back with the total." in text, text
            assert "matched nothing" not in text and "some partner affiliations" not in text, text
    assert held, "the seed has no department small enough to test the floor on"


def test_the_library_can_be_shown_a_row_that_is_not_held_back(passed):
    """The example seed has one department with five confirmed people who
    publish, so a case can show a librarian what an unheld row looks like."""
    rows = _rows(R.rollup(passed.conn, "department", role="library")[0])
    shown = [k for k, v in rows.items() if not v[0].startswith("held back")]
    assert "Physics" in shown and int(rows["Physics"][1]) >= R.FLOOR, rows
