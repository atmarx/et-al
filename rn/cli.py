"""The worker, from the operator's shell.  Nothing here is reachable from a chat.

    python -m rn.cli authority              copy the authority file in from the campus library
    python -m rn.cli roster <roster.yaml>   load the roster (matched by email)
    python -m rn.cli pass [email ...]       start a pass over the roster, or over these people, and run it
    python -m rn.cli resume <pass id>       run a paused pass from where it stopped
    python -m rn.cli status                 the passes, and each one's jobs by status
    python -m rn.cli work                   run passes the review door queued, polling (the service's command)
    python -m rn.cli purge <source> [--yes] remove a source whose terms ended; a dry run unless --yes
    python -m rn.cli withdraw <person id> <request ref>
                                            remove an outside co-author's name and institutions at their request
    python -m rn.cli fill <index.json>      the eval runner's {{Lnn.key}} values, queue items included

Environment: RESEARCHNET_DB, CAMPUS_URL, CONSORTIUM_URL (each source is on
only when its URL is set; the consortium library is the optional,
purgeable one).
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml

from . import db as D
from .passes import Worker, raw_sink
from .purge import purge
from .review import withdraw_person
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
    wk = sub.add_parser("work")
    wk.add_argument("--every", type=float, default=30.0)
    wk.add_argument("--once", action="store_true")
    gp = sub.add_parser("purge")
    gp.add_argument("source")
    gp.add_argument("--yes", action="store_true", help="really remove; without it, a dry run")
    wd = sub.add_parser("withdraw")
    wd.add_argument("person_id", type=int)
    wd.add_argument("request_ref")
    fp = sub.add_parser("fill")
    fp.add_argument("index")
    a = ap.parse_args(argv)
    by = os.environ.get("USER", "operator")
    if a.cmd == "fill":
        from .fill import fill
        conn = D.connect(os.environ.get("RESEARCHNET_DB", "/data/researchnet.sqlite"))
        print(json.dumps(fill(conn, json.loads(Path(a.index).read_text())), indent=1, sort_keys=True))
        return 0
    if a.cmd in ("purge", "withdraw"):
        conn = D.connect(os.environ.get("RESEARCHNET_DB", "/data/researchnet.sqlite"))
        try:
            if a.cmd == "purge":
                print(json.dumps(purge(conn, a.source, by, dry_run=not a.yes), sort_keys=True))
            else:
                print(json.dumps(withdraw_person(conn, a.person_id, by, a.request_ref), sort_keys=True))
        except ValueError as e:
            print(f"{a.cmd}: {e}", file=sys.stderr)
            return 2
        return 0
    w = worker()
    if a.cmd == "authority":
        print(f"{w.load_authority(load_authority(os.environ['CAMPUS_URL']))} institutions")
    elif a.cmd == "roster":
        people = (yaml.safe_load(Path(a.path).read_text()) or {}).get("people") or []
        print(w.load_roster(people, added_by=os.environ.get("USER", "operator")))
    elif a.cmd == "work":
        while True:
            for p in w.run_queued():
                print(f"pass {p['id']}: {p['status']}" + (f" ({p['note']})" if p["note"] else ""), flush=True)
            if a.once:
                return 0
            time.sleep(a.every)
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
