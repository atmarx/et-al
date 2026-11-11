"""The constructed libraries themselves: deterministic, labeled, unreal."""

import json
import re

from conftest import SEED
from libraries.generator import orcid_check, render
from libraries.ops import set_fault, set_snapshot


def test_the_same_seed_renders_identically_twice(tmp_path):
    a, b = render(SEED, tmp_path / "a"), render(SEED, tmp_path / "b")
    fa = sorted(p.relative_to(a) for p in a.rglob("*") if p.is_file())
    fb = sorted(p.relative_to(b) for p in b.rglob("*") if p.is_file())
    assert fa == fb and fa
    for rel in fa:
        assert (a / rel).read_bytes() == (b / rel).read_bytes(), rel


def test_every_identifier_is_in_a_range_nothing_real_holds(rendered):
    camp = json.loads((rendered / "campus" / "snapshot-1.json").read_text())
    cons = json.loads((rendered / "consortium" / "snapshot-1.json").read_text())
    orcids = {p["orcid"] for p in camp["people"] if p["orcid"]}
    orcids |= {c["orcid"] for c in cons["clusters"] if c["orcid"]}
    assert orcids
    for o in orcids:
        digits = o.replace("-", "")
        assert digits.startswith("000999"), o            # outside ORCID's documented blocks
        assert orcid_check(digits[:15]) == digits[15], o  # but valid, so validation is exercised
    dois = {d["doi"] for d in camp["deposits"] if d["doi"]} | {
        r["ident"]["doi"] for r in cons["records"] if r["ident"].get("doi")}
    assert dois and all(re.match(r"^10\.5555/constructed\.\d{6}$", d) for d in dois)


def test_every_response_says_it_is_constructed(rig):
    r = rig.campus_app.get("/api/v1/people", params={"name": "Example"}).json()
    assert r["constructed"] is True and "invented" in r["notice"]
    r = rig.consortium_app.get("/v2/search/authors", params={"q": "Example"}).json()
    assert r["source"]["constructed"] is True
    page = rig.campus_app.get("/record/10.5555/constructed.000001").text
    assert "Constructed." in page.split("<h1>")[0]
    assert rig.campus_app.get("/authority/institutions").json()["constructed"] is True
    assert (rig.render / "roster.yaml").read_text().startswith("# CONSTRUCTED DATA")


def test_the_two_libraries_do_not_share_a_wire_format(rig):
    camp = rig.campus_app.get("/api/v1/people", params={"name": "Fern"}).json()
    cons = rig.consortium_app.get("/v2/search/authors", params={"q": "Fern"}).json()
    assert set(camp) & set(cons) == set()


def test_snapshots_and_faults_are_operator_levers(rig):
    assert rig.consortium_app.get("/health").json()["snapshot"] == 1
    set_snapshot(rig.render, rig.state, "consortium", "next")
    assert rig.consortium_app.get("/health").json()["snapshot"] == 2
    set_fault(rig.state, "campus", "ratelimit", remaining=1)
    r = rig.campus_app.get("/api/v1/people", params={"name": "Fern"})
    assert r.status_code == 429 and r.headers["retry-after"]
    assert rig.campus_app.get("/api/v1/people", params={"name": "Fern"}).status_code == 200
    set_fault(rig.state, "consortium", "down")
    assert rig.consortium_app.get("/v2/search/authors", params={"q": "x"}).status_code == 503
    set_fault(rig.state, "consortium", "clear")
    assert rig.consortium_app.get("/v2/search/authors", params={"q": "x"}).status_code == 200


def test_the_seed_carries_every_planted_case(index):
    want = {f"L{n:02d}" for n in range(1, 24)} - {"L06", "L08", "L09", "L10", "L21", "L22", "L23"}
    want |= {"L06a", "L06b", "L06c", "L06d", "L21a", "L21b"}
    assert want <= set(index["cases"]), want - set(index["cases"])


def _seed():
    import yaml
    return yaml.safe_load(SEED.read_text())


def test_a_seed_says_who_writes_with_whom_and_the_generator_keeps_to_it():
    """An institution's seed lists each collaborator's roster co-authors as
    `with:`.  A generated paper then carries an outsider only beside someone
    they write with; one with no `with:` writes with anyone."""
    import pytest
    from libraries.generator import World
    seed = _seed()
    roster = [p["key"] for p in seed["roster"] if p.get("works", True) and not p.get("left")]
    for i, c in enumerate(seed["collaborators"]):
        if c.get("generated_papers", True):
            c["with"] = [roster[i % len(roster)]]
    seed["meta"]["venues"] = ["Constructed Journal of One Thing", "Constructed Journal of Another"]
    w = World(seed)
    works = [x for x in w.build_works() if not x["case"]]
    assert works
    for x in works:
        home = {a for a in x["authors"] if w.people[a]["home"]}
        for a in x["authors"]:
            if w.people[a].get("with"):
                assert set(w.people[a]["with"]) & home, (a, x["authors"])
        assert x["venue"] in seed["meta"]["venues"]
    # A typo in `with:` is refused, not quietly left unpaired.
    seed["collaborators"][0]["with"] = ["r-nobody"]
    with pytest.raises(ValueError, match="not a roster member"):
        World(seed)


def test_the_same_named_outsider_is_marked_by_a_field_not_a_key():
    from libraries.generator import World
    seed = _seed()
    twin = next(c for c in seed["collaborators"] if c["key"] == "c-lark")
    twin["key"] = "c-anything"
    for pl in seed["planted"]:
        pl["authors"] = ["c-anything" if a == "c-lark" else a for a in pl["authors"]]
    w = World(seed)
    generated = [x for x in w.build_works() if not x["case"]]
    assert not any("c-anything" in x["authors"] for x in generated)
