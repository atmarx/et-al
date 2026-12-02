"""Every tool says whether it writes (docs/remote-mcp-contract.md, "Every
tool says whether it writes").  All four hints are set on every tool,
because the protocol's defaults assume the worst: a destructive write that
reaches outside.  A host that confirms writes asks the person before a tool
whose readOnlyHint is false.  An annotation is a hint to the host and stands
in for no check: authorization is the server's, on every call.

idempotentHint: calling it twice leaves the same state as calling it once
(a second decision on a settled item is refused, so the state is the same;
a second flag is a second flag).

tests/test_contract.py holds the registered tools to this table, so a new
tool can't ship without a row.  Part of the pattern: it imports nothing
from the application.
"""

READ = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


def _write(idempotent: bool, open_world: bool = False) -> dict:
    return {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": idempotent,
            "openWorldHint": open_world}


# door -> tool -> hints.  Three judgments, each open to correction:
#  * a lookup is read-only although it writes an audit row: the row is the
#    server's record of the call, not a change the caller asked for;
#  * my_lookups is read-only although it remembers what the person has seen;
#  * nothing is destructive: a decision can be withdrawn, and the audit log
#    can't be changed.
TOOLS = {
    "read": {"person_summary": READ, "collaborators": READ, "rollup": READ, "who_published_with": READ},
    "review": {"review_queue": READ,
               "decide": _write(True), "withdraw_decision": _write(True), "propose_match": _write(True),
               "withdraw_proposal": _write(True), "mark_reviewed": _write(True),
               "start_pass": _write(False, open_world=True), "refresh_person": _write(False, open_world=True),
               "add_people": _write(False), "withdraw_addition": _write(True)},
    "owner": {"lookup_log": READ},
    "faculty": {"my_record": READ, "my_lookups": READ,
                "confirm_my_orcid": _write(True), "flag_error": _write(False), "withdraw_flag": _write(True)},
}


def hints(door: str, tool: str) -> dict:
    try:
        return dict(TOOLS[door][tool])
    except KeyError:
        raise KeyError(f"{tool} on the {door} door has no row in etal/annotations.py; add one") from None
