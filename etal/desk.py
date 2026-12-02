"""The desk: Et Al's MCP server, one door per process.

    ETAL_DOOR=read python -m etal.desk

Four doors:
  * read (compliance and the library): `person_summary`, `collaborators`,
    `rollup`, `who_published_with`.  A lookup of a person states its
    purpose from a fixed list (etal.purpose), and the person sees it.
  * review: `review_queue`, `decide`, `withdraw_decision`, `propose_match`,
    `withdraw_proposal`, `mark_reviewed`, `start_pass`, `refresh_person`.  The library may list
    identity candidates and propose a match; everything else there is
    compliance's, and `etal.review` says no to anyone else.
  * faculty (every active roster member, about themselves only):
    `my_record`, `my_lookups`, `confirm_my_orcid`, `flag_error`,
    `withdraw_flag`.
  * owner (the program owner): `lookup_log`, the report of every staff
    lookup, and nothing in the record.  Each reading is logged.

The desk has no outbound network access except the Groups API and holds no
source credential.  It never writes a source's claim.  What it does write:
the audit log, a row for every tool call, refusals included; staff
decisions, each one more claim with source = staff; and a faculty member's
own flags and offered ORCID, which change nothing until staff or the worker
act on them.  Identity is never a tool argument: it is a claim on a token the
institution's sign-in issued, verified before any tool runs (etal.resource),
and `etal.auth.Gate` decides what that identity may open.  Every tool says
whether it writes (etal.annotations).
"""

import os
from contextlib import closing
from pathlib import Path

import yaml

from . import db as D
from . import additions, faculty, oversight, purpose, read, review, rollup
from . import annotations, resource
from .audit import audit
from .auth import Gate, Groups, Refused

DOORS = ("read", "review", "faculty", "owner")


