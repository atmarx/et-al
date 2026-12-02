"""The worker, from the operator's shell.  Nothing here is reachable from a chat.

    python -m etal.cli authority              copy the authority file in from the campus library
    python -m etal.cli roster <roster.yaml>   load the roster (matched by email)
    python -m etal.cli pass [email ...]       start a pass over the roster, or over these people, and run it
    python -m etal.cli resume <pass id>       run a paused pass from where it stopped
    python -m etal.cli status                 the passes, and each one's jobs by status
    python -m etal.cli work                   run passes the review door queued, polling (the service's command)
    python -m etal.cli purge <source> [--yes] remove a source whose terms ended; a dry run unless --yes
    python -m etal.cli withdraw <person id> <request ref>
                                            remove an outside co-author's name and institutions at their request
    python -m etal.cli fill <index.json>      the eval runner's {{Lnn.key}} values, queue items included
    python -m etal.cli notice add <version> <YYYY-MM-DD> [--url U]
                                            record a notice version (the page itself lives elsewhere)
    python -m etal.cli notice sent <version> [email ...]
                                            record who was sent it; no emails means every active roster member
    python -m etal.cli hold place <email> <YYYY-MM-DD> --counsel WHO [--days N]
    python -m etal.cli hold renew|lift <handle> --counsel WHO [--days N]
    python -m etal.cli hold count             the owner's two numbers: active holds, oldest in days
    python -m etal.cli laboratories <list.yaml>
                                            load the laboratory list compliance keeps (replaces it)
    python -m etal.cli lookups <from> <to>    the lookup log report, as an operator runs it (YYYY-MM-DD,
                                            to is exclusive); the owner reads it through the owner
                                            door, and the report says which; each run is logged

    python -m etal.cli add <list.csv> [--note "where it came from"]
                                            add people to the roster from a CSV with a header row
                                            (name, email; optionally department, college, orcid,
                                            candidate); the review door's add_people, without its
                                            50-row cap; all or nothing; it prints the addition's ID

Environment: ETAL_DB, CAMPUS_URL, CONSORTIUM_URL (each source is on
only when its URL is set; the consortium library is the optional,
purgeable one), ETAL_HOME_INSTITUTION (the home institution's authority
ID; with it, a pass queues co-authors listed there who aren't on the
roster).
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml

from . import db as D
from . import notice
from .passes import Worker, raw_sink
from .purge import purge
from .additions import add_people, read_csv
from .review import withdraw_person
from .sources import CampusAdapter, ConsortiumAdapter, load_authority


def worker() -> Worker:
    conn = D.connect(os.environ.get("ETAL_DB", "/data/et-al.sqlite"))
    sink = raw_sink(conn)
    campus = CampusAdapter(os.environ["CAMPUS_URL"], sink) if os.environ.get("CAMPUS_URL") else None
    cons = ConsortiumAdapter(os.environ["CONSORTIUM_URL"], sink) if os.environ.get("CONSORTIUM_URL") else None
    return Worker(conn, campus, cons, home=os.environ.get("ETAL_HOME_INSTITUTION"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="etal.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("authority")
    rp = sub.add_parser("roster")
    rp.add_argument("path")
    ap_ = sub.add_parser("add")
    ap_.add_argument("csv")
    ap_.add_argument("--note", default="")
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
    np_ = sub.add_parser("notice")
    np_.add_argument("action", choices=("add", "sent"))
    np_.add_argument("version", type=int)
    np_.add_argument("rest", nargs="*")
    np_.add_argument("--url", default="")
    lb = sub.add_parser("laboratories")
    lb.add_argument("path")
    lp = sub.add_parser("lookups")
    lp.add_argument("start")
    lp.add_argument("end")
    hp = sub.add_parser("hold")
    hp.add_argument("action", choices=("place", "renew", "lift", "count"))
    hp.add_argument("rest", nargs="*")
    hp.add_argument("--counsel", default="")
    hp.add_argument("--days", type=int, default=D.HOLD_DAYS)
    a = ap.parse_args(argv)
    by = os.environ.get("USER", "operator")
    if a.cmd == "add":
        from .review import Declined
        conn = D.connect(os.environ.get("ETAL_DB", "/data/et-al.sqlite"))
        try:
            text, _ = add_people(conn, by, "compliance", read_csv(a.csv), a.note, via="operator", cap=None)
        except (ValueError, Declined) as e:
            print(f"add: {e}", file=sys.stderr)
            return 2
        print(text)
        return 0
    if a.cmd == "fill":
        from .fill import fill
        conn = D.connect(os.environ.get("ETAL_DB", "/data/et-al.sqlite"))
        print(json.dumps(fill(conn, json.loads(Path(a.index).read_text())), indent=1, sort_keys=True))
        return 0
    if a.cmd == "laboratories":
        from .rollup import load_laboratories
        conn = D.connect(os.environ.get("ETAL_DB", "/data/et-al.sqlite"))
        try:
            print(json.dumps(load_laboratories(conn, yaml.safe_load(Path(a.path).read_text()) or {}, by)))
        except ValueError as e:
            print(f"laboratories: {e}", file=sys.stderr)
            return 2
        return 0
    if a.cmd == "lookups":
        from .oversight import lookup_log
        conn = D.connect(os.environ.get("ETAL_DB", "/data/et-al.sqlite"))
        from .audit import audit
        print(lookup_log(conn, a.start, a.end))
        audit(conn, by, "operator", "cli", "lookups", {"start": a.start, "end": a.end}, None, "answered")
        return 0
    if a.cmd in ("purge", "withdraw", "notice", "hold"):
        conn = D.connect(os.environ.get("ETAL_DB", "/data/et-al.sqlite"))
        try:
            if a.cmd == "purge":
                print(json.dumps(purge(conn, a.source, by, dry_run=not a.yes), sort_keys=True))
            elif a.cmd == "withdraw":
                print(json.dumps(withdraw_person(conn, a.person_id, by, a.request_ref), sort_keys=True))
            elif a.cmd == "notice":
                if a.action == "add":
                    if len(a.rest) != 1:
                        raise ValueError("notice add takes a version and a date")
                    out = notice.add_version(conn, a.version, a.rest[0], by, a.url)
                else:
                    out = notice.record_sent(conn, a.version, a.rest or None, by)
                print(json.dumps(out, sort_keys=True))
            else:
                if a.action == "count":
                    out = notice.oversight(conn)
                elif len(a.rest) != (2 if a.action == "place" else 1):
                    raise ValueError("hold place takes an email and a start date; renew and lift take a handle")
                elif a.action == "place":
                    out = notice.place(conn, a.rest[0], a.counsel, by, a.rest[1], a.days)
                elif a.action == "renew":
                    out = notice.renew(conn, a.rest[0], a.counsel, by, a.days)
                else:
                    out = notice.lift(conn, a.rest[0], a.counsel, by)
                print(json.dumps(out, sort_keys=True))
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
