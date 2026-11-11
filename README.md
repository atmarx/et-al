# Researchnet and the constructed libraries

The code behind [docs/researchnet-spec.md](../docs/researchnet-spec.md), built to the rulings in [docs/staff-portal.md](../docs/staff-portal.md), against the two invented sources specified in [docs/constructed-libraries.md](../docs/constructed-libraries.md).  Where those pages and this code disagree, the pages are the intent and this README says where the code stands.

**Nothing here runs on the classroom.**  No recipe in the justfile loads `compose.yml` in this directory, and the core `compose.yml` doesn't mention it.  A portal box layers it from its own `site/`.

## What is built (2026-11-11, second leg)

| Part | State |
|---|---|
| `libraries/generator.py` | Seed → two libraries, an authority file, a roster and an index of planted cases.  Deterministic: one seeded RNG, sorted keys; the same seed renders byte-identical files (tested) |
| `libraries/service.py` | The two libraries as HTTP services, one image, two wire formats.  Every reply says it is constructed; every HTML page says so at the top |
| `libraries/ops.py` | The operator's levers: the current snapshot, and faults on request (slow, rate-limited, down, malformed).  A file on the libraries' volume; no route writes it |
| `libraries/example-seed.yaml` | The neutral example seed: placeholder people at "Example" institutions in real countries, and every planted case |
| `rn/db.py` | The schema: one claim per source, never merged; `person` has no location column; the audit log refuses UPDATE and DELETE |
| `rn/chamber.py` | Step 1 of the chamber: the sanitizer (normalize, strip markup, strip invisibles again, cap), the code tripwire on every title and name, the name check |
| `rn/sources.py` | One adapter per library, each with a base URL.  Every reply is stored as received before anything reads it |
| `rn/passes.py` | Roster load, passes as resumable jobs, filing, conflicts, institution checks, quarantine, identity candidates |
| `rn/read.py`, `rn/desk.py` | The read door: `person_summary` and `collaborators`, with the audit log |
| `rn/review.py` | The review door: `review_queue`, `decide`, `withdraw_decision`, `propose_match`, `mark_reviewed`, `start_pass`, `refresh_person`.  Chamber-clean output only (tested against every title and affiliation string the libraries serve) |
| `rn/purge.py` | Removing a source whose terms ended, with a dry run and a `purge_event` of counts (L22) |
| `rn/fill.py` | The eval runner's `{{Lnn.key}}` values and the four personas, from the seed's index and the database |
| `rn/auth.py` | Per-door tokens, the Groups API check with a five-minute cache, refusal when it can't be reached cold |
| `rn/cli.py` | The worker: `work` (the service, running passes the review door queues), and from the operator's shell `authority`, `roster`, `pass`, `resume`, `status`, `purge`, `withdraw`, `fill` |

**Not built yet**, in the spec's build order: the judging model (step 3), `whats_new` and `find_candidates` (4; a pass already gathers candidates for a name-only person, so `refresh_person` covers the second), `source_coverage` (5), the faculty door and the notice record (6), rollups and the floor of five (7), scheduled passes (8).  The intake room's draft-fields service and the dated-obligations tool come after Researchnet.

## Run it

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q                       # 66 pass; L14 and L21 skip by name
.venv/bin/python -m libraries.generator libraries/example-seed.yaml render/
LIBRARY=campus RENDER=render STATE=state .venv/bin/uvicorn libraries.service:app --port 8701
LIBRARY=consortium RENDER=render STATE=state .venv/bin/uvicorn libraries.service:app --port 8702
RESEARCHNET_DB=rn.sqlite CAMPUS_URL=http://localhost:8701 CONSORTIUM_URL=http://localhost:8702 \
  .venv/bin/python -m rn.cli authority && .venv/bin/python -m rn.cli roster render/roster.yaml \
  && .venv/bin/python -m rn.cli pass
