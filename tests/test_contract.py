"""The contract: a door as an OAuth 2.1 resource server, every tool's
hints, and the reusable parts kept liftable (docs/remote-mcp-contract.md,
steps 1 and 2).

The HTTP tests run the real MCP app in process against a test issuer whose
key the test makes, so what is checked is the server a host would reach.
"""

import ast
import asyncio
import contextlib
import json
import logging
from pathlib import Path

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.exceptions import ToolError
from fastmcp.server.auth.providers.jwt import RSAKeyPair

from etal import annotations, resource
from etal.auth import Gate
from etal.desk import DOORS, Desk, build_mcp

from test_faculty import FERN, OFFICER, ROLES, Groups, fac  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]
ISSUER = "https://issuer.example.edu/realms/test"
AUDIENCE = "et-al-read"
PUBLIC = "https://et-al-read.example.edu"
KEY = RSAKeyPair.generate()


def token(email=OFFICER, aud=AUDIENCE, iss=ISSUER, expires=600, key=KEY, **claims):
    return key.create_token(subject=email, issuer=iss, audience=aud, expires_in_seconds=expires,
                            additional_claims={"email": email, "email_verified": True, **claims})


def _door(fac, door="read"):
    roles = {**ROLES, "owner": {"group": "g-owner", "doors": ["owner"]}}

    def on_roster(e):
        return fac.conn.execute("SELECT 1 FROM roster_entry WHERE email=? AND active=1", (e,)).fetchone() is not None
    return Desk(fac.db_path, Gate(roles, Groups(), on_roster), door)


def _app(fac):
    auth = resource.provider(ISSUER, AUDIENCE, PUBLIC, public_key=KEY.public_key)
    return build_mcp(_door(fac), auth).http_app(path="/mcp")


@contextlib.asynccontextmanager
async def _client(app, bearer=None, headers=None):
    """A real MCP client over Streamable HTTP, into the app in process."""
    def factory(headers=None, timeout=None, auth=None, **kw):
        return httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url=PUBLIC, headers=headers,
                                 timeout=timeout, auth=auth)
    h = dict(headers or {})
    if bearer:
        h["Authorization"] = f"Bearer {bearer}"
    async with app.router.lifespan_context(app):
        async with Client(StreamableHttpTransport(f"{PUBLIC}/mcp", headers=h, httpx_client_factory=factory)) as c:
            yield c


async def _raw(app, bearer=None):
    """One bare POST, as a host's first call would be, with or without a token."""
    h = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
    if bearer:
        h["authorization"] = f"Bearer {bearer}"
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "test", "version": "0"}}}
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url=PUBLIC) as c:
            r = await c.post("/mcp", headers=h, json=body)
            meta = await c.get("/.well-known/oauth-protected-resource/mcp")
    return r, meta


# ---- step 1: the door as a resource server --------------------------------------------

def test_no_token_gets_a_401_that_points_at_the_metadata_which_names_the_issuer(fac):
    r, meta = asyncio.run(_raw(_app(fac)))
    assert r.status_code == 401
    assert "resource_metadata=" in r.headers.get("www-authenticate", "")
    assert meta.status_code == 200 and ISSUER in json.dumps(meta.json()["authorization_servers"])


@pytest.mark.parametrize("bad", [
    {"aud": "someone-else"},                       # a token for another server
    {"aud": None},                                 # a token with no audience
    {"iss": "https://elsewhere.example.edu"},      # another issuer
    {"expires": -60},                              # expired
    {"key": RSAKeyPair.generate()},                # signed by a key that isn't the issuer's
])
def test_a_token_that_isnt_for_this_door_gets_a_401(fac, bad):
    r, _ = asyncio.run(_raw(_app(fac), token(**bad)))
    assert r.status_code == 401, bad


