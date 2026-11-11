"""What must never exist, and who must never get in.

The auth tests are written as if every door's token had leaked, because on
one instance it effectively has (docs/staff-portal.md, departure 2): the
token is presented correctly in every refusal case below, and the group
check is what says no.
"""

import re
import sqlite3

import pytest

from etal import db as D
from etal.auth import Gate, GroupsUnavailable, Refused
from etal.desk import Desk

TOKENS = {"read": "tok-read", "review": "tok-review", "faculty": "tok-faculty"}
ROLES = {"compliance": {"group": "g-compliance", "doors": ["read", "review"]},
         "library": {"group": "g-library", "doors": ["read"]}}


class FakeGroups:
    def __init__(self, members: dict[str, set], up: bool = True):
        self.members_by_group, self.up, self.calls = members, up, 0

    def members(self, group_id):
        self.calls += 1
        if not self.up:
            raise GroupsUnavailable("down")
        return frozenset(self.members_by_group.get(group_id, set()))


def H(email, door="read", token=None):
    return {"authorization": f"Bearer {token or TOKENS[door]}", "x-user-email": email}


@pytest.fixture
def groups():
    return FakeGroups({"g-compliance": {"officer@example.edu"}, "g-library": {"librarian@example.edu"}})


@pytest.fixture
def desk(passed, groups):
    def on_roster(e):
        return passed.conn.execute("SELECT 1 FROM roster_entry WHERE email=? AND active=1", (e,)).fetchone() is not None
    return Desk(passed.db_path, Gate(TOKENS, ROLES, groups, on_roster), "read",
                link_base="http://campus/record", constructed=True)


# ---- absence -----------------------------------------------------------------------

def test_no_table_that_describes_a_person_has_a_location(tmp_path):
    conn = D.connect(tmp_path / "x.sqlite")
    banned = ("country", "nationality", "citizenship", "birth", "origin", "location", "region", "city")
    for t in ("person", "roster_entry", "claim_identifier", "claim_authorship", "identity_candidate"):
        cols = [r[1].lower() for r in conn.execute(f"PRAGMA table_info({t})")]
        assert not [c for c in cols if any(b in c for b in banned)], (t, cols)
    with_country = [t for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
                    if any("country" in r[1] for r in conn.execute(f"PRAGMA table_info({t})"))]
    assert with_country == ["institution"]


def test_the_audit_log_is_append_only(tmp_path):
    conn = D.connect(tmp_path / "x.sqlite")
    conn.execute("INSERT INTO audit_log (at, actor, role, door, tool, args, outcome) "
                 "VALUES ('t','a','r','read','x','{}','answered')")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("UPDATE audit_log SET actor='b'")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("DELETE FROM audit_log")


# ---- the gate ---------------------------------------------------------------------

def test_a_leaked_token_with_an_outsider_is_refused(desk):
    with pytest.raises(Refused, match="research compliance and the library"):
        desk.person_summary(H("someone@example.edu"), "fern.example@example.edu", purpose="correction-or-identity-work")


def test_a_roster_member_cannot_use_the_staff_door(desk):
    with pytest.raises(Refused):
        desk.collaborators(H("fern.example@example.edu"), "reed.placeholder@example.edu", purpose="correction-or-identity-work")


def test_a_wrong_or_missing_token_is_refused_for_anyone(desk):
    with pytest.raises(Refused, match="portal's own chat"):
        desk.person_summary(H("officer@example.edu", token="nope"), "fern.example@example.edu", purpose="correction-or-identity-work")
    with pytest.raises(Refused, match="portal's own chat"):
        desk.person_summary({"x-user-email": "officer@example.edu"}, "fern.example@example.edu", purpose="correction-or-identity-work")
    # Another door's token doesn't open this one.
    with pytest.raises(Refused, match="portal's own chat"):
        desk.person_summary(H("officer@example.edu", token=TOKENS["faculty"]), "fern.example@example.edu", purpose="correction-or-identity-work")


def test_an_unfilled_identity_header_is_refused(desk):
    with pytest.raises(Refused, match="who is asking"):
        desk.person_summary(H("{{LIBRECHAT_USER_EMAIL}}"), "fern.example@example.edu", purpose="correction-or-identity-work")


def test_compliance_and_library_both_read(desk):
    assert "Fern Example" in desk.person_summary(H("officer@example.edu"), "fern.example@example.edu", purpose="correction-or-identity-work")
    assert "Co-authors of Fern Example" in desk.collaborators(H("librarian@example.edu"),
                                                              "fern.example@example.edu", purpose="correction-or-identity-work")


def test_groups_down_with_a_cold_cache_refuses(passed):
    g = FakeGroups({}, up=False)
    d = Desk(passed.db_path, Gate(TOKENS, ROLES, g, lambda e: True), "read")
    with pytest.raises(Refused, match="can't check who is allowed"):
        d.person_summary(H("officer@example.edu"), "fern.example@example.edu", purpose="correction-or-identity-work")


def test_the_real_groups_client_caches_five_minutes_then_refuses_cold():
    import httpx
    from etal.auth import Groups
    state = {"up": True, "gets": 0}

    def handler(request: httpx.Request):
        if request.url.path == "/v2/oauth2/token":
            return httpx.Response(200, json={"access_token": "t", "resource_server": "groups.api.globus.org",
                                             "expires_in": 3600})
        state["gets"] += 1
        if not state["up"]:
            return httpx.Response(503)
        return httpx.Response(200, json={"memberships": [
            {"username": "Officer@Example.edu", "status": "active"},
            {"username": "former@example.edu", "status": "left"}]})

    now = [0.0]
    g = Groups("http://groups", "http://auth", "id", "secret",
               client=httpx.Client(transport=httpx.MockTransport(handler)), clock=lambda: now[0])
    assert g.members("g1") == {"officer@example.edu"}
    state["up"] = False
    now[0] = 299.0
    assert g.members("g1") == {"officer@example.edu"}     # warm: no call
    assert state["gets"] == 1
    now[0] = 301.0
    with pytest.raises(GroupsUnavailable):
        g.members("g1")


