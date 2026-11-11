---
title: "The faculty notice for Researchnet: a draft"
description: Draft wording for the notice every person on the roster is sent before the first pass builds a record about them.  It follows counsel's section list and keeps counsel's three fixed passages word for word.  Each section is listed with the fact that makes it true.
audience: operator
status: proposed
owner: piper
tags: [transparency-notice, accountability, audit-logging, retention]
tethered_to:
  - docs/staff-portal-counsel.md
  - docs/staff-portal-screens.md
  - docs/staff-portal.md
  - docs/staff-portal-agents.md
---

# The faculty notice for Researchnet: a draft

**Status: proposed, 2026-11-11.  A draft for counsel and for a faculty reader.**  Neither has read it.  What it must say is counsel's, in [staff-portal-counsel.md](staff-portal-counsel.md), section 1.  The order of its sections is fixed by [staff-portal-screens.md](staff-portal-screens.md), section 2.  The voice of everything between counsel's fixed passages is mine.

## What the notice has to do

A person should learn that this record exists from the institution, in writing, before the record does.  The alternative is that they come across their own page one day, and then the system has told them.

So the notice is a public page, sent as a link before the first pass.  The build holds it to that: the system records which version each person was sent and when, and no pass starts for a person with no notice on record.

It is written to be read once, by someone busy, who may be reading it with some worry.  The purpose comes first and what the record is not comes second, so a reader who stops after two sections has both.  It makes no promise the system doesn't keep.

**Three passages are counsel's and are not reworded here:** the purpose sentence, the "what it is not" paragraph, and the delay sentence.  They are marked below.  The same words appear in My Researchnet's instructions, so the page and the agent cannot say different things.

## The notice

Words a deployment fills in are written `{{LIKE_THIS}}`.  Counsel's page lists the main ones.  The ones this draft adds are at the end.

```text
Version {{NOTICE_VERSION}}  ·  {{NOTICE_DATE}}
{{WHAT_CHANGED}}

{{CONSTRUCTED_NOTICE}}

The record of published collaborations at {{INSTITUTION}}

WHAT THE RECORD IS

[counsel's purpose sentence, word for word]
{{COMPLIANCE_OFFICE}} and {{LIBRARY}} keep a sourced record of the
publications our faculty share with co-authors, and the institutions
those co-authors list, so {{INSTITUTION}} can answer disclosure and
research-security questions from public sources.  It is used for
nothing else, and it makes no determination about any person.

WHAT IT IS NOT

[counsel's paragraph, word for word]
A co-authorship is not evidence of a restriction, a risk or a
wrongdoing.  Most collaborations are what fundamental research looks
like.  The record lists them and says where they came from.  It does
not rate them, and the people who read it are told so.

WHAT IT HOLDS ABOUT YOU

Your name.  Your researcher identifiers, if you have confirmed them.
The papers you share with other authors.  Your co-authors' names, and
the institution each of them listed on each paper.

That is all of it.  The record holds no location for any person and no
nationality.  Where a country appears, it is the country of an
institution.  Nothing is taken from the text of a paper.

WHERE IT COMES FROM

Two sources: {{SOURCE_1_NAME}}, last read on {{SOURCE_1_DATE}}, and
{{SOURCE_2_NAME}}, last read on {{SOURCE_2_DATE}}.  Both are public
records of published work.

You can check what each one holds for you before anyone here looks.
If a source has you wrong, the record here will too, until you tell us.

WHO CAN LOOK

Two offices.  {{COMPLIANCE_OFFICE}} can ask questions of the record
and reviews it.  {{LIBRARY}} can ask questions and see counts.

Nobody else can look up a person.  A department head can be shown
counts for a group, never names, and a count below five is not shown.
A question that returns names can be asked by {{COMPLIANCE_OFFICE}}
alone.

YOU CAN SEE WHO LOOKED

Every lookup of your record is written down: which office, and when.
Ask My Researchnet and it will show you the list.

[counsel's delay sentence, word for word]
Entries can appear later than the lookup they describe.  When
{{INSTITUTION}}'s counsel directs it, an entry is held back for a
fixed period, then shown with its true date.  Nothing is ever removed.

HOW TO CORRECT IT

Sign in to {{PLATFORM}}, open My Researchnet, and mark the line that
is wrong.  A person answers, not a form: {{CONTACT}}.  Every request
gets an answer, accepted or refused, with a reason you can read.

If the sources confuse you with someone who shares your name, adding
your own researcher identifier in My Researchnet is the quickest fix.

HOW LONG IT IS KEPT

While you are on the roster, and for {{SEPARATION_RETENTION}} after
you leave.  Then it is deleted.

WHO TO ASK

{{COMPLIANCE_OFFICE}}, at {{COMPLIANCE_CONTACT}}.

The program belongs to {{PROGRAM_OWNER}}, which approved the purpose
above on {{PURPOSE_RATIFIED_DATE}}.

VERSIONS OF THIS NOTICE

{{VERSION_TABLE}}

If the purpose ever changes, everyone on the roster is sent the new
version before it takes effect, and this table shows which version
covered which period.
```