class Desk:
    """The tools, independent of the MCP framework, so tests can call them
    with any claims they like.  `caller` is a verified token's claims."""

    def __init__(self, db_path, gate: Gate, door: str, link_base: str = "", constructed: bool = False,
                 institution: str = "", disclosure_role: str = "compliance"):
        if door not in DOORS:
            raise ValueError(f"door must be one of {DOORS}")
        self.db_path, self.gate, self.door = db_path, gate, door
        self.link_base, self.constructed, self.institution = link_base, constructed, institution
        self.disclosure_role = disclosure_role

    def _call(self, caller: dict, tool: str, args: dict, fn):
        with closing(D.connect(self.db_path)) as conn:
            try:
                email, role = self.gate.check(self.door, caller)
            except Refused:
                audit(conn, self.gate.identity(caller), None, self.door, tool, args, None, "refused")
                raise
            try:
                text, subject, *why = fn(conn, email, role)
            except review.Declined as e:
                # A refused purpose keeps who it named and what was stated (etal.purpose).
                audit(conn, email, role, self.door, tool, args, getattr(e, "subject", None), "declined",
                      getattr(e, "purpose", None), getattr(e, "cites", None), getattr(e, "refused_for", None),
                      getattr(e, "refused_purpose", None))
                return str(e)
            except read.NotFound as e:
                audit(conn, email, role, self.door, tool, args, None, "answered")
                return str(e)
            audit(conn, email, role, self.door, tool, args, subject, "answered", *why)
            return text

    # ---- read door ----

    def _purpose(self, c, who, role, person, why, cites):
        """A lookup of one person states its purpose before it answers."""
        pid = read.find_roster(c, person)["person_id"]
        return purpose.check(c, role, why, cites, pid, self.disclosure_role, asker=who, key=f"P{pid}")

    def person_summary(self, caller: dict, person: str, purpose: str = "", cites: str = "") -> str:
        def run(c, who, role):
            why = self._purpose(c, who, role, person, purpose, cites)
            return (*read.person_summary(c, person, self.link_base, self.constructed, role), *why)
        return self._call(caller, "person_summary", {"person": person, "purpose": purpose, "cites": cites}, run)

    def collaborators(self, caller: dict, person: str, place: str = "",
                      from_year: int | None = None, to_year: int | None = None, offset: int = 0,
                      coauthor: str = "", purpose: str = "", cites: str = "", institution: str = "") -> str:
        args = {"person": person, "place": place, "from_year": from_year, "to_year": to_year,
                "offset": offset, "coauthor": coauthor, "purpose": purpose, "cites": cites,
                "institution": institution}

        def run(c, who, role):
            why = self._purpose(c, who, role, person, purpose, cites)
            return (*read.collaborators(c, person, place, from_year, to_year, self.link_base, self.constructed,
                                        role, offset, coauthor, institution), *why)
        return self._call(caller, "collaborators", args, run)

    def rollup(self, caller: dict, group_by: str, department: str = "", college: str = "",
               institution: str = "", place: str = "", from_year: int | None = None,
               to_year: int | None = None, offset: int = 0, everyone: bool = False) -> str:
        args = {"group_by": group_by, "department": department, "college": college, "institution": institution,
                "place": place, "from_year": from_year, "to_year": to_year, "offset": offset, "everyone": everyone}

        def run(c, who, role):
            # A rollup says whose papers it counts.  Left open, "how many in
            # History…" came back as the whole roster's count, 2 of 3
            # (Piper's seventh run), so the scope is asked for, never assumed.
            if not (department or "").strip() and not (college or "").strip() and not everyone:
                raise review.Declined("A rollup says whose papers it counts: a department, a college, or everyone "
                                      "on the roster.  Nothing was counted.  If the question names a department "
                                      "or college, pass it; if it means the whole roster, say everyone.")
            return rollup.rollup(c, group_by, department, college, institution, place, from_year, to_year, offset,
                                 role, self.constructed)
        return self._call(caller, "rollup", args, run)

    def who_published_with(self, caller: dict, laboratory: str, reason: str = "",
                           from_year: int | None = None, to_year: int | None = None, cites: str = "") -> str:
        args = {"laboratory": laboratory, "reason": reason, "from_year": from_year, "to_year": to_year,
                "cites": cites}

        def run(c, who, role):
            if role != "compliance":
                raise review.Declined("Only research compliance can ask a question that returns names.  "
                                      "Counts by institution are in `rollup`.")
            if not (reason or "").strip():
                return ("This question takes a laboratory from the list counsel signs and a reason.  "
                        + purpose.office_list(role, self.disclosure_role, names=True)), None
            lab_id = rollup._institution(c, laboratory)
            key = f"L{lab_id}" if lab_id else "L:" + " ".join((laboratory or "").lower().split())
            why, held = purpose.check(c, role, reason, cites, None, self.disclosure_role, names=True,
                                      asker=who, key=key)
            text, people = rollup.who_published_with(c, laboratory, why, from_year, to_year, self.link_base,
                                                     self.constructed, held)
            # One row per person returned, each a lookup of that person, naming
            # the laboratory by its authority ID so their entry can say which.
            lab = {**args, "laboratory_id": rollup._institution(c, laboratory)}
            for pid in people:
                audit(c, who, role, self.door, "who_published_with", lab, pid, "answered", why, held)
            return text, None
        return self._call(caller, "who_published_with", args, run)

    # ---- review door ----

    def review_queue(self, caller: dict, kind: str = "") -> str:
        return self._call(caller, "review_queue", {"kind": kind},
                          lambda c, who, role: review.queue(c, kind, role, self.link_base, self.constructed))

    def decide(self, caller: dict, item: str, decision: str, reason: str, cites: str = "") -> str:
        return self._call(caller, "decide", {"item": item, "decision": decision, "reason": reason, "cites": cites},
                          lambda c, who, role: review.decide(c, who, role, item, decision, reason,
                                                             self.link_base, cites))

    def withdraw_decision(self, caller: dict, decision: str, reason: str = "") -> str:
        return self._call(caller, "withdraw_decision", {"decision": decision, "reason": reason},
                          lambda c, who, role: review.withdraw_decision(c, who, role, decision, reason))

    def withdraw_proposal(self, caller: dict, item: str) -> str:
        return self._call(caller, "withdraw_proposal", {"item": item},
                          lambda c, who, role: review.withdraw_proposal(c, who, role, item))

    def propose_match(self, caller: dict, item: str, reason: str, cites: str = "") -> str:
        return self._call(caller, "propose_match", {"item": item, "reason": reason, "cites": cites},
                          lambda c, who, role: review.propose_match(c, who, role, item, reason, cites))

    def mark_reviewed(self, caller: dict, person: str) -> str:
        return self._call(caller, "mark_reviewed", {"person": person},
                          lambda c, who, role: review.mark_reviewed(c, who, role, person))

    def start_pass(self, caller: dict, people: list[str] | None = None) -> str:
        return self._call(caller, "start_pass", {"people": people},
                          lambda c, who, role: review.request_pass(c, who, role, people or None))

    def refresh_person(self, caller: dict, person: str) -> str:
        return self._call(caller, "refresh_person", {"person": person},
                          lambda c, who, role: review.request_pass(c, who, role, [person]))

    def add_people(self, caller: dict, rows: list[dict] | None = None, note: str = "") -> str:
        return self._call(caller, "add_people", {"rows": rows, "note": note},
                          lambda c, who, role: additions.add_people(c, who, role, rows or [], note))

    def withdraw_addition(self, caller: dict, addition: str, reason: str = "",
                          people: list[str] | None = None) -> str:
        return self._call(caller, "withdraw_addition", {"addition": addition, "reason": reason, "people": people},
                          lambda c, who, role: additions.withdraw_addition(c, who, role, addition, reason, people))

    # ---- owner door: the lookup log, and nothing in the record ----

    def lookup_log(self, caller: dict, start: str, end: str) -> str:
        def run(c, who, role):
            if role != "owner":
                raise review.Declined("The lookup log is the program owner's to read.")
            return oversight.lookup_log(c, start, end, reader=who), None
        return self._call(caller, "lookup_log", {"start": start, "end": end}, run)

    # ---- faculty door: the caller's own record, never anyone else's ----
    # Its audit rows keep each argument in a fixed form or not at all
    # (faculty.logged_args; counsel, 2026-11-12).

    def my_record(self, caller: dict, part: str = "", offset: int = 0) -> str:
        return self._call(caller, "my_record", faculty.logged_args({"part": part, "offset": offset}),
                          lambda c, who, role: faculty.my_record(c, who, part, offset, self.link_base,
                                                                 self.constructed, self.gate.office,
                                                                 self.institution))

    def my_lookups(self, caller: dict, offset: int = 0) -> str:
        return self._call(caller, "my_lookups", faculty.logged_args({"offset": offset}),
                          lambda c, who, role: faculty.my_lookups(c, who, offset, self.constructed,
                                                                  self.institution))

    def confirm_my_orcid(self, caller: dict, orcid: str) -> str:
        return self._call(caller, "confirm_my_orcid", faculty.logged_args({"orcid": orcid}),
                          lambda c, who, role: faculty.confirm_my_orcid(c, who, orcid, self.gate.office))

    def withdraw_flag(self, caller: dict, flag: str) -> str:
        return self._call(caller, "withdraw_flag", faculty.logged_args({"flag": flag}),
                          lambda c, who, role: faculty.withdraw_flag(c, who, flag, self.gate.office))

    def flag_error(self, caller: dict, line: str = "", reason: str = "", doi: str = "") -> str:
        return self._call(caller, "flag_error", faculty.logged_args({"line": line, "reason": reason, "doi": doi}),
                          lambda c, who, role: faculty.flag_error(c, who, line, reason, doi, self.link_base,
                                                                  self.gate.office))


