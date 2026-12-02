# The database

Everything Et Al knows sits in one SQLite file, `/data/et-al.sqlite` inside every Et Al container (`ETAL_DB` in `compose.yml`), opened in WAL mode with foreign keys on.  The schema is `SCHEMA` in [`etal/db.py`](../etal/db.py), and `connect()` creates any table that's missing every time it opens the file, then adds, empty, any column an older file lacks.  There are 33 tables.  This page goes through each one: what a row is, which code writes it, what removes it, and which personal data it holds.

If this page and `etal/db.py` disagree, the code is right and this page changes in the same commit.

## Six rules the shape holds

1. **One claim per source, never merged.**  The four `claim_*` tables keep what each source said as its own row, with the source on it.  Nothing stores a "fact."  The read door computes one when it answers, by grouping the claims that say the same thing, and it writes the sources on every line (`etal/read.py`).  One source corroborates nothing by itself, so a line vouched for by one library says so.
2. **Every claim knows the passes that saw it.**  `first_pass` and `last_pass` on each claim (and on `work_source`) mean "what did pass 7 turn up" and "what did a source stop saying" are queries.  A pass that sees a claim again only moves `last_pass`; it never rewrites the claim (`Worker._claim` in `etal/passes.py`).
3. **A staff decision is one more claim.**  A decision writes rows with source `staff` and a `decision_id`.  It never changes a source's row, and withdrawing the decision deletes what it wrote and reopens the item.  What a faculty member's accepted correction takes out is an `exclusion` row, a staff row beside the claims; the claims stay.
4. **No location on a person.**  `person` and the tables that describe one have no country, nationality, citizenship, birth, origin, location, region or city column.  The only country in the file is `institution.country`.  `tests/test_absence_and_auth.py` fails the build if either stops being true.
5. **The audit log can't be edited.**  Triggers refuse every `UPDATE` and `DELETE` on `audit_log`, and a test holds them.
6. **Nothing joins disclosure data.**  No table holds or reads a grant disclosure or a conflict-of-interest form (README, rule 13).

## Sources, as the `source` column spells them

| Value | What it is | Purgeable |
|---|---|---|
| `campus` | The campus library (an institutional repository) | Yes |
| `consortium` | The consortium library (an aggregator, the licensed one on the portal) | Yes |
| `staff` | A decision on the review door | No |
| `self` | Something the person supplied about themselves (`confirm_my_orcid`) | No |
| `roster` | The institution's roster file | No |

`purge()` refuses the last three by name: a decision, the roster and what a person said about themselves are not a source whose terms can end.

## People

### `person`

One row per human Et Al has a record of: a roster member, or a co-author on one of their papers.  `display_name`, `kind` (`roster` or `coauthor`), `created_pass`, and `withdrawn_at`, set when an outside co-author asks to be removed.

- **Written by** the worker (`etal/passes.py`): a roster load inserts roster members, and filing a paper inserts its co-authors.
- **Written by** `add_people` too, which inserts a roster member, or turns a roster candidate's co-author row into one (`kind` becomes `roster`, and the papers on file stay with it).
- **Removed by** the worker when it folds a co-author with no identifier into another record for the same author position on the same work (`_fold`), by a source purge for a co-author only that source named, and by `withdraw_addition` for someone staff added who has nothing else on file.  A roster member's row is otherwise never deleted.
- **Personal data:** a name.

### `roster_entry`

The roster member's institutional facts, one row per `person` of kind `roster`, keyed by email.  `email` (unique, lowercased), `name`, `department`, `college`, `orcid`, `active`, `added_by` (who added it) and `updated_at`, and:

- `listed_by`: `roster` for the institution's file, `staff` for someone added on the review door or by an operator from a list.
- `addition_id`: the `roster_addition` that added a staff row.  It stays after the file takes the row over, as history.
- `orcid_pending`: an ORCID staff gave with the entry, until the person's first pass checks it.  On a match it moves to `orcid`; otherwise `orcid_note` says why it wasn't used.

- **Written by** `load_roster` (`etal.cli roster <file>`), and by `add_people` or `etal.cli add`.  The file is the whole roster of its own rows: anyone in it is inserted or updated by email, and a `roster` row missing from it is set `active=0`.  A `staff` row is left alone unless the file lists its email, and then the file takes it over (`listed_by` becomes `roster`).
- **Removed by** `withdraw_addition`, for a staff row nothing else is on file for yet, and by nothing else.
- **The separation rule** (ruled by @xram, 12-02): someone who leaves keeps their record.  Leaving means `active=0`: their papers from their time here stay in scope, every staff tool still answers about them, and passes stop.
- **Personal data:** email, name, department, college, ORCID.  Department and college are what rollups group by.
- An ORCID here is the strongest identity Et Al has: the read door calls it "from the roster," and a pass matches on it with no review.  A staff-given ORCID reaches this column only after the campus library's profile under it is found to carry the entry's name.

