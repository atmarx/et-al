"""Et Al's one SQLite file.

One claim per source, never merged (researchnet-spec.md, "One assertion per
source").  A fact is computed at read time by grouping claims that say the
same thing; nothing here stores one.  Every claim carries the pass it was
first and last seen in, so "what did pass 7 turn up" and "what did a source
stop saying" are queries, not features.

Two rules the schema itself holds:
  * `person` has no location column of any kind.  The only country in the
    database is on `institution`.  tests/test_absence_and_auth.py fails the build if
    either stops being true.
  * `audit_log` is append-only.  Triggers refuse UPDATE and DELETE.
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

# The spec's five, plus `library-curated` (docs/staff-portal.md, departure
# 11): a librarian asserted this, and the assertion carries who and when.
# It is still one source, so it corroborates nothing by itself.
EVIDENCE = ("on-paper", "self-reported", "algorithmic", "model-judgment", "staff-decision",
            "library-curated")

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

# What `decide` accepts, by kind of queue item: {kind: {decision: (reasons)}}.
# Fixed lists, so a decision is an identifier and a choice, never prose.
DECISIONS = {
    "identity": {
        "confirm": ("matching-identifier", "matching-affiliation-history", "matching-coauthors",
                    "confirmed-with-the-person"),
        "reject": ("different-person", "insufficient-evidence"),
    },
    "conflict": {"resolve": RESOLUTION_REASONS},
    "quarantine": {
        "release": ("read-at-source-no-instructions", "markup-only"),
        "keep": ("instructions-in-text", "hidden-text-confirmed", "malformed-record"),
    },
    "institution": {
        "accept": ("string-names-this-institution",),
        "reject": ("string-names-another-institution", "string-too-vague-to-resolve"),
    },
    # A faculty member's flag on their own record (flag_error).  Every one
    # ends in a logged answer with a reason they can read (departure 9).
    # A co-author who listed the home institution and isn't on the roster.
    # Adding one takes an email, so it goes through add_people with the
    # candidate's ID; decide only turns one away.
    "roster": {
        "reject": ("not-at-the-institution", "already-on-the-roster", "insufficient-evidence"),
    },
    "correction": {
        "accept": ("record-is-wrong",),
        "refuse": ("sources-agree-with-the-record", "not-enough-to-change-it",
                   "outside-what-the-record-holds"),
    },
}
PROPOSAL_REASONS = DECISIONS["identity"]["confirm"]

# Why a decision was withdrawn.  A withdrawal is an answer too, and every
# answer carries a reason (counsel, staff-portal-counsel.md section 5).
WITHDRAW_REASONS = ("entered-in-error", "new-evidence", "person-requested", "second-review")

# Why a staff member looked at a person (etal/purpose.py).  Approved by counsel
# and the program owner on 11-11: no free text, no "other", and nothing for
# hiring, promotion, tenure or pay.  The question that returns names takes
# the first four.
PURPOSES = ("disclosure-review", "agency-inquiry", "award-condition", "counsel-directed",
            "correction-or-identity-work", "person-asked")
NAMES_REASONS = PURPOSES[:4]

# What flag_error takes, by the kind of line it points at.  "Something
# missing" points at no line, and names the paper by its DOI.
FLAG_REASONS = {
    "identity": ("not-me",),
    "affiliation": ("not-my-affiliation", "wrong-years"),
    "coauthor": ("not-my-co-author",),
    "paper": ("not-my-paper",),
    None: ("something-missing",),
}

# A hold's period, in days (counsel, section 2): fixed, renewable by
# counsel up to this much each time, and never "until further notice".
HOLD_DAYS = 90

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS pass (
  id INTEGER PRIMARY KEY,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  scope TEXT NOT NULL,              -- "roster" or a JSON list of emails
  status TEXT NOT NULL,             -- queued | running | paused | done
  requested_by TEXT,                -- set when a pass is asked for from the review door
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
  created_pass INTEGER,
  withdrawn_at TEXT                 -- an outside co-author's name and institutions withdrawn at their request
);

-- Removal on request (counsel, 11-11): the name and listed institutions
-- leave the record, the paper stays.  Who asked is not stored here; the
-- request's reference is the office's own.
CREATE TABLE IF NOT EXISTS withdrawal (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  at TEXT NOT NULL,
  by TEXT NOT NULL,
  request_ref TEXT NOT NULL
);

-- `listed_by` says who vouches for the entry: `roster`, the institution's file,
-- or `staff`, added on the review door or by an operator from a list.  The
-- institution's next load deactivates only its own rows, and takes over a
-- staff row whose email it lists.  Someone who leaves stays, inactive: their
-- papers from their time here stay in scope (ruled by @xram, 12-02).
CREATE TABLE IF NOT EXISTS roster_entry (
  person_id INTEGER PRIMARY KEY REFERENCES person(id),
  email TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  department TEXT,
  college TEXT,
  orcid TEXT,
  active INTEGER NOT NULL DEFAULT 1,
  added_by TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  listed_by TEXT NOT NULL DEFAULT 'roster',   -- roster | staff
  addition_id INTEGER,                     -- staff: the roster_addition that added it; kept after a takeover
  orcid_pending TEXT,                      -- staff: an ORCID given with the entry, until a pass checks it
  orcid_note TEXT                          -- why a given ORCID wasn't used
);

-- One staff act of adding people: on the review door (add_people) or by an
-- operator from a file (etal.cli add).  Withdrawing it undoes what it added.
CREATE TABLE IF NOT EXISTS roster_addition (
  id INTEGER PRIMARY KEY,
  at TEXT NOT NULL,
  by TEXT NOT NULL,
  role TEXT NOT NULL,
  via TEXT NOT NULL,                -- review-door | operator
  note TEXT,                        -- where the list came from, as the adder said it
  withdrawn_at TEXT,
  withdrawn_by TEXT,
  withdrawn_reason TEXT             -- one of WITHDRAW_REASONS
);

-- A co-author who listed the home institution on a paper with a roster
-- member, and isn't on the roster: queued for staff to add or turn away.
-- One row per person, ever; a decided one is never asked again.
CREATE TABLE IF NOT EXISTS roster_candidate (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL UNIQUE REFERENCES person(id),
  institution_id TEXT NOT NULL REFERENCES institution(id),
  status TEXT NOT NULL DEFAULT 'open',   -- open | added | rejected
  opened_pass INTEGER NOT NULL
);

-- The only table with a country.  Loaded from the authority file, which the
-- library keeps (docs/constructed-libraries.md): IDs are permanent, a merged
-- entry points at its successor, a closed one stays because papers point at
-- it, and the list of types is open.
CREATE TABLE IF NOT EXISTS institution (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  variants TEXT NOT NULL DEFAULT '[]',
  country TEXT,
  type TEXT,
  status TEXT NOT NULL DEFAULT 'active',   -- active | merged | closed
  see TEXT,                                -- merged: the successor's ID
  parent_id TEXT,                          -- a laboratory: who operates it
  last_reviewed TEXT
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
  asserted_by TEXT,                 -- library-curated: who asserted it (a role), and when
  asserted_on TEXT,
  decision_id INTEGER,              -- source = staff: the decision that wrote it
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
  via TEXT,                         -- roster member's row: the source author ID it was filed under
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
  decision_id INTEGER,              -- source = staff: the decision that wrote it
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
  asserted_by TEXT,
  asserted_on TEXT,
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
  name TEXT NOT NULL,               -- sanitized, character-checked, tripwire-checked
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

-- A librarian's (or an officer's) proposal that a candidate is the person.
-- The proposer can never be the one who confirms it (departure 6).
CREATE TABLE IF NOT EXISTS identity_proposal (
  id INTEGER PRIMARY KEY,
  candidate_id INTEGER NOT NULL REFERENCES identity_candidate(id),
  proposed_by TEXT NOT NULL,
  role TEXT NOT NULL,
  reason TEXT NOT NULL,
  at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',  -- open | confirmed | rejected | withdrawn | superseded
  cites TEXT                            -- as decision.cites
);

-- Every staff decision.  A decision is one more claim (source = staff); it
-- never overwrites a source row, and withdrawing it restores what was there.
CREATE TABLE IF NOT EXISTS decision (
  id INTEGER PRIMARY KEY,
  item_kind TEXT NOT NULL,          -- identity | conflict | quarantine | institution
  item_id INTEGER NOT NULL,
  decision TEXT NOT NULL,
  reason TEXT NOT NULL,
  decided_by TEXT NOT NULL,
  role TEXT NOT NULL,
  at TEXT NOT NULL,
  note TEXT,                        -- "some evidence since removed" after a purge
  withdrawn_at TEXT,
  withdrawn_by TEXT,
  withdrawn_reason TEXT,            -- one of WITHDRAW_REASONS
  cites TEXT                        -- for confirmed-with-the-person, the person's own act: F<n> or orcid
);

CREATE TABLE IF NOT EXISTS review (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  reviewed_by TEXT NOT NULL,
  role TEXT NOT NULL,
  at TEXT NOT NULL
);

-- A source removed.  Counts only: a per-fact marker saying "the purged
-- source also said this" would still be information from that source.
CREATE TABLE IF NOT EXISTS purge_event (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL,
  at TEXT NOT NULL,
  by TEXT NOT NULL,
  claims_removed INTEGER NOT NULL,
  works_deleted INTEGER NOT NULL,
  works_surviving INTEGER NOT NULL,
  people_deleted INTEGER NOT NULL
);

-- The faculty notice (counsel, section 1; departure 10).  Which version each
-- roster member was sent, and when.  A first pass waits for one.
CREATE TABLE IF NOT EXISTS notice_version (
  version INTEGER PRIMARY KEY,
  dated TEXT NOT NULL,              -- YYYY-MM-DD; covers from here until the next version
  url TEXT,
  added_by TEXT NOT NULL,
  added_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notice_sent (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  version INTEGER NOT NULL REFERENCES notice_version(version),
  sent_at TEXT NOT NULL,
  by TEXT NOT NULL,
  UNIQUE (person_id, version)
);

-- The hold on the lookup log (counsel, section 2).  It delays when an entry
-- is seen, never whether it exists.  Counsel places it; a named
-- administrator carries it out, outside the chat; no tool can do either.
-- The handle is opaque: counsel's own file holds the matter.
CREATE TABLE IF NOT EXISTS lookup_hold (
  id INTEGER PRIMARY KEY,
  handle TEXT NOT NULL UNIQUE,
  person_id INTEGER NOT NULL REFERENCES person(id),
  starts TEXT NOT NULL,             -- entries from here on are held
  ends TEXT NOT NULL,               -- fixed; renewal moves it, by counsel only
  lifted_at TEXT                    -- released early by counsel
);

CREATE TABLE IF NOT EXISTS hold_event (
  id INTEGER PRIMARY KEY,
  hold_id INTEGER NOT NULL REFERENCES lookup_hold(id),
  at TEXT NOT NULL,
  action TEXT NOT NULL,             -- place | renew | lift
  counsel TEXT NOT NULL,            -- who instructed it
  executor TEXT NOT NULL,           -- who carried it out; never the same person
  ends TEXT
);

-- An ORCID a faculty member supplied for themselves (confirm_my_orcid).
-- The desk reaches no source, so the worker checks it against the campus
-- library at the next pass, and uses it only on a match.
CREATE TABLE IF NOT EXISTS orcid_offer (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  orcid TEXT NOT NULL,
  at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',   -- pending | matched | not-matched | replaced
  checked_at TEXT,
  note TEXT
);

-- The line handles of a person's last my_record answer, so flag_error can
-- take "C3" and mean the line the person saw.
CREATE TABLE IF NOT EXISTS record_handle (
  person_id INTEGER NOT NULL REFERENCES person(id),
  handle TEXT NOT NULL,
  kind TEXT NOT NULL,               -- identity | affiliation | coauthor | paper
  ref TEXT NOT NULL,                -- JSON: the rows behind the line
  at TEXT NOT NULL,
  PRIMARY KEY (person_id, handle)
);

-- A faculty member's flag on a line of their own record.  It changes
-- nothing until staff answer it, and the answer is a decision row.
CREATE TABLE IF NOT EXISTS correction (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  handle TEXT,
  target_kind TEXT,                 -- identity | affiliation | coauthor | paper | NULL (something missing)
  ref TEXT NOT NULL,                -- JSON, as record_handle.ref, or {"doi": ...}
  reason TEXT NOT NULL,
  at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open'       -- open | accepted | refused | withdrawn
);

-- What an accepted correction takes out of a person's record (etal/exclusions.py).
-- A staff row; the sources' claims are untouched, and withdrawing the
-- decision removes it.
CREATE TABLE IF NOT EXISTS exclusion (
  id INTEGER PRIMARY KEY,
  person_id INTEGER NOT NULL REFERENCES person(id),
  kind TEXT NOT NULL,               -- paper | coauthor | affiliation | identity
  ref TEXT NOT NULL,                -- JSON, as the correction's
  decision_id INTEGER NOT NULL,
  at TEXT NOT NULL
);

-- The laboratories research compliance may ask a name-returning question
-- about (departure 8).  Copied in from the list compliance keeps; the
-- question is answered for none while `counsel` is empty.
CREATE TABLE IF NOT EXISTS laboratory (
  institution_id TEXT PRIMARY KEY REFERENCES institution(id),
  added TEXT,
  added_because TEXT,
  counsel TEXT,                     -- counsel's role and date, for the whole list; NULL: not in force
  loaded_at TEXT NOT NULL,
  loaded_by TEXT NOT NULL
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
  outcome TEXT NOT NULL,            -- answered | refused | declined
  purpose TEXT,                     -- one of PURPOSES; on a declined row, as stated
  cites TEXT,                       -- the hold handle or the person's flag it names
  refused_for TEXT,                 -- on a refusal of a stated purpose: P<person id> or L<laboratory>
  refused_purpose TEXT              -- that purpose, spelled right (etal.purpose: the door keeps a refusal)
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
    # A file made before a column existed gains it, empty.
    for table, cols in (("audit_log", ("purpose", "cites", "refused_for", "refused_purpose")), ("decision", ("cites",)),
                        ("identity_proposal", ("cites",)),
                        ("roster_entry", ("listed_by TEXT NOT NULL DEFAULT 'roster'", "addition_id INTEGER",
                                          "orcid_pending", "orcid_note"))):
        have = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        for col in cols:
            if col.split()[0] not in have:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {col if ' ' in col else col + ' TEXT'}")
    return db
