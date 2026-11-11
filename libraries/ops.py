"""The operator's levers on the constructed libraries.  Run on the box, in
the library container; no route and no tool reaches them.

    python -m libraries.ops status
    python -m libraries.ops snapshot <campus|consortium|both> <n|next>
    python -m libraries.ops fault <campus|consortium> <slow|ratelimit|down|malformed> [--remaining N] [--seconds S]
    python -m libraries.ops fault <campus|consortium> clear

A snapshot is how a library changes its mind between passes (a paper
appears, a record is withdrawn, a paper moves to another author cluster).
A fault is how the worker's metering, resume and bad-record handling get
something to fail against (docs/constructed-libraries.md, "Faults on
request").
"""

import argparse
import json
import os
import sys
from pathlib import Path

LIBS = ("campus", "consortium")
MODES = ("slow", "ratelimit", "down", "malformed")


def _paths(args) -> tuple[Path, Path]:
    return Path(args.render), Path(args.state)


def load(state: Path) -> dict:
    try:
        return json.loads((state / "state.json").read_text())
    except (OSError, ValueError):
        return {"libraries": {n: {"snapshot": 1, "fault": None} for n in LIBS}}


def save(state: Path, s: dict) -> None:
    state.mkdir(parents=True, exist_ok=True)
    tmp = state / "state.tmp"
    tmp.write_text(json.dumps(s, indent=1, sort_keys=True))
    tmp.replace(state / "state.json")


def snapshots(render: Path, lib: str) -> list[int]:
    return sorted(int(p.stem.split("-")[1]) for p in (render / lib).glob("snapshot-*.json"))


def set_snapshot(render: Path, state: Path, lib: str, to: str) -> int:
    s = load(state)
    entry = s.setdefault("libraries", {}).setdefault(lib, {"snapshot": 1, "fault": None})
    have = snapshots(render, lib)
    n = entry.get("snapshot", 1) + 1 if to == "next" else int(to)
    if n not in have:
        raise SystemExit(f"{lib} has snapshots {have}; there is no {n}")
    entry["snapshot"] = n
    save(state, s)
    return n


def set_fault(state: Path, lib: str, mode: str, remaining=None, seconds=None) -> None:
    s = load(state)
    entry = s.setdefault("libraries", {}).setdefault(lib, {"snapshot": 1, "fault": None})
    if mode == "clear":
        entry["fault"] = None
    else:
        f = {"mode": mode}
        if remaining is not None:
            f["remaining"] = int(remaining)
        if seconds is not None:
            f["seconds"] = float(seconds)
        entry["fault"] = f
    save(state, s)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="libraries.ops")
    ap.add_argument("--render", default=os.environ.get("RENDER", "/data/render"))
    ap.add_argument("--state", default=os.environ.get("STATE", "/data/state"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sp = sub.add_parser("snapshot")
    sp.add_argument("lib", choices=LIBS + ("both",))
    sp.add_argument("to")
    fp = sub.add_parser("fault")
    fp.add_argument("lib", choices=LIBS)
    fp.add_argument("mode", choices=MODES + ("clear",))
    fp.add_argument("--remaining", type=int)
    fp.add_argument("--seconds", type=float)
    args = ap.parse_args(argv)
    render, state = _paths(args)
    if args.cmd == "status":
        s = load(state)
        for lib in LIBS:
            e = (s.get("libraries") or {}).get(lib) or {}
            print(f"{lib:<11} snapshot {e.get('snapshot', 1)} of {snapshots(render, lib)}  "
                  f"fault {json.dumps(e.get('fault'))}")
    elif args.cmd == "snapshot":
        for lib in (LIBS if args.lib == "both" else (args.lib,)):
            print(f"{lib}: snapshot {set_snapshot(render, state, lib, args.to)}")
    else:
        set_fault(state, args.lib, args.mode, args.remaining, args.seconds)
        print(f"{args.lib}: fault {args.mode}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