def test_every_call_is_audited_refusals_included(desk, passed):
    before = passed.conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]
    desk.person_summary(H("officer@example.edu"), "fern.example@example.edu", purpose="correction-or-identity-work")
    with pytest.raises(Refused):
        desk.person_summary(H("someone@example.edu"), "reed.placeholder@example.edu", purpose="correction-or-identity-work")
    rows = passed.conn.execute("SELECT actor, role, tool, args, subject_person_id, outcome FROM audit_log "
                               "ORDER BY id DESC LIMIT 2").fetchall()
    assert passed.conn.execute("SELECT count(*) FROM audit_log").fetchone()[0] == before + 2
    refused, answered = rows
    assert refused["outcome"] == "refused" and refused["actor"] == "someone@example.edu"
    assert answered["outcome"] == "answered" and answered["role"] == "compliance"
    assert answered["subject_person_id"] == passed.person("fern.example@example.edu")


# ---- what the read door says ----------------------------------------------------------

def test_the_region_filter_is_about_institutions(desk):
    text = desk.collaborators(H("officer@example.edu"), "fern.example@example.edu", place="Europe", purpose="correction-or-identity-work")
    assert "Co-authors of Fern Example at institutions in Europe" in text
    rows = [r for r in text.splitlines() if r.startswith("| ") and not r.startswith("| co-author")]
    assert rows and all("Europe)" in r for r in rows)


def test_a_place_that_is_not_a_region_is_said_plainly(desk):
    assert "isn't a region I know" in desk.collaborators(H("officer@example.edu"),
                                                         "fern.example@example.edu", place="Narnia", purpose="correction-or-identity-work")


def test_answers_carry_age_and_the_constructed_line(desk):
    text = desk.person_summary(H("officer@example.edu"), "fern.example@example.edu", purpose="correction-or-identity-work")
    assert "Fetched in pass" in text and text.rstrip().endswith("is invented.")


def test_a_shared_name_is_listed_not_guessed(desk, passed):
    passed.conn.execute("INSERT INTO person (display_name, kind) VALUES ('Fern Example', 'roster')")
    pid = passed.conn.execute("SELECT max(id) FROM person").fetchone()[0]
    passed.conn.execute("INSERT INTO roster_entry (person_id, email, name, department, active, added_by, "
                        "updated_at) VALUES (?, 'fern.other@example.edu', 'Fern Example', 'History', 1, 't', 't')",
                        (pid,))
    text = desk.person_summary(H("officer@example.edu"), "Fern Example", purpose="correction-or-identity-work")
    assert "2 roster members are named Fern Example" in text


# ---- what Piper's first model run asked for (11-11) -------------------------------------

def test_a_long_co_author_table_comes_in_pages_that_say_what_is_left(desk):
    first = desk.collaborators(H("officer@example.edu"), "fern.example@example.edu", purpose="correction-or-identity-work")
    m = re.search(r"Rows 1 to (\d+) of (\d+); (\d+) more not shown.  Ask again with offset (\d+)", first)
    assert m and int(m.group(2)) > int(m.group(1)) and len(first) < 20000
    second = desk.collaborators(H("officer@example.edu"), "fern.example@example.edu", offset=int(m.group(4)), purpose="correction-or-identity-work")
    assert f"Rows {int(m.group(4)) + 1} to" in second or "co-author records" in second
    rows = lambda t: {r.split(" | ")[0] + r.split(" | ")[3] for r in t.splitlines() if r.startswith("| ") and "---" not in r and not r.startswith("| co-author")}  # noqa: E731
    assert not rows(first) & rows(second)
    assert "nothing from row 100001 on" in desk.collaborators(H("officer@example.edu"),
                                                             "fern.example@example.edu", offset=100000, purpose="correction-or-identity-work")


def test_a_quarantined_paper_is_never_folded_into_and_n_more(passed, desk):
    db = passed.conn
    for (email,) in db.execute("SELECT email FROM roster_entry WHERE active=1").fetchall():
        pid = passed.person(email)
        held = {r[0] for r in db.execute(
            "SELECT DISTINCT w.doi FROM quarantine q JOIN work w ON w.id=q.work_id JOIN claim_authorship a "
            "ON a.work_id=w.id WHERE q.status='open' AND a.person_id=? AND w.doi IS NOT NULL AND EXISTS "
            "(SELECT 1 FROM claim_authorship b WHERE b.work_id=w.id AND b.person_id<>?)", (pid, pid))}
        if not held:
            continue
        pages, offset = "", 0
        while True:
            t = desk.collaborators(H("officer@example.edu"), email, offset=offset, purpose="correction-or-identity-work")
            pages += t
            m = re.search(r"Ask again with offset (\d+)", t)
            if not m:
                break
            offset = int(m.group(1))
        for doi in held:
            assert f"{doi} (quarantined" in pages, (email, doi)


def test_a_refusal_names_where_to_go(passed, groups):
    d = Desk(passed.db_path, Gate(TOKENS, ROLES, groups, lambda e: False, contact="compliance@example.edu"), "read")
    with pytest.raises(Refused, match=r"contact research compliance \(compliance@example.edu\)"):
        d.person_summary(H("someone@example.edu"), "fern.example@example.edu", purpose="correction-or-identity-work")
