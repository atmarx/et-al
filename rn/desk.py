"""The desk: Researchnet's MCP server, one door per process.

    RESEARCHNET_DOOR=read python -m rn.desk

Only the read door is built so far (build step 2): `person_summary` and
`collaborators`, for compliance and the library.  The review and faculty
doors come with build steps 4 and 6.

The desk has no outbound network access except the Groups API, holds no
source credential, and never writes a claim.  It writes one thing: the audit
log, a row for every tool call, refusals included.  Identity is never a
tool argument; it comes from the headers LibreChat stamps on the call, and
`rn.auth.Gate` decides what that identity may open.
"""

import json
import os
from contextlib import closing
from pathlib import Path

import yaml

from . import db as D
from . import read
from .auth import Gate, Groups, Refused

DOORS = ("read", "review", "faculty")


def audit(conn, actor, role, door, tool, args, subject, outcome) -> None:
    conn.execute(
        "INSERT INTO audit_log (at, actor, role, door, tool, args, subject_person_id, outcome) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (D.now(), actor or "(unknown)", role or "(none)", door, tool,
         json.dumps(args, sort_keys=True, default=str), subject, outcome))


class Desk:
    """The tools, independent of the MCP framework, so tests can call them
    with any headers they like."""

    def __init__(self, db_path, gate: Gate, door: str, link_base: str = "", constructed: bool = False):
        if door not in DOORS:
            raise ValueError(f"door must be one of {DOORS}")
        self.db_path, self.gate, self.door = db_path, gate, door
        self.link_base, self.constructed = link_base, constructed

    def _call(self, headers: dict, tool: str, args: dict, fn):
        with closing(D.connect(self.db_path)) as conn:
            try:
                email, role = self.gate.check(self.door, headers)
            except Refused:
                audit(conn, headers.get("x-user-email", "").strip().lower(), None, self.door, tool,
                      args, None, "refused")
                raise
            try:
                text, subject = fn(conn)
            except read.NotFound as e:
                audit(conn, email, role, self.door, tool, args, None, "answered")
                return str(e)
            audit(conn, email, role, self.door, tool, args, subject, "answered")
            return text

    def person_summary(self, headers: dict, person: str) -> str:
        return self._call(headers, "person_summary", {"person": person},
                          lambda c: read.person_summary(c, person, self.link_base, self.constructed))

    def collaborators(self, headers: dict, person: str, place: str = "",
                      from_year: int | None = None, to_year: int | None = None) -> str:
        args = {"person": person, "place": place, "from_year": from_year, "to_year": to_year}
        return self._call(headers, "collaborators", args,
                          lambda c: read.collaborators(c, person, place, from_year, to_year,
                                                       self.link_base, self.constructed))


def build_mcp(desk: Desk):
    from fastmcp import FastMCP
    from fastmcp.exceptions import ToolError
    from fastmcp.server.dependencies import get_http_headers

    mcp = FastMCP(f"researchnet-{desk.door}", mask_error_details=True)

    def headers() -> dict:
        # include= because get_http_headers strips authorization by default.
        return get_http_headers(include={"authorization"})

    def run(fn, *a, **kw):
        try:
            return fn(headers(), *a, **kw)
        except Refused as e:
            raise ToolError(str(e))

    if desk.door == "read":
        @mcp.tool
        def person_summary(person: str) -> str:
            """One roster member: identity status, affiliations, how many papers
            each library holds, co-author count, what is waiting on a person,
            and how old the record is.  `person` is their email or full name."""
            return run(desk.person_summary, person)

        @mcp.tool
        def collaborators(person: str, place: str = "", from_year: int | None = None,
                          to_year: int | None = None) -> str:
            """A roster member's co-authors, each with the institution listed on
            the shared papers, its country and region, the papers, and which
            library says so.  `place` filters by the institution's location: a
            UN M49 region (Africa, Americas, Asia, Europe, Oceania), a
            sub-region (Western Europe), or a two-letter country code.  Location
            is always the institution's, never the person's."""
            return run(desk.collaborators, person, place, from_year, to_year)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request):
        from starlette.responses import JSONResponse
        try:
            with closing(D.connect(desk.db_path)) as c:
                n = c.execute("SELECT count(*) FROM roster_entry").fetchone()[0]
            return JSONResponse({"status": "ok", "door": desk.door, "roster": n})
        except Exception as e:
            return JSONResponse({"status": "degraded", "error": type(e).__name__}, status_code=503)

    return mcp


def from_env() -> Desk:
    door = os.environ.get("RESEARCHNET_DOOR", "read")
    db_path = os.environ.get("RESEARCHNET_DB", "/data/researchnet.sqlite")
    roles = yaml.safe_load(Path(os.environ.get("RESEARCHNET_ROLES", "/config/roles.yaml")).read_text()) or {}
    groups = Groups(os.environ["GROUPS_BASE_URL"], os.environ["GROUPS_AUTH_URL"],
                    os.environ["GROUPS_CLIENT_ID"], os.environ["GROUPS_CLIENT_SECRET"])

    def on_roster(email: str) -> bool:
        with closing(D.connect(db_path)) as c:
            return c.execute("SELECT 1 FROM roster_entry WHERE email=? AND active=1", (email,)).fetchone() is not None

    tokens = {d: os.environ.get(f"RESEARCHNET_TOKEN_{d.upper()}", "") for d in DOORS}
    gate = Gate(tokens, roles.get("roles") or {}, groups, on_roster)
    return Desk(db_path, gate, door, os.environ.get("RESEARCHNET_LINK_BASE", ""),
                os.environ.get("RESEARCHNET_CONSTRUCTED", "") == "1")


if __name__ == "__main__":
    build_mcp(from_env()).run(transport="http", host="0.0.0.0", port=8080)
