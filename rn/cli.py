"""The worker, from the operator's shell.  Nothing here is reachable from a chat.

    python -m rn.cli authority              copy the authority file in from the campus library
    python -m rn.cli roster <roster.yaml>   load the roster (matched by email)
    python -m rn.cli pass [email ...]       start a pass over the roster, or over these people, and run it
    python -m rn.cli resume <pass id>       run a paused pass from where it stopped
    python -m rn.cli status                 the passes, and each one's jobs by status

Environment: RESEARCHNET_DB, CAMPUS_URL, CONSORTIUM_URL (each source is on
only when its URL is set; the consortium library is the optional,
purgeable one).
"""

import argparse
import os
import sys
from pathlib import Path

import yaml

from . import db as D
from .passes import Worker, raw_sink
from .sources import CampusAdapter, ConsortiumAdapter, load_authority


def worker() -> Worker:
    conn = D.connect(os.environ.get("RESEARCHNET_DB", "/data/researchnet.sqlite"))
    sink = raw_sink(conn)
    campus = CampusAdapter(os.environ["CAMPUS_URL"], sink) if os.environ.get("CAMPUS_URL") else None
    cons = ConsortiumAdapter(os.environ["CONSORTIUM_URL"], sink) if os.environ.get("CONSORTIUM_URL") else None
    return Worker(conn, campus, cons)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rn.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("authority")
    rp = sub.add_parser("roster")
    rp.add_argument("path")
    pp = sub.add_parser("pass")
    pp.add_argument("emails", nargs="*")
    up = sub.add_parser("resume")
    up.add_argument("pass_id", type=int)
    sub.add_parser("status")
    a = ap.parse_args(argv)
    w = worker()
    if a.cmd == "authority":
        print(f"{w.load_authority(load_authority(os.environ['CAMPUS_URL']))} institutions")
    elif a.cmd == "roster":
        people = (yaml.safe_load(Path(a.path).read_text()) or {}).get("people") or []
        print(w.load_roster(people, added_by=os.environ.get("USER", "operator")))
    elif a.cmd in ("pass", "resume"):
        pid = w.start_pass(a.emails or None) if a.cmd == "pass" else a.pass_id
        p = w.run(pid)
        print(f"pass {pid}: {p['status']}" + (f" ({p['note']})" if p["note"] else ""))
        return 0 if p["status"] == "done" else 3
    else:
        for p in w.db.execute("SELECT * FROM pass ORDER BY id"):
            counts = {r["status"]: r["n"] for r in w.db.execute(
                "SELECT status, count(*) n FROM job WHERE pass_id=? GROUP BY status", (p["id"],))}
            print(f"pass {p['id']} {p['status']:<8} started {p['started_at']}  {counts}"
                  + (f"  {p['note']}" if p["note"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