### `roster_addition`

One staff act of adding people: `at`, `by`, `role`, `via` (`review-door` or `operator`), `note` (where the list came from, as the adder said it), and, once withdrawn, `withdrawn_at`, `withdrawn_by` and `withdrawn_reason` (one of `WITHDRAW_REASONS`).  Its ID is the `A` number `add_people` answers with.

- **Written by** `add_people` (`etal/additions.py`) on the review door, and by `etal.cli add` from a CSV.
- **Removed by** nothing.  A withdrawal is marked on the row.

### `withdrawal`

An outside co-author's removal on request (counsel, 11-11): `person_id`, `at`, `by` and `request_ref`, the office's own reference.  Who asked is not stored here.  Writing one deletes the person's `claim_work_affiliation` and `claim_affiliation_span` rows and the conflicts and institution checks on them, empties `claim_authorship.name_as_printed`, replaces `person.display_name` and sets `withdrawn_at`.  Their name and listed institutions are then scrubbed from stored replies (see `raw_response`).  The papers stay, and so do their identifiers, so a later pass recognizes them and keeps them out.  A later record with only a name can't be recognized, because nothing is joined by name.

- **Written by** `etal.cli withdraw` (`withdraw_person` in `etal/review.py`), an operator command no chat tool reaches.  Only a co-author can be withdrawn this way.

## Places

### `institution`

The authority file, loaded from the campus library's `/authority/institutions`: `id` (permanent, never reused), `name`, `variants` (JSON list), `country`, `type` (an open list), `status` (`active`, `merged`, `closed`), `see` (a merged entry's successor), `parent_id` (who operates a laboratory) and `last_reviewed`.

- **Written by** `etal.cli authority`, as an upsert on `id`.  A closed entry stays, because papers point at it.
- **Removed by** nothing.
- **Personal data:** none.  This is the only table with a country.

### `laboratory`

