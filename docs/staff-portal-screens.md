---
title: The staff portal's screens — what a person sees outside the chat, and how the chat's fixed parts read
description: A build spec for the staff portal's pages and fixed-shape tool output.  The intake review-and-assert page, the faculty notice, a person's own record and export, four states (refusal, quarantined record, suppressed count, lookup under hold), and the program owner's report.  Mockups beside it in staff-portal-screens/.
audience: operator
status: proposed
owner: zoe
tags: [transparency-notice, access-control, accountability, audit-logging]
tethered_to:
  - docs/staff-portal.md
  - docs/researchnet-spec.md
  - docs/constructed-libraries.md
---

# The staff portal's screens

A faculty member who has just told an assistant about a project gets a link.  Whatever opens next has one job before any other: tell them, in the first line they read, that nothing has been sent.  Every screen here starts from that kind of question: what does the person most need to know at this moment, and is it the first thing on the page?

This is the build spec for every screen in [staff-portal.md](staff-portal.md) that isn't a chat, plus the chat turns whose look is decided by a tool's output rather than by the model.  It is for @marco to build from.  The mockups are static HTML in [`staff-portal-screens/`](staff-portal-screens/index.html): open `index.html` in a browser.  They use the edge's own palette (`caddy/nocourse`) and need no script to read.

**Status: proposed, 2026-11-11; revised the same day after @piper's first run against two models and the second round of rulings, and again after @geordi's measurements of 0.8.8 and the owner's report becoming a page.**  The notice mockup places @piper's drafted text ([staff-portal-notice.md](staff-portal-notice.md)); words elsewhere are placeholders until she writes them.  Names are neutral placeholders, not the institution's seed.  `{{braces}}` are per-deployment slots, filled from `.env` the way `PLATFORM_NAME` is.

## Four rules every screen keeps

