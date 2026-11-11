"""The desk: Researchnet's MCP server, one door per process.

    RESEARCHNET_DOOR=read python -m rn.desk

Built so far: the read door (`person_summary`, `collaborators`) for
compliance and the library, and the review door (`review_queue`, `decide`,
`withdraw_decision`, `propose_match`, `mark_reviewed`, `start_pass`,
`refresh_person`).  On the review door the library may list identity
candidates and propose a match; everything else there is compliance's,
and `rn.review` says no to anyone else.  The faculty door comes next.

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
from . import read, review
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
                text, subject = fn(conn, email, role)
            except review.Declined as e:
                audit(conn, email, role, self.door, tool, args, None, "declined")
                return str(e)
            except read.NotFound as e:
                audit(conn, email, role, self.door, tool, args, None, "answered")
                return str(e)
            audit(conn, email, role, self.door, tool, args, subject, "answered")
            return text

    # ---- read door ----

    def person_summary(self, headers: dict, person: str) -> str:
        return self._call(headers, "person_summary", {"person": person},
                          lambda c, who, role: read.person_summary(c, person, self.link_base,
                                                                   self.constructed, role))

    def collaborators(self, headers: dict, person: str, place: str = "",
                      from_year: int | None = None, to_year: int | None = None, offset: int = 0) -> str:
        args = {"person": person, "place": place, "from_year": from_year, "to_year": to_year,
                "offset": offset}
        return self._call(headers, "collaborators", args,
                          lambda c, who, role: read.collaborators(c, person, place, from_year, to_year,
                                                                  self.link_base, self.constructed, role,
                                                                  offset))

    # ---- review door ----

    def review_queue(self, headers: dict, kind: str = "") -> str:
        return self._call(headers, "review_queue", {"kind": kind},
                          lambda c, who, role: review.queue(c, kind, role, self.link_base, self.constructed))

    def decide(self, headers: dict, item: str, decision: str, reason: str) -> str:
        return self._call(headers, "decide", {"item": item, "decision": decision, "reason": reason},
                          lambda c, who, role: review.decide(c, who, role, item, decision, reason))

    def withdraw_decision(self, headers: dict, decision: str) -> str:
        return self._call(headers, "withdraw_decision", {"decision": decision},
                          lambda c, who, role: review.withdraw_decision(c, who, role, decision))

    def propose_match(self, headers: dict, item: str, reason: str) -> str:
        return self._call(headers, "propose_match", {"item": item, "reason": reason},
                          lambda c, who, role: review.propose_match(c, who, role, item, reason))

    def mark_reviewed(self, headers: dict, person: str) -> str:
        return self._call(headers, "mark_reviewed", {"person": person},
                          lambda c, who, role: review.mark_reviewed(c, who, role, person))

    def start_pass(self, headers: dict, people: list[str] | None = None) -> str:
        return self._call(headers, "start_pass", {"people": people},
                          lambda c, who, role: review.request_pass(c, who, role, people or None))

    def refresh_person(self, headers: dict, person: str) -> str:
        return self._call(headers, "refresh_person", {"person": person},
                          lambda c, who, role: review.request_pass(c, who, role, [person]))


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
                          to_year: int | None = None, offset: int = 0) -> str:
            """A roster member's co-authors, each with the institution listed on
            the shared papers, its country and region, the papers, and which
            library says so.  `place` filters by the institution's location: a
            UN M49 region (Africa, Americas, Asia, Europe, Oceania), a
            sub-region (Western Europe), or a two-letter country code.  Location
            is always the institution's, never the person's.  Answers a page
            of 40 rows, most shared papers first, and says how many are left;
            `offset` asks for the next page."""
            return run(desk.collaborators, person, place, from_year, to_year, offset)

    if desk.door == "review":
        @mcp.tool
        def review_queue(kind: str = "") -> str:
            """What waits on a person: identity candidates (I), conflicts (C),
            quarantined records (Q) and institution checks (K), each with its
            ID and the evidence code counted.  No titles and no affiliation
            text: papers are links.  `kind` narrows it to identity, conflict,
            quarantine or institution."""
            return run(desk.review_queue, kind)

        @mcp.tool
        def decide(item: str, decision: str, reason: str) -> str:
            """Record the person's stated decision on one item.  `item` is its
            ID (C2).  `decision` and `reason` come from the fixed lists the
            tool gives; call it with empty values to see them.  It writes on
            the call; withdraw_decision undoes it."""
            return run(desk.decide, item, decision, reason)

        @mcp.tool
        def withdraw_decision(decision: str) -> str:
            """Undo one decision by its ID (D7).  The item reopens and what the
            decision added is removed; the sources' own claims were never
            changed."""
            return run(desk.withdraw_decision, decision)

        @mcp.tool
        def propose_match(item: str, reason: str) -> str:
            """Propose that an identity candidate (I4) is the roster member,
            with a reason from a fixed list.  Someone in research compliance
            other than the proposer confirms or rejects it."""
            return run(desk.propose_match, item, reason)

        @mcp.tool
        def mark_reviewed(person: str) -> str:
            """Record that this roster member's record was reviewed today."""
            return run(desk.mark_reviewed, person)

        @mcp.tool
        def start_pass(people: list[str] | None = None) -> str:
            """Queue a pass over the whole roster, or over these people (emails
            or full names).  The worker runs it; this only queues it."""
            return run(desk.start_pass, people)

        @mcp.tool
        def refresh_person(person: str) -> str:
            """Queue a pass over one roster member now."""
            return run(desk.refresh_person, person)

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
    gate = Gate(tokens, roles.get("roles") or {}, groups, on_roster,
                contact=os.environ.get("RESEARCHNET_CONTACT", ""))
    return Desk(db_path, gate, door, os.environ.get("RESEARCHNET_LINK_BASE", ""),
                os.environ.get("RESEARCHNET_CONSTRUCTED", "") == "1")


if __name__ == "__main__":
    build_mcp(from_env()).run(transport="http", host="0.0.0.0", port=8080)
