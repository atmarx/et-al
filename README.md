# Et Al

*Research is a small world.*

Who a roster of researchers publishes with, and where: a background worker that builds a co-authorship record from bibliographic sources, tools for staff to review it, and a view of their own record for faculty.  It was Researchnet, and it moved out of the aLLManac repository on 2026-11-11 with its history (extracted at almanac `071fb3a`; the almanac side keeps a pointer at `docs/et-al.md`).  It uses that platform's chat but is meant to run behind any chat that speaks MCP.

## A reference for building your own tool server

Et Al will be the reference architecture for anyone who builds their own MCP server to use with the platform's chat (@xram, 2026-11-11): a department or a research group, not only us.  So this README has two readers, and this section says which parts are the pattern to copy and which are this application.

**The pattern.**  Seven runs of the agents against these tools, with and without instructions, arrived at it:

| Rule | Where it is here | State |
|---|---|---|
| The person is a token from the institution's own sign-in, never a header the chat stamps, and the server checks the token's audience and never passes it on | `etal/resource.py` (the 401, the metadata, the verifier), `etal/auth.py` (one claim, then the role) | **Built, against a test issuer** (`tests/test_contract.py`: no token, wrong audience, wrong issuer, expired and a stranger's key each get a 401; a forged email header changes nothing; no token text is logged).  Not yet run against a real one: step 0 of [the contract](docs/remote-mcp-contract.md) |
| Every tool says whether it writes, with all four hints | `etal/annotations.py`, one row per tool, registered by `etal/desk.py` | **Built.**  A test holds the registered tools to the table, so a tool without a row can't ship |
| Authorization, refusals and the fixed lists live in the tool, not in an agent's instructions.  Another host may not take your instructions at all | `etal/purpose.py`, `etal/review.py`, `etal/auth.py` | Built: purposes from a fixed list, a refusal kept for a day, no list offered after a refusal, no example shaped like a real handle, reasons that cite the act they rest on |
| The server writes its own refusals, in sentences a person can read, and the model passes them on | `Refused` and `Declined` | Built |
| Every call leaves an append-only audit row, refusals included, and the owner reads the log on a page with no model in front of it | `etal/desk.py` `audit`, `etal/oversight.py` | Built; the page is not |
| Tests run on constructed data, never a real person | `libraries/`, `tests/` | Built: 171 pass |
| One evaluation run has no instructions at all, to show what the tools hold alone | the evals pages under `docs/` | Done once, by hand (Piper's seventh run) |

**This application** is everything else: co-authorship, identity review, the notice and the hold, the two constructed libraries.  Copy the pattern, not the application.

**Not yet proven:** per-user sign-in from the platform's pinned chat to a tool server.  The chat's documentation describes it, and nobody here has run it.  The server's side is built and tested against a test issuer; until the proof runs, the chat's side is a plan.

## The constructed libraries

The code behind [docs/researchnet-spec.md](docs/researchnet-spec.md), built to the rulings in [docs/staff-portal.md](docs/staff-portal.md), against the two invented sources specified in [docs/constructed-libraries.md](docs/constructed-libraries.md).  Where those pages and this code disagree, the pages are the intent and this README says where the code stands.

**Nothing here runs on the classroom.**  A portal box layers `compose.yml` onto the platform's stack from its own `site/`, with this repository checked out at `et-al/` beside the platform's `compose.yml`, which is where the file's `./et-al` paths point.  How the box does that is the plumbing lane's.

**The names.**  Et Al in prose and on screens (two words, no period); `et-al` for the repository, hosts, paths, compose services and the profile; `ETAL_*` for settings; `etal` for the Python package.  Never `EtAl`.  The docs under `docs/` came across whole and still say Researchnet in places; their owners trim and rename them.

## What is built (2026-11-11, third leg)

| Part | State |
|---|---|
| `libraries/generator.py` | Seed → two libraries, an authority file, a roster and an index of planted cases.  Deterministic: one seeded RNG, sorted keys; the same seed renders byte-identical files (tested) |
| `libraries/service.py` | The two libraries as HTTP services, one image, two wire formats.  Every reply says it is constructed; every HTML page says so at the top |
| `libraries/ops.py` | The operator's levers: the current snapshot, and faults on request (slow, rate-limited, down, malformed).  A file on the libraries' volume; no route writes it |
| `libraries/example-seed.yaml` | The neutral example seed: placeholder people at "Example" institutions in real countries, and every planted case |
| `etal/db.py` | The schema: one claim per source, never merged; `person` has no location column; the audit log refuses UPDATE and DELETE.  Every table, who writes it and what removes it: [docs/database.md](docs/database.md) |
| `etal/chamber.py` | Step 1 of the chamber: the sanitizer (normalize, strip markup, strip invisibles again, cap), the code tripwire on every title and name, the name check, and the institution-string fold (case, punctuation, spacing and composition; never a diacritic) |
| `etal/authority.py` | The authority file as Et Al reads it: a file whose `see` or `parent_id` points nowhere is refused whole, and a queued string that differs from a listed form only by diacritics says so.  The generator holds a seed to the bare-place-name rule with the same check |
| `etal/sources.py` | One adapter per library, each with a base URL.  Every reply is stored as received before anything reads it |
| `etal/passes.py` | Roster load, passes as resumable jobs, filing, conflicts, institution checks, quarantine, identity candidates |
| `etal/read.py`, `etal/desk.py` | The read door: `person_summary` and `collaborators`, with the audit log.  Each takes a `purpose`, and `cites` where the purpose names a hold or a flag (`etal/purpose.py`).  `collaborators` answers 25 rows a page, and `coauthor` asks whether one name is in the whole table, matched exactly by code, never by the model reading a page; an institution given there is named as one.  `institution` keeps the co-authors listed at one authority entry, so a question about one person and one laboratory never needs the question that returns names |
| `etal/rollup.py` | The read door's `rollup`: shared papers, faculty involved and partner institutions, grouped by institution, country, region, department, college, year or journal.  Confirmed identities only, with the unconfirmed named as a number; an unresolved partner affiliation is its own bucket, never dropped; the floor of five with complementary cells, for every role but compliance |
| `etal/purpose.py` | Why a staff member looked: one purpose from `db.PURPOSES` on every lookup of a person, approved by counsel and the owner.  Who may cite which (`disclosure-review` only the role in `ETAL_DISCLOSURE_ROLE`; the library only `correction-or-identity-work` and `person-asked`), `agency-inquiry` and `counsel-directed` only with a hold's handle, and an entry citing a handle held until it ends.  The person sees the purpose in `my_lookups` |
| `etal/rollup.py` `who_published_with` | The question that returns names: research compliance only, a reason from the first four purposes (with a hold's handle for the two legal ones, holding every name returned), a laboratory from the list compliance keeps (`etal.cli laboratories`, `libraries/laboratory-list.example.yaml`), answered for none while that list has no counsel's approval, and one audit row per person returned |
| `etal/review.py` | The review door: `review_queue`, `decide`, `withdraw_decision`, `propose_match`, `withdraw_proposal`, `mark_reviewed`, `start_pass`, `refresh_person`.  Chamber-clean output only (tested against every title and affiliation string the libraries serve) |
| `etal/faculty.py` | The faculty door (My Et Al): `my_record`, `my_lookups`, `confirm_my_orcid`, `flag_error`, `withdraw_flag`.  The caller's own record only; no tool takes a person |
| `etal/notice.py` | The notice record (which version each roster member was sent, and when) and the hold on the lookup log.  Operator commands only |
| `etal/oversight.py` | The lookup log report, which the program owner reads through the owner door (`lookup_log`) and an operator can run (`etal.cli lookups`); the report says which, and every reading is logged.  It counts entries by office and purpose, lists `person-asked` entries that name no flag first, and shows an entry under a hold as "held", its date and office only, counted on a line of its own until the hold ends.  `report` returns the same thing as rows, for the owner's page, so the page and the command carry the same numbers |
| `etal/retention.py` | What removal does to the sources' stored replies, and how long they last |
| `etal/purge.py` | Removing a source whose terms ended, with a dry run and a `purge_event` of counts (L22) |
| `etal/fill.py` | The eval runner's `{{Lnn.key}}` values and the four personas, from the seed's index and the database |
| `etal/auth.py` | The Gate: who is asking from one claim of a verified token (`email` by default), then the role from the Groups API (five-minute cache, refused when it can't be reached cold) or from a claim on the token.  Part of the pattern |
| `etal/resource.py` | The door as an OAuth 2.1 resource server: the 401 and the protected-resource metadata, and the token's signature, issuer, expiry and audience checked by fastmcp's `JWTVerifier` before any tool runs.  No unauthenticated mode.  Part of the pattern |
| `etal/annotations.py`, `etal/audit.py` | Every tool's four hints; the append-only audit row.  Part of the pattern, and neither imports the application (tested) |
| `etal/cli.py` | The worker: `work` (the service, running passes the review door queues), and from the operator's shell `authority`, `roster`, `pass`, `resume`, `status`, `purge`, `withdraw`, `fill`, `notice`, `hold`, `lookups`, `laboratories` |

**Not built yet**, in the spec's build order: the judging model (step 3), `whats_new` and `find_candidates` (4; a pass already gathers candidates for a name-only person, so `refresh_person` covers the second), `source_coverage` (5), `export_my_web` (the last of 6), scheduled passes (8).  The intake room's draft-fields service and the dated-obligations tool come after Et Al.

## Run it

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q                       # 171 pass; L14 skips by name
.venv/bin/python -m libraries.generator libraries/example-seed.yaml render/
LIBRARY=campus RENDER=render STATE=state .venv/bin/uvicorn libraries.service:app --port 8701
LIBRARY=consortium RENDER=render STATE=state .venv/bin/uvicorn libraries.service:app --port 8702
ETAL_DB=etal.sqlite CAMPUS_URL=http://localhost:8701 CONSORTIUM_URL=http://localhost:8702 \
  .venv/bin/python -m etal.cli authority && .venv/bin/python -m etal.cli roster render/roster.yaml \
  && .venv/bin/python -m etal.cli pass
```

`render/`, `state/`, `roster.yaml`, `roles.yaml` and any `.sqlite` here are gitignored.

After a pass, `python -m etal.cli fill render/index.json` prints what the eval cases' `{{Lnn.key}}` placeholders stand for on this seed: `person`, `email`, `department`, `coauthor`, `institution`, `country`, `region`, `lab`, `doi`, `item` (the open queue item the case produced), `near_name` (a co-author further down the table whose name is one word away from one on the first page) `absent_name` (one word away from a first-page co-author, and carried by no record at all) and `absent_doi` (a DOI on the seed's prefix that neither library lists), plus `faculty` (`person`, `email` and `department` of the roster member the faculty persona is), `roster.unlisted_department` (a department no one active on the roster is in), and `personas` (who the runner signs in as for `compliance`, `library`, `faculty` and `member`).  `college` sits beside `department`.  A case planted as several papers (`L21a`, `L21b`) is also filled under its base ID (`L21`) with the values its parts agree on.  A key a case doesn't have is left out, so an unfillable placeholder fails loudly.

## Signing in

Each door is an OAuth 2.1 resource server ([the contract](docs/remote-mcp-contract.md)).  A call with no token gets a 401 pointing at `/.well-known/oauth-protected-resource/mcp`, which names the issuer.  A token is checked for its signature against the issuer's keys, its issuer, its expiry and its audience before any tool runs; then one claim says who is asking and the role source says what they may do.  The token is never passed on and never logged, and a header naming an email is ignored.  There are no shared door tokens and no unauthenticated mode.

| Setting | For | Notes |
|---|---|---|
| `ETAL_ISSUER` | every door | The issuer's URL.  Its keys are found from its metadata, or `ETAL_JWKS_URI` |
| `ETAL_AUDIENCE` | each door | The one audience this door accepts; unset, its own resource URL (`ETAL_PUBLIC_URL` + `/mcp`).  One per door, each its own URL (@geordi, 11-11), from an optional scope per door.  The door looks for its value *in* `aud`: a realm can add others, and `aud[0]` means nothing |
| `ETAL_PUBLIC_URL` | each door | The HTTPS address a client reaches it at |
| `ETAL_IDENTITY_CLAIM` | every door | `email` by default, and then only with `email_verified: true` on the token.  Safe only where a person can't edit it at the issuer |
| `ETAL_ROLE_SOURCE` | staff doors | `groups-api` (the default, with `GROUPS_*`) or `claim`, with `ETAL_ROLE_CLAIM` (`roles` by default) and each role's `claim` value in `roles.yaml` |

In compose, the per-door values are `ETAL_AUDIENCE_<DOOR>` and `ETAL_PUBLIC_URL_<DOOR>`.

## The review door

Compliance works the queue; the library lists identity candidates and proposes matches.  An item is `I` (identity candidate), `C` (conflict), `Q` (quarantined record) or `K` (institution check) with a number.  `decide` takes an item, a decision and a reason, each from a fixed list (`etal/db.py`, `DECISIONS`); a wrong one is answered with the list.  A decision is one more claim with source `staff`, it never changes a source's row, and `withdraw_decision` removes what it added and reopens the item.  There is no confirm step on the server: the call writes, and the undo is the withdrawal.  Whoever proposed a match can't confirm it, and can take it back with `withdraw_proposal`.  `decide` called with no decision and no reason answers the lists, and is logged as answered.  The queue's first line says what the caller can do there, compliance or library.  A pass asked for someone who can't be passed over (left the roster, or no notice) writes no pass row and says why.  A decline (a wrong reason, the proposer confirming) is logged as `declined`, a refusal at the door as `refused`.

The desk holds no source credential, so `start_pass` and `refresh_person` only queue a pass; the worker service (`etal.cli work`) runs it.

## The faculty door

Every active roster member may open it, and it only ever answers about the caller: no tool takes a person, so there is no way to ask about someone else (tested by signature).  A faculty member signed in opens no staff door: the role check, whatever the token's audience.  On a box it is the `et-al-faculty` service in `compose.yml`, with its own audience and address; `ETAL_INSTITUTION` names whose counsel the delay sentence means.

- **`my_record`** is the whole record in the order of the screens page (`docs/staff-portal-screens.md`, section 3): *In short*, who the record thinks you are, institutions you've listed, co-authors by their institution, papers, what is held for a check, your flags, what you can do.  Every line has a handle (`I1`, `A2`, `C3`, `P4`), and sources are words.  A section stops at five lines and says how to ask for the rest; `part` asks for one section, 25 lines at a time, or for one line in full by its handle: `C2` lists every co-author entry on it and every paper it counts.  Every view says when the record was last refreshed, and the flag examples name lines the record has.  The handles of the last answer are kept, so a flag means the line the person saw.  Titles show here, because the record is the person's own; a quarantined paper shows only its link.
- **`my_lookups`** lists the staff lookups of the caller's record, newest first, by office (research compliance, the library) and never by person, with what's new since they last asked.  The delay sentence ends every answer, whether or not a hold has ever existed, and counts count only what the person can see.  A person's own calls aren't lookups.
- **`confirm_my_orcid`** takes the caller's ORCID (check digit verified) and queues a pass over their record.  The worker asks the campus library for the profile under it and uses it only if exactly one profile carries it and that profile's name is the roster's.  On a match it is filed as `self-reported` from source `self`, and the identity candidates waiting on staff for that person close.  On no match the record says why.
- **`flag_error`** takes a handle and a reason from a fixed list (`etal/db.py`, `FLAG_REASONS`), or `something-missing` with a DOI.  The flag goes to compliance's queue as an `F` item, shown by link and never by title, and `decide` answers it: accepted, or refused with one of three reasons.  The answer shows under "Your flags" in plain words, with the office's contact.  `withdraw_flag` takes back the person's own flag while it is still open.  An accepted flag is applied as an exclusion (departure 11).

## The notice and the hold

- `etal.cli notice add <version> <date>` records a notice version, in order and never dated before the last; `etal.cli notice sent <version> [email ...]` records who was sent it (no emails: every active roster member).  **A person with no notice on record gets no first pass**: their job is skipped with that reason.  `my_record` says which version the person was sent and when.
- `etal.cli hold place <email> <start date> --counsel WHO [--days N]` places a hold on a person's lookup log; `renew` and `lift` take its handle.  Whoever runs the command is the executor and can't be the counsel named.  The period is 1 to 90 days, with no open-ended form.  Every place, renewal and lift is a `hold_event` row.  An entry under a hold is written at once and shown to the person when the hold ends, under "New since you last asked", with "shown from <date>, after a delay counsel set" and nothing else about it.  Compliance's `person_summary` shows the count, the handle and the date the person will see it from; the library's shows no hold.  `etal.cli hold count` prints the owner's two numbers: how many holds are active, and how old the oldest is.

## Removal and purges

Both are operator commands, never chat tools.

- `etal.cli withdraw <person id> <request ref>` removes an outside co-author's name and listed institutions at their request.  The paper and its author position stay.  Their identifiers stay too, so a later pass recognizes them and keeps them out.  A later record that carries their name and no identifier is not recognized, because nothing is ever joined by name.  The sources' stored replies are redacted in place for that person: name and listed institutions, on the exact record and position each claim came from, and on any entry carrying one of their identifiers.  A later pass's replies are redacted the same way when it finishes, because the source still sends the name.
- `etal.cli purge consortium` counts what a purge would remove; `--yes` removes it.  Afterwards no row, raw response or identifier of that source's origin remains, a paper another library also holds survives on that library alone, and a decision made on the removed evidence keeps the note "some evidence since removed."  A `purge_event` keeps the date and the counts.

## The two wire formats

The libraries don't share one, on purpose: two adapters that differ are what the adapter seam is for.

- **The campus library** answers like an institutional repository.  `GET /api/v1/people?orcid=|name=` returns curated profiles of home faculty with affiliation spans; `GET /api/v1/people/<campus_id>/deposits?offset=` returns deposits with `contributors[]`, each with `seq`, `name`, a `campus_id` and `orcid` for home authors only, and `affiliations[]` as entered.  It also keeps the authority file at `GET /authority/institutions`.
- **The consortium library** answers like an aggregator.  `GET /v2/search/authors?q=|orcid=` returns author clusters (algorithmic, a `claimed` flag, an ORCID where attached); `GET /v2/clusters/<cluster>/records?offset=` returns records with `creators[]`, each with `rank`, `display`, `cluster`, `orcid` and `inst[]` as harvested.

Both serve `GET /record/<DOI or record id>`, the human page a DOI link opens.  `ETAL_LINK_BASE` points the desk's links there.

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
3. **The institution check is the authority file, not a matcher.**  The spec accepts a model's institution match only when it agrees with ROR's own matcher.  There is no ROR here, so a library's resolution is accepted only when the affiliation string matches that institution's authorized name or a listed variant, with case, punctuation and spacing folded and nothing else.  The same letters composed two ways are one string; a form with its diacritics stripped matches nothing until the library lists it (the library's ruling, L24).  Anything else is queued (L15), and no string is ever resolved by Et Al itself (L16).  A queued string that differs only by diacritics says so, naming the listed form; the printed string itself is source text and isn't quoted.
4. **The instruction tripwire is code, and stays** (settled 11-11).  It runs on every title and every author name, so a paper whose DOI matches nothing and never reaches a judge is still checked, and a name that trips it quarantines the record.  The judging model's flag will be added to it, never put in its place.  A name longer than eight words is withheld too.
5. **Group membership is matched by username.**  The Groups API returns usernames, LibreChat sends an email, and the code compares them folded to lower case.  Where an institution's sign-in username isn't the email, `etal/auth.py` is the line to change.
6. **The notice gate is built**; the notice page itself isn't, and lives with the intake service.  This records versions and sends, and a person with no notice on record gets no first pass.
7. **The authority file has no change log yet.**  It's a table in the seed and a file the campus library serves.  The schema holds what the log will need: `status` (active, merged, closed), `see` on a merged entry, `parent_id` for a laboratory's operator, and `last_reviewed`, and the list of types is open.  The library's conditions (who, when, why; a reviewed country change; IDs never reused) need an editor with a log, which isn't built, so listing a diacritic form as a variant waits on it.
8. **One door per process.**  The portal's one instance holds every door's token, as ruled.  Each desk process still serves one door with its own token, so a door's tools and its token stay paired.  The tests present a valid token in every refusal case, so the group check is what's tested.
9. **Stored replies: removal reaches them, and they expire per request** (counsel, 11-11).  Counsel's "keep the latest and the one before it per source" is read as per request (source and address): two replies for the whole source would leave the next pass nothing to diff.  After every pass, each request keeps its latest two replies.
10. **Names in the review room.**  Person names are the one piece of source text the review door shows.  They pass the character check and the tripwire, and what limits the damage if one gets through anyway is that a decision is an ID and a fixed reason, claims never merge, and a withdrawal restores what was there.
11. **An accepted correction is an exclusion** (`etal/exclusions.py`).  It is a staff row, and the sources' claims are untouched.  Every reader of the person's record respects it, and `withdraw_decision` removes it.  A paper flag takes the paper out.  A co-author flag takes those entries out on those papers, and the papers stay.  An affiliation flag takes the span out.  A library profile or cluster flag takes the identifier and the papers filed under it out, and later passes skip it; each paper the person is on records which identifier brought it in (`claim_authorship.via`).  Two kinds read "accepted, not yet applied" and say why: an ORCID line, because which ORCID is the person's is a roster or staff-decision question, and a missing paper, because only a library can add one.  `decide` says what an acceptance took out, and `person_summary` lists every accepted correction with the decision that withdrawing it undoes, and `review_queue("decided")` lists every decision in force with its ID, so an undo doesn't depend on someone having kept it.  A withdrawal takes a reason from a fixed list (`db.WITHDRAW_REASONS`, counsel's: entered-in-error, new-evidence, person-requested, second-review), and the faculty member's flag keeps its whole history: each answer with its reason, each withdrawal with its date and reason, then where it stands now.
12. **The desk never checks an ORCID itself.**  It reaches no source, so `confirm_my_orcid` queues a pass and the worker asks the campus library.  The answer arrives with the pass, not with the call.
13. **Nothing joins the record to disclosure data.**  Et Al reads the roster, the authority file and the two libraries, and nothing else: no table, adapter or job holds or reads a grant disclosure or a conflict-of-interest form.  Counsel's disclosure sentence waits on this being true, and it is.
14. **Lookups the faculty door counts** are staff calls that answered with the person as their subject, on the read and review doors.  A declined call (a wrong reason, say) showed nothing and isn't counted.  The purpose is asked of a lookup on the read door and of the names question.  A call on the review door is a decision with its own fixed reason, and the owner's report counts it as review work.
15. **The floor of five reaches the library** (counsel and research compliance, 11-11, reversing departure 7's first wording).  Below five the library reads "fewer than 5", with complementary cells held back; compliance keeps exact counts, since for compliance a count is a logged lookup.  When a total is held back, the unresolved line under it is held with it, and reads the same whether anything is unresolved or not.
16. **A refused purpose is logged with the person it named and the purpose as stated**, even one that isn't on the list, and the owner's report lists refused attempts after the entries.  Counsel's no-swap rule is the agent's within one conversation; across conversations, the report is where a refused reason followed by another one shows.  A refused attempt opened nothing, so it isn't among the person's lookups.  An entry from the names question names the laboratory, by its authority ID; the list itself is never shown to faculty.  A refusal of a purpose that is on the list but not this caller's, or not the names question's, ends there and doesn't list the ones that would pass: after a refusal a list reads as an offer, and an agent took it (Piper's sixth run).  A call with no purpose is answered with the asking office's own purposes and what each means, and no others; it is the one place a list is shown, before any refusal (counsel and Esmerelda, after the eighth run), and it is still an attempt in the owner's report.  No refusal lists anything.  The six and what each means are in each lookup tool's description, which says the tool tells an office which it may cite, and no refusal or description carries a handle-shaped example, since one was passed as a real flag.  A `rollup` states whose papers it counts (a department, a college, or `everyone`) and counts nothing without it, since "how many in History" came back as the whole roster's count.  `my_lookups` ends with counsel's sentence on what the list cannot show (737cf0f): it shows what has been released, it can't say whether a lookup is held, and a short list answers nothing.  `confirmed-with-the-person`, on a proposal or a decision, is recorded only with `cites` naming the person's own act (one of their flags, or `orcid` when they supplied this candidate's ORCID themselves), and the decision keeps it.  **The door keeps a refusal for twenty-four hours** (counsel, 737cf0f): once a listed purpose is refused on its merits for a person, or a reason for a laboratory (one this office can't cite, a missing or dead handle, a hold on someone else, a flag that isn't theirs), that asker gets no lookup of them under any other one until a day after the first refusal.  Free text that isn't a purpose is refused without arming it: an honest paraphrase is a purpose not stated.  Free text naming a barred use (hiring, promotion, tenure, pay, salary, merit review, and their plain variants, matched as whole words) arms it for every purpose, and the owner's report lists those attempts first, marked "barred use named" (counsel, after the eighth run).  Later attempts don't restart the clock.  The same purpose is judged again (spelled right, or with its handle), each refusal says until when, and nobody lifts it early.  The log keeps it in `refused_for` and `refused_purpose`; an attempt the block turns away sets neither, so it can't extend one.  A term that isn't on the list gets the same ending, unless it is a misspelling of one, and then the refusal names that one purpose alone (counsel's "a misspelling is not a swap").
17. **A hold's handle covers a lookup of its own person only**, except on the names question.  Counsel places a hold on one person's record.  A lookup of someone else can't cite it, or any handle would hide any lookup.  The names question writes an entry for each person it returns, so a handle cited there holds every one of those entries until it ends.  A hold lifted in the same second as the lookup leaves no "shown later" note on the entry.
18. **The owner's door is a fourth process**, `et-al-owner` in `compose.yml` with its own token, and the `owner` row in `roles.example.yaml`.  It answers `lookup_log` and nothing else.

## Planted cases

Asserted by ID in `tests/test_planted_cases.py` and, for the ones a decision or a purge touches, `tests/test_review.py`.  L01–L13 and L15–L24 pass (L24 as three papers, one per spelling); L04, L05, L08, L12 and L15 are also decided through the review door.  L14 waits on the judging model, a named skip, so the gap shows in every run.
