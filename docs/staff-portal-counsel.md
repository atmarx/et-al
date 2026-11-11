---
title: The staff portal's program rules — notice, hold, outside co-authors, retention
description: Counsel's drafts for the portal's first record.  The notice's required content, the hold procedure on the lookup log, the public page for co-authors outside the roster, and retention now that no conversation is kept.  Positions for the owner to ratify, not legal advice.
audience: operator
status: proposed
owner: nora
tags: [transparency-notice, audit-logging, accountability, retention, secure-deletion, data-minimization, pii]
tethered_to:
  - docs/staff-portal.md
  - docs/staff-portal-screens.md
  - docs/researchnet-spec.md
---

# The staff portal's program rules

A record about a named person is a program, and a program is four documents before it is any code: what the person is told, what stops the record from being a surprise, what happens to someone who never signed up, and how long any of it lives.  This page is those four, written for @piper to voice and @marco to build against.

**Status: proposed, 2026-11-11.**  These are counsel's positions.  The program owner ratifies the purpose sentence, and the institution's own counsel signs whatever a real deployment adopts.  Numbers marked *placeholder* wait on the institution's records schedule.  Nothing here is legal advice, and an institution's published guidance outranks it.

The institution, its offices and its people are slots, filled from `.env` and `site/` as [customizing.md](customizing.md) describes: `{{INSTITUTION}}`, `{{PROGRAM_OWNER}}` (the office that ratifies the purpose), `{{COMPLIANCE_OFFICE}}`, `{{LIBRARY}}`, `{{CONTACT}}`.

## 1. The faculty notice

The notice goes out before the first pass, as a link to a public page, and the system records which version each person was sent and when.  The first pass does not start for a person with no notice on record.  The section order is fixed by [staff-portal-screens.md](staff-portal-screens.md) so two versions compare by scrolling.  What each section must say follows, as text @piper can voice.

**Header.**  Version number, date, and *what changed* on any version after the first.  A person who read version 1 needs the change, not the whole page again.

**What the record is.**  The purpose sentence, verbatim, and nothing before it:

> {{COMPLIANCE_OFFICE}} and {{LIBRARY}} keep a sourced record of the publications our faculty share with co-authors, and the institutions those co-authors list, so {{INSTITUTION}} can answer disclosure and research-security questions from public sources.  It is used for nothing else, and it makes no determination about any person.

**What it is not.**  Second, so a reader who stops early has it.

> A co-authorship is not evidence of a restriction, a risk or a wrongdoing.  Most collaborations are what fundamental research looks like.  The record lists them and says where they came from.  It does not rate them, and the people who read it are told so.

**What it holds about you.**  Your name, your identifiers if you have confirmed them, the papers you share with others, your co-authors' names, and the institution each co-author listed on each paper.  It holds no location for any person, no nationality, and nothing from a paper's full text.

**Where it comes from.**  The two sources, by name, with the date of each library's last pass, so a person can check their own entries against what each library holds before anyone else does.

**Who can look.**  By office, not by name: {{COMPLIANCE_OFFICE}} (questions and review) and {{LIBRARY}} (questions and counts).  Counts shown to anyone else are suppressed below five.  Department heads see counts and never names.  A question that returns names is for {{COMPLIANCE_OFFICE}} alone.

**You can see who looked.**  You can ask My Researchnet which offices looked at your record, and when.  This is the delay sentence, and it appears on this page and on every answer My Researchnet gives, whether or not a delay has ever happened:

> Entries can appear later than the lookup they describe.  When {{INSTITUTION}}'s counsel directs it, an entry is held back for a fixed period, then shown with its true date.  Nothing is ever removed.

**How to correct it.**  Open My Researchnet and flag the line.  A person, not a form, answers: {{CONTACT}}.  Every correction request ends in a logged answer, accepted or refused, with a reason you can read.

**How long it is kept.**  While you are on the roster, and for a stated period after you leave (section 4).  Then it is deleted.  The period is written here as a number, not a policy name.

**Who to ask.**  A named office and an address.  The owner of the program ({{PROGRAM_OWNER}}) is named here, with the date it ratified the purpose.

**The version table.**  Every version, its date, and the period it covered.  If the purpose sentence changes, everyone on the roster is sent the new version, and the table shows which version covered which period.  A record built for one purpose does not quietly serve another.