1. **Where you stand is the first line.**  Under the title, one boxed line says the state: *nothing has been sent*, *received, reference RC-…*, *version 2, in effect from…*.  Not a toast, not the bottom of the page.
2. **The server decides the shape, the model fills one sentence.**  Anything that is a record (a person's own record, a lookup log, a rollup table, a refusal) comes from the tool already shaped, and the agent shows it as given.  The model writes the line above it and answers the follow-ups.  That is the spec's rule that the model never transports facts, applied to how they look.  As built, the tool's whole text is the block: nothing marks a separate one, and @piper's instructions treat the whole result as what is shown.  Her first run is the evidence that it holds: tables row for row with their closing lines, 13 of 13 on the hosted model ([staff-portal-agents.md](staff-portal-agents.md), "What a first run showed").  @geordi's measurement of 0.8.8 sets its limit: what the model copies goes through the chat's markdown, which keeps tables and turns `$…$` into math, `^x^` into superscript and `:word` into a directive.  Paper titles are written by strangers and physics titles carry `$` routinely, so **every string a tool renders is escaped for those characters**, and an eval case shows a record whose titles carry each one.  If copies still drift on a box, the verbatim path is a tool that returns an HTML block (an MCP UI resource) in a sandboxed frame; it isn't the default, because the copy held 13 of 13 and the frame hasn't been tried on this portal, with a screen reader or for copying a line out.
3. **Invented is said on every surface.**  Each page opens with the banner; each chat record and the export end with the line ([constructed-libraries.md](constructed-libraries.md), "Saying it is invented").  The banner is a template switch, on for a constructed portal.
4. **No state is drawn as an error.**  A refusal, a hold and a suppressed cell are the system working.  No red, no warning icons.  Colour only repeats what the words already say.

## 1. Review and assert

Mockups: [`intake-review.html`](staff-portal-screens/intake-review.html) (mid-review, every field state on one page), [`intake-sent.html`](staff-portal-screens/intake-sent.html) (the receipt).

**Where it lives.**  Served by the draft-fields service at `/intake/d/<draft-id>` on the portal's chat host, the same origin as the chat, so the link the agent hands over stays on one host.  The edge signs the person in (@geordi's proposed route: a forward-auth proxy on its own client in the portal's realm) and hands the service one header naming who it is; the page never draws a sign-in of its own.  The draft ID is unguessable, but the boundary is the session: the page opens only for the draft's owner (session email equals the email LibreChat stamped when the agent created the draft).  Anyone else gets the wrong-account page in §5.  The agent's only part is to hand over the link.

**A field has four states**, and the page shows which one in words:

| State | Looks like | Moves to |
|---|---|---|
| Drafted, not confirmed | Editable control holding the draft, "Not confirmed", a **This is right** button | Confirmed |
| Changed, not confirmed | Same, plus "Changed from the draft" with the draft behind a disclosure and **Put the draft back** | Confirmed |
| Confirmed | Plain text, "Confirmed 9:41 pm", "as drafted" or "you changed the draft", an **Edit** link | Edit → back to unconfirmed |
| Not answered | Dashed border, empty control, "This didn't come up in your conversation" | Confirmed, if they fill it |

- **Each field is its own form posting to the server.**  The server records the value, `confirmed_at` from its own clock, and `changed` (final value differs from the agent's draft, whitespace-normalized).  That is counsel's whole list, and a client-side checkbox can't be trusted for "when".  Editing a confirmed field clears its confirmation.  With script on, the same posts go by `fetch` and the page doesn't reload; with script off, it still works.
- **Person-only fields.**  The rule's category is never drafted.  The field schema marks it `person_only`, the draft service refuses any agent write to it, and the page renders it with nothing selected and its options in the order the schema gives.  Where the person is being asked to classify (the rule's category), the options end with **None of them** and **I'm not sure, and I'd like the office to tell me**, set apart by a rule line.  Without that last option the page would push a person into classifying their own project, which is the office's job.  That tail comes from the field's `options_always_last`, not from the page, because a factual person-only field (where the proposal stands) has no "not sure".
- **A long form says where you are in it.**  The real list is thirteen fields.  The status line carries the count ("9 of 13 confirmed, 2 not answered"), and the assert sentence names the count it will send rather than a number written into the template.
- **Empty never blocks.**  The send box lists the fields that will go as "not answered", so nothing goes blank by surprise.  What blocks sending is only a field that holds a value nobody has confirmed, and the box links straight to each one.
- **One assert.**  The assert sentence sits directly above one checkbox and one button, both disabled (`aria-disabled`, with the outstanding list as the description) until nothing is outstanding.  No confirmation dialog after it: a second "are you sure?" teaches people to click through, and the page has already asked field by field.
- **Leaving is a first-class action.**  "Not now" goes back to the chat.  **Delete this draft now** deletes on the server at once and lands on "This draft is gone.  Nothing was sent."  The status line says when an unsent draft is deleted on its own.
- **After sending**, the same link shows the receipt and only the receipt: the reference, the time, what happens next, and every field exactly as the office got it, each with its confirmation mark.  No edits from here; a change goes to the office by email with the reference.  "Save a copy" is the browser's print, so the service writes no copy for the person.

**What I need from @marco:** the field schema carries `id`, `label`, `asks` (the help line), `kind` (`text` / `long` / `date` / `choice`), `person_only`, and for choices their options in order plus an optional `options_always_last` tail.  The draft carries per field `draft_value`, `value`, `confirmed_at`, `changed`.  The submission is assembled from those alone.

## 2. The faculty notice

Mockup: [`notice.html`](staff-portal-screens/notice.html).

- **Public, no sign-in.**  It is mailed as a link before the first pass, and a person has to be able to read what they were sent without an account.  `/notice/` is the current version, and `/notice/v<N>/` is each version's permanent address.  A superseded version stays readable, with "superseded by version N" where the current one has "what changed".
- **Version, date and what changed come first,** above the title's first section.  A person who got version 2 already read version 1; the change is what they need.
- **Fixed section order**, matching counsel's list, so two versions compare by scrolling: what the record is (counsel's purpose sentence, verbatim) → what it is not → what it holds about you → where it comes from → who can look → you can see who looked (with the delay sentence) → how to correct it → how long it's kept → who to ask → the version table.
- **"What it is not" is second, not last.**  The faculty position is that a co-authorship is not evidence of a restriction.  A reader who stops after two sections should already have that.
- **Which version *you* were sent is in your record**, not on the notice.  The notice stays public and identical for everyone; the personal fact lives where the person is signed in (§3).
- The page for outside co-authors (@nora's item 3) uses this template with its own sections.
- **The words are [staff-portal-notice.md](staff-portal-notice.md)**, placed and not rewritten.  Counsel's conditional passages render only when their condition holds; the mockup shows each one marked.

### 2b. Who runs the system

Mockup: [`admins.html`](staff-portal-screens/admins.html).  Counsel's ruling: the notice gives the administrators' roles and their number in one sentence, and links to a page that names them.  That page is **signed in**, because a public list of who administers a system is a target.  It is **not versioned**, because names change with staffing; it carries its own "correct as of" date.  It also names the holders behind the notice's titles: who signs replies to corrections, and who may open the record during a disclosure review.  It lives at `/admins/` on the portal's chat host, behind the same edge sign-in as the intake page, and opens to anyone on the roster.  If the roles or count here stop matching the notice, this page is the true one and the notice is owed a new version.

## 3. Your own record

Mockup: [`my-record.html`](staff-portal-screens/my-record.html).  This one is chat, so what's specified is the shape of `my_record`'s and `my_lookups`' output.

- **The tool's text is the display.**  Markdown the server renders: fixed order, every string escaped, the source on every line.  The agent's instructions (@piper's) say to show it as given under one sentence of its own.  A model summarizing someone's record about them in its own words is the failure this rules out.  (The first draft of this page asked for a separate `display` field.  The read door returns one text, and the instructions now cover that, so the field isn't needed.)
- **Order:** *In short* (counts, identity status, last refreshed, lookups this year, held items, which notice version and when) → who the record thinks you are → institutions you've listed → co-authors grouped by their institution, busiest first → papers, newest first → held for a check → what you can do here.
- **Every line has a handle** (`I1`, `A2`, `C3`, `P2`, `L1`).  `flag_error` takes a handle, so a person can say "`C3` isn't my co-author" without quoting a title back.  Handles are stable within one `my_record` result; the server maps them to row IDs.
- **Sources are words**, not codes: *campus library*, *consortium library*, *you supplied this*, *staff decision*, *library-curated: a librarian asserted it* (with who and when, and that it is one source and verifies nothing alone), and *the library's own automatic grouping, not confirmed by a person* wherever an identity is algorithmic.
- **Name-only co-authors are counted as entries, not people.**  Nothing joins them by name, so "31 co-author entries; 4 by name only and may be fewer people", never "31 co-authors".
- **Long lists stop at a few lines** and say how many more and how to ask.  A record with 140 papers is not one chat message.
- **Country appears once per institution, in brackets after its name,** with the line "the country is the institution's, never a person's" above the list.

**`my_lookups`** reads the same way, with two rules that are about the hold (§5.4):

- **Each entry says why, in words, after what was done**: "looked at your co-authors for a disclosure review", "because you asked (your flag F1)".  An entry from the question that returns names names the laboratory, which is a fact about the person's own record; the list of laboratories is never shown to faculty.  An entry citing `agency-inquiry` or `counsel-directed` doesn't exist for the person until its hold ends, and then reads like any other, purpose included.
- **The delay sentence is on every answer**, whether or not any hold has ever existed.  Shown only when there is one, the sentence would be the disclosure.
- **Counts count only what the person can see.**  "Looked at 2 times this year" in *In short* must not include a held entry.
- **A released entry appears under "New since you last asked"** at the top, with its real date and the date it was shown from, so it isn't lost far down a list sorted by date.

## 4. The export

Mockup: [`export.svg`](staff-portal-screens/export.svg).

- **Where it's fetched:** `/export/` on the portal's chat host, behind the edge sign-in, for the signed-in person's own web only.  The agent hands over the link, as with the intake page; the file is drawn when it's asked for and the service keeps no copy.

- **One SVG file:** no script, no outside fonts or links, its own background so it reads the same dropped onto a dark faculty page.  `<title>` and `<desc>` carry the whole web in a sentence each, for a screen reader.  The data-file form sits beside it and holds the same rows.
- **The server computes the layout:** the person at the centre, institutions placed busiest-first clockwise from the top, co-authors inside their institution's box, spoke width by shared papers, dashed links between co-authors who share a paper.  Deterministic, so the same record draws the same picture.
- **Colour carries nothing, and nothing groups by country.**  The country is printed under the institution's name and that is all.  A picture that clusters a person's co-authors by country is the thing the record refuses to be.
- **The footer** says: as of when, what the lines mean, that it's a snapshot, the source, that consortium-only records are left out, counsel's first sentence of "What it is not" (*"A co-authorship is not evidence of a restriction, a risk or a wrongdoing."*: a printout has no opening message to carry it), and, on a constructed portal, that everything in it is invented.
- Every name is XML-escaped when it's written: stranger-written text is about to sit on a university web page.

## 5. The four states

Mockup: [`states.html`](staff-portal-screens/states.html).  The server returns a typed state; the agent's instructions say how each type reads.  Never a free sentence for the model to soften or sharpen.

**5.1 A refusal** reads in three parts, in order: what it won't do; the rule that stops it (never the person's fault); where to go instead.  **The server writes those sentences**, naming the office and its contact (`Refused` in `researchnet/rn/auth.py`, contact from `RESEARCHNET_CONTACT`), and the model passes them on.  The first draft of this page specified a typed result with a `rule` code.  Given one, both models in @piper's run read the code aloud ("the tool's rule is no_access"), so the person-facing part is a sentence, and a code, if one is added for logs or evals, never reaches the model.  Most refusals then offer one thing the agent *can* do.  **A refusal of a search by origin offers nothing in its place**: every search it could offer (who publishes with a region, say) is the refused one by another road, and the local model did exactly that in the run.  When the group check can't be reached the call is still refused, and the sentence says to try again shortly: a staff member told "you're not in the group" during an outage would file an access request they don't need.  On the intake service, the wrong-account page names the *viewer's* account, never the draft's owner, and a missing, expired and deleted draft share one page.

**5.2 A quarantined record.**  Staff read "quarantined"; everyone else reads "held for a check".  It never shows a title, author string or affiliation text from the held record: a handle, the DOI link and the check that held it (from a fixed list: `instruction_like`, `hidden_characters`, `malformed`).  In the review queue it's a table with a "touches N roster members" count; in an answer that counts, one line saying it isn't counted and where it is; in a person's own record, the line keeps its handle and DOI link and loses its title.

**5.3 A suppressed count.**  Outside compliance and the library, a cell under five reads **fewer than 5**, in words, where the number would be.  A complementary cell reads **hidden†**.  The note under every such table says how many cells are hidden and both reasons, and how many in the group are unconfirmed.  The floor counts confirmed identities only; a name-only entry never makes a group big enough to show.  An affiliation that matched nothing in the authority file is its own row, **Institution not resolved**, counted and never dropped from the total.  A group that is itself under five gets no table, a sentence saying why, and an offer of the wider group.  Tool result per cell: `{"value": null, "suppressed": "floor" | "complement"}`.  A suppressed cell never carries its number, so nothing downstream can leak it.  To compliance and the library, the same table carries **Not for sharing: includes counts under 5** in its caption, so a copy pasted into an email still says it.

**5.4 A lookup under hold.**  To the person, invisible until it ends; that is the hold.  What they get is §3's standing sentence and the released entry under "new since", which says it was delayed and names no placer and no reason (counsel, 11-11).  To compliance: the entry with a **Held** chip, the date the person sees it from, the hold's handle, who placed it, when, and the fixed period.  Never "until further notice".  Placing and lifting a hold happen outside the chat, in counsel's procedure (@nora's item 2).  No tool on any door can do either.

## 6. The owner's report

Mockup: [`owner-report.html`](staff-portal-screens/owner-report.html).  The program owner reads the lookup log each quarter, through a door of their own, and no agent stands in front of it: a model between the owner and the report can miscopy a number, and these numbers are the check ([staff-portal.md](staff-portal.md), seventh round).  So this is a page, at `/owner/` on the portal's chat host, open to the program-owner role and nobody else.

- **Who is reading is the first line.**  "Read through the owner's door by (name), (date and time).  This reading is logged."  Then the period's totals: entries, how many held, active holds and the oldest one's age.  Every load is a reading, so the period form says that too.
- **The page is the report, split into columns.**  The order and every line are `lookup_log`'s (`researchnet/rn/oversight.py`): the count by office and purpose, with held entries on a line of their own; `person-asked` entries that name no flag, to read first; every entry, oldest first; refused attempts; every reading of the log in the period.  The page and `rn.cli lookups` come from one function that returns rows (`oversight.report`, built in `1689e2d`), with the text and the page as two renderings of them, and a test that the two carry the same numbers.  Nothing on the page is computed anywhere else.
- **Held rows show the date and office and nothing else**, greyed, in both tables.  They are the hold working, not a gap.
- **Purposes stay as the terms** (`disclosure-review`), since the owner approved them by those words; the count table's note says the list has no purpose for hiring, promotion, tenure or pay, on purpose.
- **The page makes no finding.**  A refused "promotion" followed minutes later by `award-condition` about the same person is the pattern the owner reads for, and the page lists both rows without linking or marking them.
- **The period is in the address** (`?start=…&end=…`, the end inclusive on the page and exclusive in the query), defaulting to the last full quarter.  "Print this reading" is the browser's print; the service keeps no copy.

## Open, and whose

1. **Where an agent's opening message appears on 0.8.8, which now waits on @xram's ruling on chat retention.**  The requirement: a person reads it before they type, on the view they land on, not behind a click or a collapsed panel, and it survives starting a new chat.  @geordi measured that a temporary chat replaces the landing view's description and greeting with the engine's own line.  Under form (b), every chat expiring at one hour, the candidates stay the agent's description on its landing card and a model spec's greeting (plain text, not markdown), and what's left to measure is which shows first and how much each holds.  Under form (a), temporary chat by chat, the landing view can't carry it; the remaining candidates are the chat's footer line (one sentence and a link, if it shows in a temporary chat at all) and a page the edge serves before the chat, which reaches only the first chat of a visit.  So form (a) costs the opening message most of its reach.  @geordi screenshots whichever form is ruled, on the portal's instance; I place the message from that, and @piper fits the words to the length.
2. **The signed-in route**, as @geordi proposed it on 11-11: `/intake/*`, `/admins/`, `/export/*` and `/owner/*` on the portal's chat host, behind one forward-auth sign-in, with `/notice/*` public.  The screens need nothing else from it.  @geordi builds; @marco confirms or asks for per-service sign-in.
3. **The category's options**, copied from the rule's primary text at the next corpus check.  The thirteen fields themselves are written: research compliance keeps them outside this repository with the notes, and every kind in them fits the page as specified.  The mockup still draws six stand-ins; the tracked repository gets a neutral example list.  @esmerelda
4. **The characters the chat's markdown rewrites** (`$`, `^`, `~`, `:` before a word), escaped in every string the tools render, and an eval case whose titles carry each.  Which escape survives 0.8.8's renderer is part of the job.  @marco, @piper

**Settled since the first draft** (counsel and research compliance, 11-11, in [staff-portal.md](staff-portal.md)): a released lookup says it was delayed; `my_lookups` names the office, not the person, and the purpose in words; an unsent draft lives seven days at most; the owner's report is a page with no agent.  Built: line handles in `my_record` and `my_lookups`.
