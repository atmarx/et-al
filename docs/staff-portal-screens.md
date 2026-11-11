---
title: The staff portal's screens — what a person sees outside the chat, and how the chat's fixed parts read
description: A build spec for the staff portal's pages and fixed-shape tool output.  The intake review-and-assert page, the faculty notice, a person's own record and export, and four states (refusal, quarantined record, suppressed count, lookup under hold).  Mockups beside it in staff-portal-screens/.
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

**Status: proposed, 2026-11-11.**  Words in the mockups are placeholders until @piper writes them.  Names are neutral placeholders, not the institution's seed.  `{{braces}}` are per-deployment slots, filled from `.env` the way `PLATFORM_NAME` is.

## Four rules every screen keeps

1. **Where you stand is the first line.**  Under the title, one boxed line says the state: *nothing has been sent*, *received, reference RC-…*, *version 2, in effect from…*.  Not a toast, not the bottom of the page.
2. **The server decides the shape, the model fills one sentence.**  Anything that is a record (a person's own record, a lookup log, a rollup table, a refusal) comes from the tool already shaped, and the agent shows it as given.  The model writes the line above it and answers the follow-ups.  That is the spec's rule that the model never transports facts, applied to how they look.
3. **Invented is said on every surface.**  Each page opens with the banner; each chat record and the export end with the line ([constructed-libraries.md](constructed-libraries.md), "Saying it is invented").  The banner is a template switch, on for a constructed portal.
4. **No state is drawn as an error.**  A refusal, a hold and a suppressed cell are the system working.  No red, no warning icons.  Colour only repeats what the words already say.

## 1. Review and assert

Mockups: [`intake-review.html`](staff-portal-screens/intake-review.html) (mid-review, every field state on one page), [`intake-sent.html`](staff-portal-screens/intake-sent.html) (the receipt).

**Where it lives.**  Served by the draft-fields service at `/intake/d/<draft-id>`, through the edge, signed in through the same Keycloak as the chat.  The draft ID is unguessable, but the boundary is the session: the page opens only for the draft's owner (session email equals the email LibreChat stamped when the agent created the draft).  Anyone else gets the wrong-account page in §5.  The agent's only part is to hand over the link.

**A field has four states**, and the page shows which one in words:

| State | Looks like | Moves to |
|---|---|---|
| Drafted, not confirmed | Editable control holding the draft, "Not confirmed", a **This is right** button | Confirmed |
| Changed, not confirmed | Same, plus "Changed from the draft" with the draft behind a disclosure and **Put the draft back** | Confirmed |
| Confirmed | Plain text, "Confirmed 9:41 pm", "as drafted" or "you changed the draft", an **Edit** link | Edit → back to unconfirmed |
| Not answered | Dashed border, empty control, "This didn't come up in your conversation" | Confirmed, if they fill it |

- **Each field is its own form posting to the server.**  The server records the value, `confirmed_at` from its own clock, and `changed` (final value differs from the agent's draft, whitespace-normalized).  That is counsel's whole list, and a client-side checkbox can't be trusted for "when".  Editing a confirmed field clears its confirmation.  With script on, the same posts go by `fetch` and the page doesn't reload; with script off, it still works.
- **Person-only fields.**  The rule's category is never drafted.  The field schema marks it `person_only`, the draft service refuses any agent write to it, and the page renders it with nothing selected, options in the rule's own order, and an **I'm not sure, and I'd like the office to tell me** option.  Without that option, the page would push a person into classifying their own project, which is the office's job.
- **Empty never blocks.**  The send box lists the fields that will go as "not answered", so nothing goes blank by surprise.  What blocks sending is only a field that holds a value nobody has confirmed, and the box links straight to each one.
- **One assert.**  The assert sentence sits directly above one checkbox and one button, both disabled (`aria-disabled`, with the outstanding list as the description) until nothing is outstanding.  No confirmation dialog after it: a second "are you sure?" teaches people to click through, and the page has already asked field by field.
- **Leaving is a first-class action.**  "Not now" goes back to the chat.  **Delete this draft now** deletes on the server at once and lands on "This draft is gone.  Nothing was sent."  The status line says when an unsent draft is deleted on its own.
- **After sending**, the same link shows the receipt and only the receipt: the reference, the time, what happens next, and every field exactly as the office got it, each with its confirmation mark.  No edits from here; a change goes to the office by email with the reference.  "Save a copy" is the browser's print, so the service writes no copy for the person.

**What I need from @marco:** the field schema carries `id`, `label`, `asks` (the help line), `kind` (`text` / `long` / `date` / `choice`), `person_only`, and for choices their options in order.  The draft carries per field `draft_value`, `value`, `confirmed_at`, `changed`.  The submission is assembled from those alone.

## 2. The faculty notice

Mockup: [`notice.html`](staff-portal-screens/notice.html).

- **Public, no sign-in.**  It is mailed as a link before the first pass, and a person has to be able to read what they were sent without an account.  `/notice/` is the current version, and `/notice/v<N>/` is each version's permanent address.  A superseded version stays readable, with "superseded by version N" where the current one has "what changed".
- **Version, date and what changed come first,** above the title's first section.  A person who got version 2 already read version 1; the change is what they need.
- **Fixed section order**, matching counsel's list, so two versions compare by scrolling: what the record is (counsel's purpose sentence, verbatim) → what it is not → what it holds about you → where it comes from → who can look → you can see who looked (with the delay sentence) → how to correct it → how long it's kept → who to ask → the version table.
- **"What it is not" is second, not last.**  The faculty position is that a co-authorship is not evidence of a restriction.  A reader who stops after two sections should already have that.
- **Which version *you* were sent is in your record**, not on the notice.  The notice stays public and identical for everyone; the personal fact lives where the person is signed in (§3).
- The page for outside co-authors (@nora's item 3) uses this template with its own sections.

## 3. Your own record

Mockup: [`my-record.html`](staff-portal-screens/my-record.html).  This one is chat, so what's specified is the shape of `my_record`'s and `my_lookups`' output.

- **The tool returns a `display` block as well as the data.**  Markdown the server renders: fixed order, every string escaped, the source on every line.  The agent's instructions (@piper's) say to show it as given under one sentence of its own.  A model summarizing someone's record about them in its own words is the failure this rules out.
- **Order:** *In short* (counts, identity status, last refreshed, lookups this year, held items, which notice version and when) → who the record thinks you are → institutions you've listed → co-authors grouped by their institution, busiest first → papers, newest first → held for a check → what you can do here.
- **Every line has a handle** (`I1`, `A2`, `C3`, `P2`, `L1`).  `flag_error` takes a handle, so a person can say "`C3` isn't my co-author" without quoting a title back.  Handles are stable within one `my_record` result; the server maps them to row IDs.
- **Sources are words**, not codes: *campus library*, *consortium library*, *you supplied this*, *staff decision*, and *the library's own automatic grouping, not confirmed by a person* wherever an identity is algorithmic.
- **Long lists stop at a few lines** and say how many more and how to ask.  A record with 140 papers is not one chat message.
- **Country appears once per institution, in brackets after its name,** with the line "the country is the institution's, never a person's" above the list.

**`my_lookups`** reads the same way, with two rules that are about the hold (§5.4):

- **The delay sentence is on every answer**, whether or not any hold has ever existed.  Shown only when there is one, the sentence would be the disclosure.
- **Counts count only what the person can see.**  "Looked at 2 times this year" in *In short* must not include a held entry.
- **A released entry appears under "New since you last asked"** at the top, with its real date and the date it was shown from, so it isn't lost far down a list sorted by date.

## 4. The export

Mockup: [`export.svg`](staff-portal-screens/export.svg).

- **One SVG file:** no script, no outside fonts or links, its own background so it reads the same dropped onto a dark faculty page.  `<title>` and `<desc>` carry the whole web in a sentence each, for a screen reader.  The data-file form sits beside it and holds the same rows.
- **The server computes the layout:** the person at the centre, institutions placed busiest-first clockwise from the top, co-authors inside their institution's box, spoke width by shared papers, dashed links between co-authors who share a paper.  Deterministic, so the same record draws the same picture.
- **Colour carries nothing, and nothing groups by country.**  The country is printed under the institution's name and that is all.  A picture that clusters a person's co-authors by country is the thing the record refuses to be.
- **The footer** says: as of when, what the lines mean, that it's a snapshot, the source, that consortium-only records are left out, and, on a constructed portal, that everything in it is invented.
- Every name is XML-escaped when it's written: stranger-written text is about to sit on a university web page.

## 5. The four states

Mockup: [`states.html`](staff-portal-screens/states.html).  The server returns a typed state; the agent's instructions say how each type reads.  Never a free sentence for the model to soften or sharpen.

**5.1 A refusal** reads in three parts, in order: what it won't do; the rule that stops it (never the person's fault); where to go instead, and one thing it *can* do.  Tool result: `{"refused": true, "rule": "<code>", "office": "<name>", "contact": "<slot>"}`, with `rule` from a fixed list (`origin`, `not_your_record`, `no_access`, …).  `no_access` reads the same whether the Groups API said no or couldn't be reached: "try later" would tell a stranger which one happened.  On the intake service, the wrong-account page names the *viewer's* account, never the draft's owner, and a missing, expired and deleted draft share one page.