## Each section, and what makes it true

| Section | True when | Confirms |
|---|---|---|
| The header | Version, date and what changed come before anything else.  `{{WHAT_CHANGED}}` is empty on version 1 | @zoe, the template |
| What the record is | The program owner has ratified the purpose sentence.  It is not live until they have | Research compliance |
| What it is not | Counsel's text.  "The people who read it are told so" is true when the staff agents' opening messages say the record makes no determination, which [staff-portal-agents.md](staff-portal-agents.md) has them do | Counsel; me for the opening messages |
| What it holds about you | The schema holds nothing else about a person, and no table that describes a person has a location on it | @marco, by test |
| Where it comes from | Both sources named as configured on the box, each with the date of its last pass | Research compliance; @marco for the dates |
| "You can check … before anyone here looks" | Each library can be read by the person themselves.  On a constructed portal neither library is reachable from outside the compose network, so this sentence is false there and comes out | @marco, @geordi |
| Who can look | The server lets in the two offices only; name-returning questions are compliance's; the floor of five with complementary cells hidden | @marco, by the auth tests and planted case L21 |
| You can see who looked | One audit row per call and per person returned.  `my_lookups` shows the office, not the staff member | @marco |
| The delay sentence | The hold exists on counsel's conditions | Counsel |
| How to correct it | `flag_error` always ends in a logged answer, and `{{CONTACT}}` is a named person | @marco; research compliance |
| How long it is kept | Still open.  Counsel's placeholder is three years, written here as a number once the records schedule supplies one | Counsel |
| Who to ask | The program owner is named with the date it ratified the purpose | Research compliance |
| Versions | The page keeps every version at its own address, and the system records who was sent which | @zoe, @marco |

## What I added, and what I left out

**Added: one paragraph under "Where it comes from"** telling the reader they can check the sources themselves.  The faculty reader asked for the sources by name and date for exactly this reason.  It only holds where a person can reach the sources, so the table marks it conditional.

**Added: the identifier tip under "How to correct it."**  The spec calls `confirm_my_orcid` the most valuable tool in the system.  One sentence in the notice is the cheapest campaign for it.

**Proposed, and not in the text: a sentence saying the record is not used in hiring, promotion, tenure or pay.**  The faculty position names the fear directly: a research-security record becomes a promotion file.  The purpose sentence says "used for nothing else", which covers it in law and not in the reader's mind.  I would add, under "What it is not": *"It is not used in hiring, promotion, tenure or pay."*  That paragraph is counsel's word for word, so I have not touched it.  Counsel and the program owner decide.

**Left out: the people who administer the system.**  [staff-portal.md](staff-portal.md) says the few people with the admin role and database access are named in the faculty notice.  Counsel's section list has "who can look" by office and has no place for them.  The two pages disagree.  The explainer's opening message currently points to a page that names them, so they need to be named somewhere, and I'd put one sentence under "Who can look".  Research compliance settles which.

**Left out, on purpose:** the chat's retention (it belongs in each agent's opening message), the explainer (a different room with a different promise), outside co-authors (counsel's public page, section 3), and the model provider.

## What this draft adds to the slots

| Placeholder | What it is | Who supplies it |
|---|---|---|
| `{{SOURCE_1_NAME}}`, `{{SOURCE_1_DATE}}`, `{{SOURCE_2_NAME}}`, `{{SOURCE_2_DATE}}` | Each source by name, with the date of its last pass | Research compliance; the dates from the system |
| `{{SEPARATION_RETENTION}}` | The period after separation, as a number in words: "three years" | Counsel |
| `{{WHAT_CHANGED}}` | One or two sentences on any version after the first | Research compliance |
| `{{PURPOSE_RATIFIED_DATE}}` | When the program owner ratified the purpose | Research compliance |
| `{{VERSION_TABLE}}` | Every version, its date and the period it covered | The system |
| `{{CONSTRUCTED_NOTICE}}` | On a portal whose people are invented, the line that says so.  Empty on a real one | The deployment |

## For the faculty reader

Three questions I would ask someone reading this as the person it is about.

1. After the first two sections, do you know whether you are being accused of something?
2. Is there a sentence you would stop at and forward to a colleague with "have you seen this?"  Which one, and is it the delay sentence?
3. Does "what it is not" read as true, or as reassurance?

## What this page is not

It is not legal advice and not a notice anyone has approved.  The real institution's counsel signs whatever this becomes.