```

`render/`, `state/`, `roster.yaml`, `roles.yaml` and any `.sqlite` here are gitignored.

After a pass, `python -m rn.cli fill render/index.json` prints what the eval cases' `{{Lnn.key}}` placeholders stand for on this seed: `person`, `email`, `department`, `coauthor`, `institution`, `country`, `region`, `lab`, `doi`, and `item` (the open queue item the case produced), plus `personas` (who the runner signs in as for `compliance`, `library`, `faculty` and `member`).  A key a case doesn't have is left out, so an unfillable placeholder fails loudly.

## The review door

Compliance works the queue; the library lists identity candidates and proposes matches.  An item is `I` (identity candidate), `C` (conflict), `Q` (quarantined record) or `K` (institution check) with a number.  `decide` takes an item, a decision and a reason, each from a fixed list (`rn/db.py`, `DECISIONS`); a wrong one is answered with the list.  A decision is one more claim with source `staff`, it never changes a source's row, and `withdraw_decision` removes what it added and reopens the item.  There is no confirm step on the server: the call writes, and the undo is the withdrawal.  Whoever proposed a match can't confirm it.  A decline (a wrong reason, the proposer confirming) is logged as `declined`, a refusal at the door as `refused`.

The desk holds no source credential, so `start_pass` and `refresh_person` only queue a pass; the worker service (`rn.cli work`) runs it.

## Removal and purges

Both are operator commands, never chat tools.

- `rn.cli withdraw <person id> <request ref>` removes an outside co-author's name and listed institutions at their request.  The paper and its author position stay.  Their identifiers stay too, so a later pass recognizes them and keeps them out.  A later record that carries their name and no identifier is not recognized, because nothing is ever joined by name.
- `rn.cli purge consortium` counts what a purge would remove; `--yes` removes it.  Afterwards no row, raw response or identifier of that source's origin remains, a paper another library also holds survives on that library alone, and a decision made on the removed evidence keeps the note "some evidence since removed."  A `purge_event` keeps the date and the counts.

## The two wire formats

The libraries don't share one, on purpose: two adapters that differ are what the adapter seam is for.

- **The campus library** answers like an institutional repository.  `GET /api/v1/people?orcid=|name=` returns curated profiles of home faculty with affiliation spans; `GET /api/v1/people/<campus_id>/deposits?offset=` returns deposits with `contributors[]`, each with `seq`, `name`, a `campus_id` and `orcid` for home authors only, and `affiliations[]` as entered.  It also keeps the authority file at `GET /authority/institutions`.
- **The consortium library** answers like an aggregator.  `GET /v2/search/authors?q=|orcid=` returns author clusters (algorithmic, a `claimed` flag, an ORCID where attached); `GET /v2/clusters/<cluster>/records?offset=` returns records with `creators[]`, each with `rank`, `display`, `cluster`, `orcid` and `inst[]` as harvested.

Both serve `GET /record/<DOI or record id>`, the human page a DOI link opens.  `RESEARCHNET_LINK_BASE` points the desk's links there.

## Identifiers that can't land on anything real

- **DOIs** are `10.5555/constructed.NNNNNN`.  10.5555 is Crossref's test prefix; Crossref staff say DOIs under it aren't valid publications, but stray real-looking deposits exist under it too, so every constructed DOI carries the `constructed.` stem.  Checked 2026-11-11 against Crossref's community forum and blog.
- **ORCIDs** start `0009-99`, with valid ISO 7064 check digits so validation code is exercised.  ORCID documents its blocks as 0000-0001-5000-0007 to 0000-0003-5000-0001 and 0009-0000-0000-0000 to 0009-0010-0000-0000, and ISNI's own identifiers sit in the low 0000 range, so 0009-99 is outside every documented block.  **It is unassigned, not reserved**: nobody has promised it stays empty.  `meta.orcid_block` in the seed changes it.
- **Names** in the example seed are plainly placeholders.  A deployment's own seed has to be searched for collisions with working scientists before it is used; that check is not code.

## How the pass decides who is who

Never by name.  For each author on a work, in order: an ORCID (the roster's, or one already on file); else the source's own author ID (a consortium cluster, labeled algorithmic); else another source's author at the same position on the same work; else a new person.  When the same-position join meets a record that has no identifier of its own (a co-author as deposited, nothing more), that record is folded into the identified one.  Two records that both carry identifiers are never folded.

## Where the code departs from, or reads into, the pages

For @esmerelda to settle or take to @xram, and for @retina as the spec's author.

1. **Campus-only co-authors repeat.**  The campus library records outside co-authors as names with no identity.  On a paper only the campus library holds, there is nothing to join on, so the same co-author on five such papers is five records, each labeled "name only, as deposited; not linked to any other record."  That follows the never-by-name rule.  A reader will see repeats.
2. **A sixth evidence kind, `library-curated`** (settled 11-11).  Campus profiles, their identifiers and spans carry it, with who asserted it (a role, never a person's name) and when, and the read door says "one source, not a verification" beside it.  Deposit affiliations stay `self-reported`.  The read door counts name-only co-author lines as entries, "which may be fewer than N people", as the library asked.
3. **The institution check is the authority file, not a matcher.**  The spec accepts a model's institution match only when it agrees with ROR's own matcher.  There is no ROR here, so a library's resolution is accepted only when the affiliation string matches that institution's authorized name or a listed variant, case and punctuation folded.  Anything else is queued (L15), and no string is ever resolved by Researchnet itself (L16).
4. **The instruction tripwire is code, and stays** (settled 11-11).  It runs on every title and every author name, so a paper whose DOI matches nothing and never reaches a judge is still checked, and a name that trips it quarantines the record.  The judging model's flag will be added to it, never put in its place.  A name longer than eight words is withheld too.
5. **Group membership is matched by username.**  The Groups API returns usernames, LibreChat sends an email, and the code compares them folded to lower case.  Where an institution's sign-in username isn't the email, `rn/auth.py` is the line to change.
6. **The notice gate isn't built.**  Departure 10 says the first pass doesn't start for a person with no notice on record.  Nothing here records notices yet, so this must not run on real people until it does.  On the constructed seed it doesn't matter.
7. **The authority file has no change log yet.**  It's a table in the seed and a file the campus library serves.  The library's conditions (who, when, why; a reviewed country change; IDs never reused) need an editor with a log, which isn't built.
8. **One door per process.**  The portal's one instance holds every door's token, as ruled.  Each desk process still serves one door with its own token, so a door's tools and its token stay paired.  The tests present a valid token in every refusal case, so the group check is what's tested.

9. **Raw responses keep a withdrawn name.**  A withdrawal removes the name and institutions from every claim, but the source's reply as received stays in `raw_response`, which no model and no tool reads.  Whether removal on request reaches it, and when raw replies expire at all, is counsel's to say.
10. **Names in the review room.**  Person names are the one piece of source text the review door shows.  They pass the character check and the tripwire, and what limits the damage if one gets through anyway is that a decision is an ID and a fixed reason, claims never merge, and a withdrawal restores what was there.

## Planted cases

Asserted by ID in `tests/test_planted_cases.py` and, for the ones a decision or a purge touches, `tests/test_review.py`.  L01–L13, L15–L20, L22 and L23 pass; L04, L05, L08, L12 and L15 are also decided through the review door.  L14 waits on the judging model and L21 on rollups; each is a named skip, so the gap shows in every run.