The laboratories research compliance may ask the name-returning question about (staff-portal departure 8), copied in from the list compliance keeps: `institution_id`, `added`, `added_because`, `counsel` (counsel's role and date for the whole list; while it is empty, the question answers for none), `loaded_at` and `loaded_by`.

- **Written by** `etal.cli laboratories`, which replaces the whole list (`etal/rollup.py`).

## Papers

### `work`

One row per paper: `doi` (unique), `title` (sanitized; empty while the record is quarantined), `had_hidden_text`, `had_markup`, `year`, `type` and `venue`.

- **Written by** the worker.
- **Removed by** a source purge, when the purged source was the only one listing it.

### `work_source`

What each source said about a paper, separately: `source`, `source_record_id`, its `title`, `date` and `year`, and the passes that saw it.  Keyed on `(source, source_record_id)`.  Two sources giving different years is a `work-year` conflict.

- **Written by** the worker.  **Removed by** a source purge, by source.

## Claims

All four carry `source`, `evidence_kind` and `first_pass` / `last_pass`.  `evidence_kind` is one of `on-paper`, `self-reported`, `algorithmic`, `model-judgment`, `staff-decision` or `library-curated` (`EVIDENCE` in `etal/db.py`).  A `library-curated` claim adds `asserted_by` (a role) and `asserted_on`.  It is still one source.

| Table | One row says | Unique on | Extra columns |
|---|---|---|---|
| `claim_identifier` | This person has this identifier (`orcid`, `campus`, `consortium-cluster`) | person, scheme, value, source | `decision_id` on a staff row |
| `claim_authorship` | This person is author number `position` on this work | source, record, position | `name_as_printed`; `via`, the source author ID a roster member's paper was filed under |
| `claim_work_affiliation` | On this work, at this position, the author listed this institution | source, record, position, raw string | `raw_string` (sanitized), `institution_id` the source resolved it to, `accepted` (the resolution checks against the authority file), `decision_id` |
| `claim_affiliation_span` | This person was at this institution from `start_year` to `end_year` | person, institution, start year, source | |

- **Written by** the worker, and by the review door for staff rows (`etal/review.py`).  `claim_authorship.person_id` moves when the worker folds a nameless co-author into the identified one.
- **Removed by** a source purge (by source), by withdrawing the decision that wrote a staff row, and, for a co-author's affiliations, by a withdrawal.
- **Personal data:** identifiers; `name_as_printed`; the affiliation strings authors gave.

`via` is how a library-profile flag takes out exactly the papers that profile brought in, and nothing else.

## Passes

### `pass` and `job`

A pass is one run over the roster or a list of people: `scope` (`roster` or a JSON list of emails), `status` (`queued`, `running`, `paused`, `done`), `requested_by` when the review door asked for it, and `note`.  A job is one person within one pass, unique on `(pass_id, person_id)`, with `status` (`queued`, `done`, `waiting-staff`, `paused`, `skipped`, `failed`), the `reason` it stopped, and `attempts`.  A pass is resumable because each job is.

- **Written by** the worker; queued by the review door (`start_pass`, `refresh_person`) or the faculty door (`confirm_my_orcid`).
- A pass for someone who can't be passed over (inactive, or no notice on record) writes no pass row at all and says why.

### `raw_response`

Each source's reply as received: `source`, `fetched_at`, `url`, HTTP `status` and `body`.  No model and no chat tool reads this table.  It is there so the next pass can diff, and so a claim can be traced to the bytes it came from.

- **Written by** the worker, once per request.
- **Changed by** redaction (`etal/retention.py`): once a co-author is withdrawn, their name and listed institutions are overwritten with `[withdrawn]` in every stored reply, matched by record and position or by their identifiers, never by name alone.  Replies fetched later are redacted when their pass finishes.
- **Removed by** expiry, which keeps the latest two replies per source and URL and deletes the rest, and by a source purge.
- **Personal data:** everything a source said, names included.  This table holds the most personal data in the file, and the expiry is what bounds it.

## The review queue

The review door's work list: `I` (identity candidate), `C` (conflict), `Q` (quarantine) and `K` (institution check), each with a `status` (`open` until decided) and the `opened_pass`.

| Table | An item is | Written by |
|---|---|---|
| `identity_candidate` | For a roster member with no ORCID: a source author who might be them.  `source_author_id`, `name` (sanitized and checked), `orcid` if the source had one, and `evidence`, JSON computed by code (counts and overlaps) | worker |
| `conflict` | Two sources disagree on a work's year (`work-year`) or an author's institution (`work-affiliation`).  `claims` holds the claim IDs side by side; `hint` is computed by code, never by a model | worker |
| `institution_check` | A library's institution resolution that doesn't check out against the authority file.  One per `claim_work_affiliation` row | worker |
| `quarantine` | A source record held back: `hidden-text`, `instruction-like` or `malformed`.  Its title stays empty in `work` until it's released | worker |
| `roster_candidate` | A co-author listed at the home institution (`institution_id`, from `ETAL_HOME_INSTITUTION`) on a roster member's paper, who isn't on the roster.  One row per person, ever, so a decided one is never asked again.  `status` is `open`, `added` (by `add_people`) or `rejected` (by `decide`) | worker (`etal/additions.py`, `discover`) |

What staff do with them:

| Table | A row is |
|---|---|
| `identity_proposal` | A librarian's (or an officer's) proposal that a candidate is the person, with `proposed_by`, `role`, `reason` and `cites`.  `status` is `open`, `confirmed`, `rejected`, `withdrawn` or `superseded`.  The proposer can never confirm their own |
| `decision` | Every staff decision: `item_kind` and `item_id`, `decision` and `reason` from the fixed lists in `DECISIONS`, `decided_by`, `role`, `at`, `cites`, and, once withdrawn, `withdrawn_at`, `withdrawn_by` and `withdrawn_reason` (one of `WITHDRAW_REASONS`).  `note` reads "some evidence since removed" after a purge took evidence it relied on.  A decision is never deleted |
| `review` | A "reviewed" mark on a person: who, in what role, when |

All three are written by the review door (`etal/review.py`).  A purge deletes the candidates, proposals, conflicts, checks and quarantines that came from the purged source, and it notes the decisions that relied on them rather than deleting those.

## The faculty door