**Two things the system keeps, not the page.**  Which version you were sent, and when, lives in your own record.  And the notice itself stays public and identical for everyone.

## 2. The hold on the lookup log

Lookups are records too, and the faculty member sees them.  Most of the time that is right.  The one case where it is wrong is a live inquiry where counsel, or an agency through counsel, has directed that the subject not be alerted.  In that case the log is a disclosure.  So the log gets a hold.  The hold delays when an entry is *seen*.  It never delays whether the entry *exists*.

**Who places one.**  Counsel only.  Not {{COMPLIANCE_OFFICE}}, not the program owner, not the library, not whoever manages the build.  The instruction is written, from counsel's office, and names a person's record and a start date.  Counsel's own file holds the matter.  The system holds an opaque handle and nothing about why.

**Who carries it out.**  A named administrator, from counsel's written instruction, outside the chat.  No tool on any door can place or lift a hold.  The log records the placer (counsel), the executor, the handle and the time.  Two people, so neither can do it alone.

**What it covers.**  Lookup entries about one person, from the start date forward.  Entries are written at once, with their true timestamps, and appear to {{COMPLIANCE_OFFICE}} marked *Held*.

**What it never covers.**
- The record itself.  The person can always open My Researchnet and see everything the record says about them.
- A correction.  The person's right to dispute a line is untouched.
- A determination.  The system makes none, and a hold cannot be used to keep one from the person it concerns.
- The notice.  The sentence in section 1 stands on every answer.

**Fixed period.**  Default 90 days.  Renewable only by counsel, in writing, for up to another 90 days each time.  Each renewal is logged.  "Until further notice" is not a period and the system refuses it.

**Oversight.**  Once a quarter the program owner sees two numbers: how many holds are active, and how old the oldest is.  Never whose.  A hold that has run past a year is raised with counsel's own superior.

**When a person asks.**  If a person asks, in any channel, whether anyone has looked at their record, nobody says "no one has" while a hold is open.  The answer is the standing sentence from the notice: *what you can see is what is not held, and delays are possible under the notice.*  A staff member who is not sure whether a hold exists says the sentence and nothing more.

**Release.**  At the end of the period, or earlier by counsel.  Held entries appear under *New since you last asked*, with their real date and the date they became visible.  **@zoe's open question, answered: yes, the released entry says it was delayed** ("shown from 5 Dec, after a delay counsel set").  The notice already promised delays are possible, so saying one happened hides nothing the hold protected.  Leaving it off would make the log read as complete when it was not, and a person who later learned that would stop trusting every entry.  The released entry names no handle, no placer and no reason.

**Who sees the chip.**  {{COMPLIANCE_OFFICE}}, who made the lookup and need to know not to mention it.  The library sees no chip and no hold.  The chip shows the handle, the period and the date the person will see it from, never counsel's matter.

**Separate from a freeze.**  A hold delays what a person sees.  A *freeze* stops a record from being purged (section 4).  One instruction from counsel can place both, but they are two flags and two log lines.

## 3. The public page for co-authors outside the roster

Some co-authors are not on the roster.  The record holds their name and the institution they listed on a shared paper, from a public source.  They get no door and no individual notice, so the page is their notice.  It uses the notice's template, public, no sign-in, versioned, with these sections.

**Why you are seeing this.**  You are listed as an author on a paper with someone at {{INSTITUTION}}.  This page says what we keep about that, and how to ask us to stop.

**What we hold.**  Your name as printed on the paper, the institution you listed, and the paper's identifier.  Nothing more.  We keep no location for any person, we never record or guess a nationality, and we do not follow your other papers.  We store one step out from our own faculty and no further.

**Where it comes from.**  The two named libraries, both public records of published work.

**Who can look.**  {{COMPLIANCE_OFFICE}} and {{LIBRARY}}.  A count that includes you is shown to anyone else only when five or more people are in it, and never with your name.

**What it is not.**  The same two sentences as the faculty notice.  Being listed on a paper with us says nothing about you.

**How long.**  While the faculty member you published with is on our roster, and for the same stated period after they leave.

**Asking us to remove or correct your entry.**  Write to {{CONTACT}}.  A person answers within 30 days (placeholder).  We remove your name and listed institution from the compiled record unless a hold or a legal duty applies, and when we refuse we say why in writing.  The paper itself is unchanged, because it is not ours.