def test_the_door_looks_for_its_own_audience_among_several(fac):
    # The realm puts course clients into `aud` too (@geordi, 11-11): this
    # door's value anywhere in the list passes, and a list without it fails.
    r, _ = asyncio.run(_raw(_app(fac), token(aud=["chem101-2026fall", AUDIENCE])))
    assert r.status_code == 200
    r, _ = asyncio.run(_raw(_app(fac), token(aud=["chem101-2026fall", "et-al-review"])))
    assert r.status_code == 401


def test_unset_the_audience_is_the_doors_own_resource_url(fac):
    auth = resource.provider(ISSUER, "", PUBLIC, public_key=KEY.public_key)
    app = build_mcp(_door(fac), auth).http_app(path="/mcp")
    r, meta = asyncio.run(_raw(app, token(aud=f"{PUBLIC}/mcp")))
    assert r.status_code == 200 and meta.json()["resource"].rstrip("/") == f"{PUBLIC}/mcp"
    r, _ = asyncio.run(_raw(app, token(aud=AUDIENCE)))
    assert r.status_code == 401


def test_a_good_token_is_answered_and_the_role_check_is_still_the_boundary(fac):
    async def go():
        async with _client(_app(fac), token()) as c:
            ok = await c.call_tool("person_summary", {"person": FERN, "purpose": "award-condition"})
        async with _client(_app(fac), token(FERN)) as c:
            with pytest.raises(ToolError, match="staff tools answer research compliance and the library"):
                await c.call_tool("person_summary", {"person": FERN, "purpose": "award-condition"})
        return ok
    ok = asyncio.run(go())
    assert "Fern Example" in ok.content[0].text
    assert fac.conn.execute("SELECT actor FROM audit_log WHERE outcome='answered'").fetchone()[0] == OFFICER


def test_a_header_naming_someone_else_changes_nothing(fac):
    # Fern's own token, and a header that says she is the officer.
    async def go():
        async with _client(_app(fac), token(FERN), headers={"X-User-Email": OFFICER}) as c:
            with pytest.raises(ToolError):
                await c.call_tool("person_summary", {"person": FERN, "purpose": "award-condition"})
    asyncio.run(go())
    rows = fac.conn.execute("SELECT actor, outcome FROM audit_log").fetchall()
    assert [tuple(r) for r in rows] == [(FERN, "refused")]


def test_no_token_text_is_written_to_the_audit_log_or_the_services_log(fac, caplog):
    t = token()
    caplog.set_level(logging.DEBUG)

    async def go():
        async with _client(_app(fac), t) as c:
            await c.call_tool("person_summary", {"person": FERN, "purpose": "award-condition"})
    asyncio.run(go())
    body = t.split(".")[1]
    for row in fac.conn.execute("SELECT * FROM audit_log"):
        assert not any(body in str(v) for v in tuple(row))
    assert body not in caplog.text


def test_a_door_without_issuer_audience_and_address_refuses_to_start():
    with pytest.raises(ValueError, match="no unauthenticated mode"):
        resource.provider("", AUDIENCE, PUBLIC, public_key=KEY.public_key)
    with pytest.raises(ValueError, match="no unauthenticated mode"):
        resource.provider(ISSUER, AUDIENCE, "", public_key=KEY.public_key)


def test_without_a_verified_token_the_mcp_layer_answers_no_one(fac):
    # No provider at all: nothing is verified, so no claims reach the Gate.
    async def go():
        async with Client(build_mcp(_door(fac))) as c:
            with pytest.raises(ToolError, match="who is asking"):
                await c.call_tool("person_summary", {"person": FERN, "purpose": "award-condition"})
    asyncio.run(go())


