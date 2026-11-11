"""Fixtures: the example seed rendered once, both libraries served in-process,
and a fresh Et Al database with one pass already run."""

import json
import sys
import warnings
from pathlib import Path

import pytest
import yaml

warnings.filterwarnings("ignore", category=DeprecationWarning)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from starlette.testclient import TestClient  # noqa: E402

from libraries.generator import render  # noqa: E402
from libraries.service import make_app  # noqa: E402
from etal import db as D  # noqa: E402
from etal import notice  # noqa: E402
from etal.passes import Worker, raw_sink  # noqa: E402
from etal.sources import CampusAdapter, ConsortiumAdapter  # noqa: E402

SEED = ROOT / "libraries" / "example-seed.yaml"


@pytest.fixture(scope="session")
def rendered(tmp_path_factory) -> Path:
    return render(SEED, tmp_path_factory.mktemp("render"))


@pytest.fixture(scope="session")
def index(rendered) -> dict:
    return json.loads((rendered / "index.json").read_text())


class Rig:
    def __init__(self, rendered: Path, tmp: Path):
        self.render, self.state = rendered, tmp / "state"
        self.campus_app = TestClient(make_app("campus", rendered, self.state), base_url="http://campus")
        self.consortium_app = TestClient(make_app("consortium", rendered, self.state),
                                         base_url="http://consortium")
        self.db_path = tmp / "etal.sqlite"
        self.conn = D.connect(self.db_path)
        sink = raw_sink(self.conn)
        self.worker = Worker(self.conn, CampusAdapter("http://campus", sink, self.campus_app),
                             ConsortiumAdapter("http://consortium", sink, self.consortium_app))
        self.worker.load_authority(json.loads((rendered / "authority.json").read_text())["institutions"])
        self.worker.load_roster(yaml.safe_load((rendered / "roster.yaml").read_text())["people"], "test")
        # Departure 10: no first pass without a notice on record.
        notice.add_version(self.conn, 1, "2026-11-01", "test")
        notice.record_sent(self.conn, 1, None, "test")

    def run_pass(self, emails=None) -> dict:
        return self.worker.run(self.worker.start_pass(emails))

    def person(self, email: str) -> int:
        return self.conn.execute("SELECT person_id FROM roster_entry WHERE email=?", (email,)).fetchone()[0]

    def work(self, doi: str):
        return self.conn.execute("SELECT * FROM work WHERE doi=?", (doi,)).fetchone()


@pytest.fixture
def rig(rendered, tmp_path) -> Rig:
    return Rig(rendered, tmp_path)


@pytest.fixture(scope="module")
def passed(rendered, tmp_path_factory) -> Rig:
    """One full pass over the example roster, shared by a module's tests."""
    r = Rig(rendered, tmp_path_factory.mktemp("passed"))
    p = r.run_pass()
    assert p["status"] == "done", p
    return r


class Clock:
    """Moves the door's clock, so a test can step past a kept refusal
    (etal.purpose.BLOCK) instead of waiting a day."""

    def __init__(self, monkeypatch):
        import datetime as dt
        self.dt, self.t = dt, dt.datetime.now(dt.timezone.utc)
        monkeypatch.setattr(D, "now", lambda: self.t.strftime("%Y-%m-%dT%H:%M:%SZ"))

    def skip(self, hours: float = 25) -> None:
        self.t += self.dt.timedelta(hours=hours)


@pytest.fixture
def clock(monkeypatch) -> Clock:
    return Clock(monkeypatch)