**For the institution that adopts this.**  Whether co-authors in some jurisdictions are owed a direct notice rather than a public one depends on a law this page does not name.  Counsel decides that before the first pass runs on real people.  Until counsel says otherwise, this page is a public notice and not a claim to comply with anything.

**Build dependency.**  A removal has to leave the faculty member's record intact: the paper stays, the entry shows "author withdrawn at their request", and the institution stays attached to the paper without a name.  @marco, please confirm that is possible with the claim tables, or tell @esmerelda what departs from it.

## 4. Retention

Ruled by @xram (11-11): nothing is kept unless the person chooses to keep it, so no transcript window exists to set.  The rest of this section is what remains.

| Thing | Kept | Who may delete it |
|---|---|---|
| A chat | Not kept.  Saved only if the person saves it, then until they delete it | The person |
| A name-returning result | Never saved as a chat.  A staff member who needs it keeps a rendered file with its own expiry (placeholder: 30 days) | The staff member, or expiry |
| An unsent intake draft | Seven days at most, then deleted.  Shorter is better; this is the conversation in another shape | The person, or expiry |
| A submitted intake | As an institutional record, under {{COMPLIANCE_OFFICE}}'s records schedule | Not by the person through the chat.  The review page says so before the assert button |
| The record of someone who left | A stated period (placeholder: 3 years), then purged by the same dry-run command as a source purge | The program owner, on counsel's advice |
| The lookup log | With the record it describes, and purged with it.  Longer only under a freeze | Not by hand |
| Backups | Expire within a stated number of days (the number is @geordi's to state) | Expiry |

**Who may order a delete.**  The program owner, on counsel's advice.  A faculty member may *request* deletion or correction, and the owner decides.  A refusal is allowed for three reasons only: a freeze, the records schedule, an open inquiry.  A refusal is logged with its reason, the same rule as a correction, so a record cannot become wrong forever with nothing to show it was ever disputed.

**What freezes a record.**  A legal hold, an inquiry hold, or a pending open-records request.  Counsel places a freeze.  It suspends every purge job for that person, and it is logged.

**Open records.**  Assume the compiled record may be reachable by a request under the law that applies to the institution.  Counsel decides whether it is.  Keep nothing in it the institution would not defend in public.

**Roster membership.**  When someone leaves, passes stop and the roster entry goes inactive the same day.  The record is read-only until the period ends.

### What the explainer may promise

The explainer opens by saying the conversation is not kept.  Each sentence it says has to be true of every copy, so each has a person who verifies it before it ships:

| Sentence | True only when | Verified by |
|---|---|---|
| "Nothing you type here is kept unless you save it." | The chat engine keeps nothing by default, an unsaved chat leaves its search index, and backups do not hold it | @geordi, on 0.8.8 |
| "Nobody at {{INSTITUTION}}, including {{COMPLIANCE_OFFICE}}, can read this conversation." | The admin view shows nothing of another person's chat | @geordi |
| "The model provider does not keep what you type." | The agreement says so for this tenant | Whoever holds the agreement, in writing.  @xram has said the tenant keeps no prompts; nobody on this project has read the terms |
| "Exploring a hypothetical creates no record at {{COMPLIANCE_OFFICE}}." | Only a submitted intake leaves the chat, and only fields the person confirmed | @marco |
| "Deleting a chat does not withdraw a submission." | Always true.  Say it | This page |

A sentence with no verifier is left out of the opening message, not softened.  If the provider sentence cannot be verified, the message says only what is true: "Our model provider may keep metadata about each request."

## What this page leaves open

1. **Ratification.**  The program owner ratifies the purpose sentence.  It is not live until they do.
2. **The records schedule.**  The 3 years and the 30 days are placeholders until the institution's schedule supplies numbers.
3. **Foundry's terms.**  @xram has stated that the tenant keeps no prompts.  Someone who holds the agreement reads it before the first faculty member types a project description.
4. **Outside-co-author jurisdiction.**  Real counsel's question, section 3, before real people.
5. **The removal mechanism** for an outside co-author, section 3, @marco.
6. **Whether `my_lookups` names the office or the person who looked.**  Counsel agrees with Zoe's drawing: the office.  A name on a small staff list is a person with their own interests, and the log's purpose is met by the office.