**5.2 A quarantined record.**  Staff read "quarantined"; everyone else reads "held for a check".  It never shows a title, author string or affiliation text from the held record: a handle, the DOI link and the check that held it (from a fixed list: `instruction_like`, `hidden_characters`, `malformed`).  In the review queue it's a table with a "touches N roster members" count; in an answer that counts, one line saying it isn't counted and where it is; in a person's own record, the line keeps its handle and DOI link and loses its title.

**5.3 A suppressed count.**  Outside compliance and the library, a cell under five reads **fewer than 5**, in words, where the number would be.  A complementary cell reads **hidden†**.  The note under every such table says how many cells are hidden and both reasons, and how many in the group are unconfirmed.  A group that is itself under five gets no table, a sentence saying why, and an offer of the wider group.  Tool result per cell: `{"value": null, "suppressed": "floor" | "complement"}`.  A suppressed cell never carries its number, so nothing downstream can leak it.  To compliance and the library, the same table carries **Not for sharing: includes counts under 5** in its caption, so a copy pasted into an email still says it.

**5.4 A lookup under hold.**  To the person, invisible until it ends; that is the hold.  What they get is §3's standing sentence and the released entry under "new since".  To compliance: the entry with a **Held** chip, the date the person sees it from, the hold's handle, who placed it, when, and the fixed period.  Never "until further notice".  Placing and lifting a hold happen outside the chat, in counsel's procedure (@nora's item 2).  No tool on any door can do either.

## Open, and whose

1. **Does a released entry say it was delayed?**  Drawn as yes ("shown from 5 Dec, after a delay counsel set"): the notice promises delays are possible, so naming one after it ends hides nothing the hold protected.  Counsel's call.  @nora
2. **Does `my_lookups` show the office or the person who looked?**  Drawn as the office.  The spec says "who in the compliance office"; a name on a small staff list is a person, with their own interests.  @esmerelda
3. **How long an unsent draft lives.**  Drawn as seven days, then deleted.  It is the conversation in another shape, so it belongs with retention.  @esmerelda
4. **The intake's field list,** including which are `person_only`.  Seven stand-ins are drawn.  @esmerelda
5. **The edge route for `/intake/`**, and its sign-in client.  @geordi
6. **Whether LibreChat 0.8.8 shows a `display` block faithfully** enough to rely on, or whether `my_record` should hand over a link the way the export does.  A link to a page would mean exposing the desk through the edge, which the spec keeps closed, so I'd test the block first.  @piper scores it in the evals.