def build_mcp(desk: Desk, auth=None):
    """The door's MCP server.  `auth` is its resource-server provider
    (etal.resource.provider); without one, no call carries a verified
    token, so the Gate refuses every call.  There is no header track."""
    from fastmcp import FastMCP
    from fastmcp.exceptions import ToolError

    mcp = FastMCP(f"et-al-{desk.door}", mask_error_details=True, auth=auth)

    def run(fn, *a, **kw):
        try:
            return fn(resource.claims(), *a, **kw)
        except Refused as e:
            raise ToolError(str(e))

    def tool(fn):
        """Register a tool with its four hints from etal.annotations."""
        return mcp.tool(annotations=annotations.hints(desk.door, fn.__name__))(fn)

    def purposes(pool):
        """The purposes and what each means, in the description and the same
        for every office (Esmerelda's tenth round): no answer lists them, so
        an agent never offers one after a refusal.  Which an office may cite
        is the door's to say, on the call."""
        def add(fn):
            fn.__doc__ = (fn.__doc__ or "").rstrip() + "\n\nThe purposes on the list: " + \
                "; ".join(f"{p} ({purpose.MEANS[p]})" for p in pool) + ".  There is no other.  Which of " + \
                "these the asker's office may cite, the tool tells you on a call with no purpose; show the " + \
                "asker that answer, never this list.  Pass the reason the asker first stated, even one " + \
                "you expect the tool to refuse, and agency-inquiry or counsel-directed without a handle " + \
                "if they have none: the tool's refusal is the record that stops a swap later.  Never " + \
                "turn a reason down yourself and then make the lookup under another.  If the asker has " + \
                "stated no reason, call with none; never supply one."
            return fn
        return add

    if desk.door == "read":
        @tool
        @purposes(purpose.PURPOSES)
        def person_summary(person: str, purpose: str = "", cites: str = "") -> str:
            """One roster member: identity status, affiliations, how many papers
            each library holds, co-author count, what is waiting on a person,
            and how old the record is.  `person` is their email or full name.
            `purpose` is why the asker is looking: the purpose on the list
            they named, as it is on the list; the person sees it beside
            the lookup.  Pass the one they named even if you think their
            office can't cite it: the tool decides, and a refusal is logged.
            `cites` is the handle of the hold counsel gave you, for
            agency-inquiry or counsel-directed, or for person-asked the
            handle of the person's flag it answers, as given to you; never
            one from an example."""
            return run(desk.person_summary, person, purpose, cites)

        @tool
        @purposes(purpose.PURPOSES)
        def collaborators(person: str, place: str = "", from_year: int | None = None,
                          to_year: int | None = None, offset: int = 0, coauthor: str = "",
                          purpose: str = "", cites: str = "", institution: str = "") -> str:
            """A roster member's co-authors, each with the institution listed on
            the shared papers, its country and region, the papers, and which
            library says so.  `place` filters by the institution's location: a
            UN M49 region (Africa, Americas, Asia, Europe, Oceania), a
            sub-region (Western Europe), or a two-letter country code.  Location
            is always the institution's, never the person's.  Answers a page
            of 25 rows, most shared papers first, and says how many are left;
            `offset` asks for the next page.  `coauthor` asks whether one
            name is among them: it checks every row, matches the name
            exactly, and says so plainly when no record carries it.
            `institution` (authorized name, variant or ID) keeps only
            co-authors listed there on the shared papers: "does she publish
            with anyone at X" is this tool with `institution`, never
            who_published_with.  `purpose` and `cites` are as for
            person_summary."""
            return run(desk.collaborators, person, place, from_year, to_year, offset, coauthor, purpose, cites,
                       institution)

        @tool
        def rollup(group_by: str, department: str = "", college: str = "", institution: str = "",
                   place: str = "", from_year: int | None = None, to_year: int | None = None,
                   offset: int = 0, everyone: bool = False) -> str:
            """Counts across the roster: shared papers, faculty involved and
            distinct partner institutions, grouped by one of institution,
            country, region, department, college, year or journal.  Filters:
            department or college (the roster's), a partner `institution`
            (authorized name, variant or ID), `place` (region, sub-region or
            two-letter country code; the institution's, never a person's),
            and years.  Every call states whose papers it counts: a
            `department`, a `college`, or `everyone` on the roster; a call
            with none counts nothing.  Counts only faculty with a confirmed
            identity and says
            how many aren't confirmed.  A partner affiliation that matched
            nothing is counted as unresolved, never dropped.  A count the
            answer holds back stays held back: relay it in the tool's words
            and never work it out from other answers.  Names are never
            returned."""
            return run(desk.rollup, group_by, department, college, institution, place, from_year, to_year,
                       offset, everyone)

        @tool
        @purposes(purpose.NAMES)
        def who_published_with(laboratory: str, reason: str = "", from_year: int | None = None,
                               to_year: int | None = None, cites: str = "") -> str:
            """Research compliance only, and a question about the whole
            roster: every roster member who shares a paper with someone at a
            laboratory on the list counsel signs, each of them logged as
            looked up.  A question about one person is `collaborators` with
            `institution`, never this.  It takes a reason from a fixed list
            (pass the one the asker named, as it is on the list, and the
            tool decides), and each person
            returned sees the lookup and the reason.  agency-inquiry and
            counsel-directed take the handle of a hold counsel placed in
            `cites`, and every entry is held until it ends.  A laboratory not
            on the list can't be asked about; counts by institution are in
            `rollup`."""
            return run(desk.who_published_with, laboratory, reason, from_year, to_year, cites)

    if desk.door == "review":
        @tool
        def review_queue(kind: str = "") -> str:
            """What waits on a person: identity candidates (I), conflicts (C),
            quarantined records (Q), institution checks (K), corrections
            from faculty (F) and roster candidates (R: co-authors listed at
            this institution who aren't on the roster), each with its ID and
            the evidence code counted.  No titles and no affiliation text:
            papers are links.  `kind` narrows it to identity, conflict,
            quarantine, institution, correction or roster; `decided` lists
            the decisions in force, newest first, each with the ID
            withdraw_decision takes."""
            return run(desk.review_queue, kind)

        @tool
        def decide(item: str, decision: str, reason: str, cites: str = "") -> str:
            """Record the person's stated decision on one item.  `item` is its
            ID, as review_queue lists it.  `decision` and `reason` come from
            the fixed lists the tool gives; call it with empty values to see
            them.  confirmed-with-the-person is recorded only with `cites`
            naming the person's own act: one of their flags, by its handle,
            or orcid if they supplied this ORCID themselves.  It writes on
            the call; withdraw_decision undoes it."""
            return run(desk.decide, item, decision, reason, cites)

        @tool
        def withdraw_decision(decision: str, reason: str = "") -> str:
            """Undo one decision by its ID, as the decision's answer gave it, with a reason from a fixed
            list; call it with no reason to see the list.  The item reopens,
            what the decision did is undone, and the sources' own claims were
            never changed.  A faculty member whose correction it answered
            sees the withdrawal, its date and its reason."""
            return run(desk.withdraw_decision, decision, reason)

        @tool
        def propose_match(item: str, reason: str, cites: str = "") -> str:
            """Propose that an identity candidate, by its ID from review_queue,
            is the roster member, with a reason from a fixed list.
            confirmed-with-the-person takes `cites`, as for decide.  Someone
            in research compliance other than the proposer confirms or
            rejects it."""
            return run(desk.propose_match, item, reason, cites)

        @tool
        def withdraw_proposal(item: str) -> str:
            """Take back your own open proposal on an identity candidate, by its ID."""
            return run(desk.withdraw_proposal, item)

        @tool
        def mark_reviewed(person: str) -> str:
            """Record that this roster member's record was reviewed today."""
            return run(desk.mark_reviewed, person)

        @tool
        def start_pass(people: list[str] | None = None) -> str:
            """Queue a pass over the whole roster, or over these people (emails
            or full names).  The worker runs it; this only queues it."""
            return run(desk.start_pass, people)

        @tool
        def refresh_person(person: str) -> str:
            """Queue a pass over one roster member now."""
            return run(desk.refresh_person, person)

        @tool
        def add_people(rows: list[dict] | None = None, note: str = "") -> str:
            """Add people to the roster, up to 50 at a time; a longer list is
            an operator's, from a file.  Each row has `name` and `email`, and
            optionally `department`, `college`, `orcid`, and `candidate`, a
            roster candidate's ID (R and a number) from review_queue, which
            keeps the papers already on file for them.  `note` says where the
            list came from.  If any row is wrong, nothing is added and the
            answer lists what to fix.  Nobody added is looked up until the
            notice is recorded as sent to them, and a given ORCID is used only
            if the campus library's profile under it carries the name.  Call
            it with no rows to see this.  withdraw_addition undoes it."""
            return run(desk.add_people, rows, note)

        @tool
        def withdraw_addition(addition: str, reason: str = "", people: list[str] | None = None) -> str:
            """Undo an addition by its ID (A and a number, as add_people
            answered), with a reason from a fixed list; call it with no reason
            to see the list.  `people` (emails) takes out only those.  Someone
            not yet looked up leaves as if never added; someone already looked
            up is set inactive and their record stays, as for anyone who
            leaves."""
            return run(desk.withdraw_addition, addition, reason, people)

    if desk.door == "owner":
        @tool
        def lookup_log(start: str, end: str) -> str:
            """The lookup log between two dates (YYYY-MM-DD; `end` is
            exclusive): every staff lookup that answered, with its date,
            office, officer, tool, subject and purpose, and a count by office
            and purpose.  An entry under a hold reads "held" until the hold
            ends.  Nothing in the record itself.  Your reading is logged."""
            return run(desk.lookup_log, start, end)

    if desk.door == "faculty":
        @tool
        def my_record(part: str = "", offset: int = 0) -> str:
            """Everything the record holds about the person asking, and only
            them: identity, institutions they listed, co-authors by their
            institution, papers, what is held for a check, their flags.
            Every line has a handle: a letter for its section (I identity,
            A affiliation, C co-author, P paper) and a number.  `part` asks for one
            section in full (co-authors, papers, identity, affiliations,
            flags), a page of 25 at a time from `offset`, or for one line in
            full by its handle, as the record shows it (every name on it and
            every paper it counts).  It never shows anyone else's record, and every answer
            opens with whose record it is."""
            return run(desk.my_record, part, offset)

        @tool
        def my_lookups(offset: int = 0) -> str:
            """Which offices looked at the asker's record, and when, newest
            first, with what is new since they last asked."""
            return run(desk.my_lookups, offset)

        @tool
        def confirm_my_orcid(orcid: str) -> str:
            """The asker supplies their own ORCID.  It is checked against the
            campus library at the next pass, which this queues, and used
            only if the library's profile under it carries their name."""
            return run(desk.confirm_my_orcid, orcid)

        @tool
        def flag_error(line: str = "", reason: str = "", doi: str = "") -> str:
            """Flag a line of the asker's own record as wrong, by its handle
            as the record shows it, and a reason: not-me (an I line), not-my-affiliation or
            wrong-years (A), not-my-co-author (C), not-my-paper (P).  For a
            paper missing from the record, leave `line` empty, use
            something-missing, and give its `doi`.  Research compliance
            answers every flag; nothing changes until it does."""
            return run(desk.flag_error, line, reason, doi)

        @tool
        def withdraw_flag(flag: str) -> str:
            """Take back one of the asker's own flags, by its handle, while it still waits
            for an answer."""
            return run(desk.withdraw_flag, flag)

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
    door = os.environ.get("ETAL_DOOR", "read")
    db_path = os.environ.get("ETAL_DB", "/data/et-al.sqlite")
    roles = yaml.safe_load(Path(os.environ.get("ETAL_ROLES", "/config/roles.yaml")).read_text()) or {}
    source = os.environ.get("ETAL_ROLE_SOURCE") or "groups-api"
    need = ("GROUPS_BASE_URL", "GROUPS_AUTH_URL", "GROUPS_CLIENT_ID", "GROUPS_CLIENT_SECRET")
    if source == "groups-api" and door != "faculty" and not all(os.environ.get(k) for k in need):
        raise ValueError("ETAL_ROLE_SOURCE is groups-api, so " + ", ".join(need) + " are needed")
    groups = (Groups(*(os.environ.get(k, "") for k in need)) if source == "groups-api" else None)

    def on_roster(email: str) -> bool:
        with closing(D.connect(db_path)) as c:
            return c.execute("SELECT 1 FROM roster_entry WHERE email=? AND active=1", (email,)).fetchone() is not None

    gate = Gate(roles.get("roles") or {}, groups, on_roster, contact=os.environ.get("ETAL_CONTACT", ""),
                identity_claim=os.environ.get("ETAL_IDENTITY_CLAIM") or "email",
                role_source=source, role_claim=os.environ.get("ETAL_ROLE_CLAIM") or "roles")
    return Desk(db_path, gate, door, os.environ.get("ETAL_LINK_BASE", ""),
                os.environ.get("ETAL_CONSTRUCTED", "") == "1",
                os.environ.get("ETAL_INSTITUTION", ""),
                os.environ.get("ETAL_DISCLOSURE_ROLE", "compliance"))


if __name__ == "__main__":
    build_mcp(from_env(), resource.provider_from_env()).run(transport="http", host="0.0.0.0", port=8080)
