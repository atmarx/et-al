"""The authority file's shape and the matcher's one rule (the library's read
of the seed, and its ruling on L24, 11-11)."""

import pytest

from etal import authority
from etal.chamber import norm_institution

LISTED = "Universidade Tecnológica Exemplo Zeta"
DECOMPOSED = "Universidade Tecnológica Exemplo Zeta"
STRIPPED = "Universidade Tecnologica Exemplo Zeta"


def test_matching_folds_case_punctuation_and_composition_and_never_a_diacritic():
    assert DECOMPOSED != LISTED
    assert norm_institution(DECOMPOSED) == norm_institution(LISTED)
    assert norm_institution(STRIPPED) != norm_institution(LISTED)
    assert norm_institution("UNIVERSIDADE  tecnológica, Exemplo-Zeta.") == norm_institution(LISTED)


def _e(iid, **kw):
    return {"id": iid, "name": f"Example Place {iid}", "variants": [], "country": "US", "type": "university", **kw}


def test_a_file_whose_pointers_hold_loads():
    authority.check([_e("A"), _e("B", status="merged", see="A"), _e("C", status="closed"),
                     _e("D", type="government-other", parent_id="A")])          # the type list is open


@pytest.mark.parametrize("entries, says", [
    ([_e("A"), _e("A")], "appears twice"),
    ([_e("A", status="gone")], "not one of"),
    ([_e("A", status="merged")], "no `see` pointer"),
    ([_e("A"), _e("B", see="A")], "only on a merged entry"),
    ([_e("A", status="merged", see="Z")], "see Z is not another entry"),
    ([_e("A", parent_id="A")], "parent_id A is not another entry"),
])
def test_a_file_whose_pointers_dont_hold_is_refused(entries, says):
    with pytest.raises(ValueError, match=says):
        authority.check(entries)


def test_a_bare_place_name_is_a_variant_only_for_the_home_institution():
    home = {"id": "H", "name": "Sallowby University", "variants": ["Sallowby"], "country": "US", "type": "university"}
    other = {"id": "O", "name": "Placeholder College", "variants": ["Placeholder"], "country": "US", "type": "university"}
    authority.check([home], home="H")
    with pytest.raises(ValueError, match="bare place-name"):
        authority.check([home, other], home="H")
    authority.check([home, {**other, "variants": ["CC"]}], home="H")     # an abbreviation is a form, not a place


def test_the_loader_refuses_a_bad_file_whole(rig):
    before = rig.conn.execute("SELECT count(*) FROM institution").fetchone()[0]
    with pytest.raises(ValueError):
        rig.worker.load_authority([_e("NEW-1"), _e("NEW-2", status="merged", see="NOWHERE")])
    assert rig.conn.execute("SELECT count(*) FROM institution").fetchone()[0] == before
    row = rig.conn.execute("SELECT status, see, parent_id, last_reviewed FROM institution WHERE id='I-0007'").fetchone()
    assert row["parent_id"] == "I-0017" and row["status"] == "active" and row["last_reviewed"]
    assert rig.conn.execute("SELECT see FROM institution WHERE id='I-0018'").fetchone()["see"] == "I-0005"
