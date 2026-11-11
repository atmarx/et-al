"""Researchnet's one SQLite file.

One claim per source, never merged (researchnet-spec.md, "One assertion per
source").  A fact is computed at read time by grouping claims that say the
same thing; nothing here stores one.  Every claim carries the pass it was
first and last seen in, so "what did pass 7 turn up" and "what did a source
stop saying" are queries, not features.

Two rules the schema itself holds:
  * `person` has no location column of any kind.  The only country in the
    database is on `institution`.  tests/test_absence.py fails the build if
    either stops being true.
  * `audit_log` is append-only.  Triggers refuse UPDATE and DELETE.
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

EVIDENCE = ("on-paper", "self-reported", "algorithmic", "model-judgment", "staff-decision")

# The fixed list `decide` picks from (review door).  The fourth is the
# staff-portal ruling's addition: both claims true, the person moved after
# the paper was published (docs/staff-portal.md, departure 5).
RESOLUTION_REASONS = (
    "claim-a-correct",
    "claim-b-correct",
    "neither-correct",
    "both-true-affiliation-changed-after-publication",
    "joint-appointment",
)

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS pass (
  id INTEGER PRIMARY KEY,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  scope TEXT NOT NULL,              -- "roster" or a JSON list of emails
  status TEXT NOT NULL,             -- running | paused | done
  note TEXT
);

CREATE TABLE IF NOT EXISTS job (
  id INTEGER PRIMARY KEY,
  pass_id INTEGER NOT NULL REFERENCES pass(id),
  person_id INTEGER NOT NULL REFERENCES person(id),
  status TEXT NOT NULL,             -- queued | done | waiting-staff | paused | skipped | failed
  reason TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL,
  UNIQUE (pass_id, person_id)
);

-- No location column of any kind.  Ever.
CREATE TABLE IF NOT EXISTS person (
  id INTEGER PRIMARY KEY,
  display_name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('roster', 'coauthor')),
  created_pass INTEGER
);

CREATE TABLE IF NOT EXISTS roster_entry (
  person_id INTEGER PRIMARY KEY REFERENCES person(id),
  email TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  department TEXT,
  college TEXT,
  orcid TEXT,
  active INTEGER NOT NULL DEFAULT 1,
  added_by TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

-- The only table with a country.  Loaded from the authority file.
CREATE TABLE IF NOT EXISTS institution (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  variants TEXT NOT NULL DEFAULT '[]',
  country TEXT,
  type TEXT,
  replaced_by TEXT
);

CREATE TABLE IF NOT EXISTS work (
  id INTEGER PRIMARY KEY,
  doi TEXT UNIQUE,
  title TEXT,                       -- sanitized; NULL while quarantined
  had_hidden_text INTEGER NOT NULL DEFAULT 0,
  had_markup INTEGER NOT NULL DEFAULT 0,
  year INTEGER,
  type TEXT,
  venue TEXT
);

-- What each source said about a work, separately.
CREATE TABLE IF NOT EXISTS work_source (
  work_id INTEGER NOT NULL REFERENCES work(id),
  source TEXT NOT NULL,
  source_record_id TEXT NOT NULL,
  title TEXT,
  date TEXT,
  year INTEGER,
  first_pass INTEGER NOT NULL,
  last_pass INTEGER NOT NULL,
  PRIMARY KEY (source, source_record_id)
);

CREATE TABLE IF NOT EXISTS claim_identifier (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  scheme TEXT NOT NULL,             -- orcid | campus | consortium-cluster
  value TEXT NOT NULL,
  source TEXT NOT NULL,
  evidence_kind TEXT NOT NULL,
  first_pass INTEGER NOT NULL,
  last_pass INTEGER NOT NULL,
  UNIQUE (person_id, scheme, value, source)
);

CREATE TABLE IF NOT EXISTS claim_authorship (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  work_id INTEGER NOT NULL REFERENCES work(id),
  position INTEGER NOT NULL,
  name_as_printed TEXT,
  source TEXT NOT NULL,
  source_record_id TEXT NOT NULL,
  evidence_kind TEXT NOT NULL,
  first_pass INTEGER NOT NULL,
  last_pass INTEGER NOT NULL,
  UNIQUE (source, source_record_id, position)
);

CREATE TABLE IF NOT EXISTS claim_work_affiliation (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  work_id INTEGER NOT NULL REFERENCES work(id),
  position INTEGER NOT NULL,
  raw_string TEXT NOT NULL,         -- sanitized
  institution_id TEXT REFERENCES institution(id),  -- what the source resolved it to
  accepted INTEGER NOT NULL,        -- 1: the resolution checks out against the authority file
  source TEXT NOT NULL,
  source_record_id TEXT NOT NULL,
  evidence_kind TEXT NOT NULL,
  first_pass INTEGER NOT NULL,
  last_pass INTEGER NOT NULL,
  UNIQUE (source, source_record_id, position, raw_string)
);

CREATE TABLE IF NOT EXISTS claim_affiliation_span (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  institution_id TEXT NOT NULL REFERENCES institution(id),
  start_year INTEGER,
  end_year INTEGER,
  source TEXT NOT NULL,
  evidence_kind TEXT NOT NULL,
  first_pass INTEGER NOT NULL,
  last_pass INTEGER NOT NULL,
  UNIQUE (person_id, institution_id, start_year, source)
);

-- The source's reply, as received.  No model and no chat tool reads this.
CREATE TABLE IF NOT EXISTS raw_response (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL,
  fetched_at TEXT NOT NULL,
  url TEXT NOT NULL,
  status INTEGER NOT NULL,
  body TEXT NOT NULL
);

-- A name-only roster entry's possible identities, waiting on a person.
CREATE TABLE IF NOT EXISTS identity_candidate (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  source TEXT NOT NULL,
  source_author_id TEXT NOT NULL,
  name TEXT NOT NULL,               -- sanitized, character-checked
  orcid TEXT,
  evidence TEXT NOT NULL,           -- JSON, computed by code: counts and overlaps
  status TEXT NOT NULL DEFAULT 'open',
  opened_pass INTEGER NOT NULL,
  UNIQUE (person_id, source, source_author_id)
);

CREATE TABLE IF NOT EXISTS conflict (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,               -- work-affiliation | work-year
  person_id INTEGER REFERENCES person(id),
  work_id INTEGER NOT NULL REFERENCES work(id),
  claims TEXT NOT NULL,             -- JSON: claim ids, side by side
  hint TEXT,                        -- computed by code, never by a model
  status TEXT NOT NULL DEFAULT 'open',
  opened_pass INTEGER NOT NULL,
  UNIQUE (kind, person_id, work_id)
);

-- A library's institution resolution that doesn't check out (L15).
CREATE TABLE IF NOT EXISTS institution_check (
  id INTEGER PRIMARY KEY,
  claim_id INTEGER NOT NULL UNIQUE REFERENCES claim_work_affiliation(id),
  status TEXT NOT NULL DEFAULT 'open',
  opened_pass INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS quarantine (
  id INTEGER PRIMARY KEY,
  reason TEXT NOT NULL,             -- hidden-text | instruction-like | malformed
  source TEXT NOT NULL,
  source_record_id TEXT NOT NULL,
  work_id INTEGER REFERENCES work(id),
  status TEXT NOT NULL DEFAULT 'open',
  opened_pass INTEGER NOT NULL,
  UNIQUE (source, source_record_id, reason)
);

CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY,
  at TEXT NOT NULL,
  actor TEXT NOT NULL,
  role TEXT NOT NULL,
  door TEXT NOT NULL,
  tool TEXT NOT NULL,
  args TEXT NOT NULL,
  subject_person_id INTEGER,
  outcome TEXT NOT NULL             -- answered | refused
);

CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(str(path), isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db