| Table | A row is | Written by |
|---|---|---|
| `record_handle` | The line handles (`C3` and the like) from a person's last `my_record` answer, and the rows behind each, so a flag means the line the person saw.  Replaced on every `my_record` | `etal/faculty.py` |
| `correction` | A person's flag on a line of their own record: `handle`, `target_kind` (`identity`, `affiliation`, `coauthor`, `paper`, or empty for "something missing"), `ref`, `reason` from `FLAG_REASONS`, and `status` (`open`, `accepted`, `refused`, `withdrawn`).  It changes nothing until staff answer it, and the answer is a `decision` | `etal/faculty.py` |
| `exclusion` | What an accepted correction takes out of the person's record: a paper, a co-author on some papers, an affiliation span, or an identifier and what it brought in.  Every reader respects it; withdrawing its decision deletes it | `etal/exclusions.py` |
| `orcid_offer` | An ORCID a person gave for themselves.  `status` is `pending` until the next pass checks it against the campus library, then `matched`, `not-matched` or `replaced`, with a `note` saying why | `etal/faculty.py`, checked by the worker |

A matched offer is filed as a `claim_identifier` with source `self` and evidence `self-reported`.

## Notice and holds

| Table | A row is | Written by |
|---|---|---|
| `notice_version` | A version of the faculty notice, `dated` (each covers until the next) with its `url`.  Added in order, never dated before the last | `etal.cli notice add` |
| `notice_sent` | Which version each roster member was sent, and when.  A person with none gets no first pass | `etal.cli notice sent` |
| `lookup_hold` | Counsel's hold on the lookup log: an opaque `handle` (counsel's own file holds the matter), the person, `starts`, `ends` and `lifted_at`.  It delays when a lookup shows on the person's list, never whether it exists | `etal.cli hold` |
| `hold_event` | Each `place`, `renew` or `lift`, with the `counsel` who instructed it and the `executor` who carried it out, never the same person | `etal.cli hold` |

No chat tool writes any of these four.  They're operator commands, run outside the chat.

## Removal

### `purge_event`

What a source purge did, as counts only: `source`, `at`, `by`, `claims_removed`, `works_deleted`, `works_surviving` and `people_deleted`.  A per-fact marker saying "the purged source also said this" would still be information from that source, so there isn't one.  `etal.cli purge <source>` is a dry run that counts and changes nothing until `--yes`.

## The audit log

### `audit_log`

One row per call to any door, refusals included: `at`, `actor` (the caller's email), `role`, `door`, `tool`, `args` (JSON), `subject_person_id`, and `outcome` (`answered`, `refused`, `declined`).  A lookup adds `purpose` (as stated, on a refused row) and `cites` (a hold handle or the person's flag).  A purpose refused on its merits adds `refused_for` (`P<person>` or `L<laboratory>`) and `refused_purpose`, which is what holds the door shut for that asker and subject for twenty-four hours.

- **Written by** `etal/audit.py`, from every door.
- **Removed by** nothing, ever: the triggers refuse it.
- **Personal data:** every staff member's email, every subject, and what they asked for.  The faculty door's `my_lookups` reads it back to the person looked up (subject to holds), and the owner door reports it.

## Where personal data sits

| Data | Tables |
|---|---|
| A roster member's email | `roster_entry`; `job` and `pass.scope` by reference or list |
| A staff member's email | `audit_log.actor`, `decision`, `identity_proposal`, `review`, `roster_addition.by`, `roster_entry.added_by`; an operator's login in those two for a load or a file, and in `withdrawal.by`, `purge_event.by`, `hold_event`, `notice_sent.by` |
| A person's name | `person`, `roster_entry`, `claim_authorship.name_as_printed`, `identity_candidate.name`, `raw_response.body` |
| Identifiers (ORCID, campus, cluster) | `roster_entry.orcid`, `claim_identifier`, `identity_candidate.orcid`, `orcid_offer`, `raw_response.body` |
| Institutions a person listed | `claim_work_affiliation.raw_string`, `claim_affiliation_span`, `raw_response.body` |
| Who looked at whom, and why | `audit_log` |

## What the file can't reach

A purge or a withdrawal changes this file and nothing else.  Chat transcripts, gateway logs, exports and backups each keep their own copies (`docs/researchnet-spec.md`, "Removable").  On the platform's portal, chats expire after 8 hours and are left out of the backup (`docs/staff-portal-counsel.md`, section 5).  This file's own backups need an expiry no longer than the shortest removal deadline that applies.

## Not built yet

These change the schema when they land, and this page changes with them:

- **ORCID as a source.**  A staff-given ORCID is checked against the campus library today.  Checking it, or a name, against ORCID's public records would make `orcid` a new `source` value and a new host on the worker's egress list.
- **The authority file's change log** (README, rule 7).