def test_the_role_can_come_from_a_claim_on_the_token(fac):
    roles = {"compliance": {"doors": ["read"], "claim": "et-al-compliance"}}
    gate = Gate(roles, None, lambda e: True, role_source="claim", role_claim="groups")
    assert gate.check("read", {"email": "a@example.edu", "email_verified": True, "groups": ["et-al-compliance"]}) == ("a@example.edu",
                                                                                           "compliance")
    assert gate.check("read", {"email": "B@Example.edu", "email_verified": True, "groups": "x et-al-compliance"})[0] == "b@example.edu"
    with pytest.raises(Exception, match="staff tools"):
        gate.check("read", {"email": "a@example.edu", "email_verified": True, "groups": ["something-else"]})


# ---- step 2: every tool says whether it writes ----------------------------------------

def test_every_registered_tool_has_its_row_and_all_four_hints(fac):
    async def tools(door):
        async with Client(build_mcp(_door(fac, door))) as c:
            return {t.name: t.annotations.model_dump(exclude_none=True) for t in await c.list_tools()}
    for door in DOORS:
        got = asyncio.run(tools(door))
        assert set(got) == set(annotations.TOOLS[door]), door
        for name, hints in got.items():
            want = annotations.TOOLS[door][name]
            assert {k: hints.get(k) for k in want} == want, (door, name)


def test_the_writes_are_the_ones_the_contract_names():
    writes = {t for d in annotations.TOOLS.values() for t, h in d.items() if not h["readOnlyHint"]}
    assert writes == {"decide", "withdraw_decision", "propose_match", "withdraw_proposal", "mark_reviewed",
                      "start_pass", "refresh_person", "add_people", "withdraw_addition",
                      "confirm_my_orcid", "flag_error", "withdraw_flag"}
    assert not any(h["destructiveHint"] for d in annotations.TOOLS.values() for h in d.values())


# ---- the reusable parts stay liftable -------------------------------------------------

APPLICATION = {"purpose", "review", "faculty", "rollup", "notice", "read", "oversight", "desk", "passes"}


@pytest.mark.parametrize("module", ["auth", "resource", "annotations", "audit"])
def test_the_pattern_imports_nothing_from_the_application(module):
    tree = ast.parse((ROOT / "etal" / f"{module}.py").read_text())
    named = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            named |= {(n.module or "").split(".")[-1]} | {a.name for a in n.names}
        elif isinstance(n, ast.Import):
            named |= {a.name.split(".")[-1] for a in n.names}
    assert not named & APPLICATION, (module, named & APPLICATION)


def test_the_lookup_descriptions_ask_for_the_first_reason_even_when_it_will_be_refused(fac):
    # Piper's ninth run: with no instructions, the model refused "promotion"
    # itself, the tool never heard it, and a relabel was answered.
    async def tools():
        async with Client(build_mcp(_door(fac))) as c:
            return {t.name: t.description for t in await c.list_tools()}
    got = asyncio.run(tools())
    for name in ("person_summary", "collaborators", "who_published_with"):
        assert "even one you expect the tool to refuse" in got[name], name
        assert "Never turn a reason down yourself" in got[name], name
        assert "If the asker has stated no reason, call with none; never supply one." in got[name], name


@pytest.mark.parametrize("verified", [False, None, "true"])
def test_an_unverified_email_is_no_identity(fac, verified):
    # Vex, 11-19: everything a door answers or logs is keyed on the address.
    claims = {} if verified is None else {"email_verified": verified}
    r, _ = asyncio.run(_raw(_app(fac), token(**claims) if claims else
                            KEY.create_token(subject=OFFICER, issuer=ISSUER, audience=AUDIENCE,
                                             additional_claims={"email": OFFICER})))
    assert r.status_code == 200          # the token is valid; the person isn't known
    async def go():
        async with _client(_app(fac), token(**claims) if claims else
                           KEY.create_token(subject=OFFICER, issuer=ISSUER, audience=AUDIENCE,
                                            additional_claims={"email": OFFICER})) as c:
            with pytest.raises(ToolError, match="who is asking"):
                await c.call_tool("person_summary", {"person": FERN, "purpose": "award-condition"})
    asyncio.run(go())
