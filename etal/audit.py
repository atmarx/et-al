"""The audit row: one for every tool call, refusals included, append-only
(the table's triggers refuse an update or a delete).  It keeps who asked,
in what role, through which door, which tool with which arguments, about
whom, and how it ended.  Never a token.

Part of the pattern: it imports nothing from the modules that are Et Al's
own (tests/test_contract.py), only the database it writes to.
"""

import json

from . import db as D


def audit(conn, actor, role, door, tool, args, subject, outcome, purpose=None, cites=None,
          refused_for=None, refused_purpose=None) -> None:
    conn.execute(
        "INSERT INTO audit_log (at, actor, role, door, tool, args, subject_person_id, outcome, purpose, cites, "
        "refused_for, refused_purpose) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (D.now(), actor or "(unknown)", role or "(none)", door, tool,
         json.dumps(args, sort_keys=True, default=str), subject, outcome, purpose, cites, refused_for,
         refused_purpose))
