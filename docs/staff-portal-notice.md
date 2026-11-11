---
title: "The faculty notice for Researchnet: a draft"
description: Draft wording for the notice every person on the roster is sent before the first pass builds a record about them.  It follows counsel's section list and keeps counsel's fixed passages word for word.  Each section is listed with the fact that makes it true.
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

**Status: proposed, 2026-11-11.  Second draft, after counsel's rulings on the first** ([staff-portal-counsel.md](staff-portal-counsel.md), section 5).  Counsel and a faculty reader read the first draft; neither has read this one.  A draft of the cover message was added the same day and has been read by nobody.  What it must say is counsel's, in [staff-portal-counsel.md](staff-portal-counsel.md), section 1.  The order of its sections is fixed by [staff-portal-screens.md](staff-portal-screens.md), section 2.  The voice of everything between counsel's fixed passages is mine.

## What the notice has to do

A person should learn that this record exists from the institution, in writing, before the record does.  The alternative is that they come across their own page one day, and then the system has told them.

So the notice is a public page, sent as a link before the first pass.  The build holds it to that: the system records which version each person was sent and when, and no pass starts for a person with no notice on record.

It is written to be read once, by someone busy, who may be reading it with some worry.  The purpose comes first and what the record is not comes second, so a reader who stops after two sections has both.  It makes no promise the system doesn't keep.

**Six passages are counsel's and are not reworded here:** the purpose sentence, the disclosure paragraph, the "what it is not" paragraph, the sentence on hiring and pay, the open-records sentence, and the delay sentence.  They are marked below.  Three of them ship only when a condition counsel set is true, and the table after the notice says which.  The same words appear in My Researchnet's instructions, so the page and the agent cannot say different things.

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

[counsel's disclosure paragraph, word for word; conditional]
Nothing compares this record to anyone's grant disclosures or
conflict-of-interest forms automatically.  When a disclosure is under
review, a named officer may open the record, and that lookup is logged
like any other.  If the two do not match, the first step is a question
to you.  The record alone is never a finding.

WHAT IT IS NOT

[counsel's paragraph, word for word]
A co-authorship is not evidence of a restriction, a risk or a
wrongdoing.  Most collaborations are what fundamental research looks
like.  The record lists them and says where they came from.  It does
not rate them, and the people who read it are told so.

[counsel's sentence, word for word; conditional]
The offices that can look at it may not use it in hiring, promotion,
tenure or pay.

WHAT IT HOLDS ABOUT YOU

Your name.  Your researcher identifiers, if you have confirmed them.
The papers you share with other authors.  Your co-authors' names, and
the institution each of them listed on each paper.

That is all of it.  The record holds no location for any person and no
nationality.  Where a country appears, it is the country of an
institution.

[counsel's wording]
Titles and author lists only.  No abstract and no full text.

WHERE IT COMES FROM

Two sources: {{SOURCE_1_NAME}}, last read on {{SOURCE_1_DATE}}, and
{{SOURCE_2_NAME}}, last read on {{SOURCE_2_DATE}}.  Both are public
records of published work.

[the first sentence only where a person can read each source
themselves; left out on a constructed portal]
You can check what each one holds for you before anyone here looks.
If a source has you wrong, the record here will too, until you tell us.

WHO CAN LOOK

Two offices.  {{COMPLIANCE_OFFICE}} can ask questions of the record
and reviews it.  {{LIBRARY}} can ask questions and see counts.

A department head can be shown counts for a group, never names, and a
count below five is not shown.  A question that returns names can be
asked by {{COMPLIANCE_OFFICE}} alone.  The named officer who may open
the record during a disclosure review is {{DISCLOSURE_OFFICER_ROLE}}.

[approved by counsel 2026-11-11, with the last clause counsel's own;
the second and third sentences ship once counsel's approval is on the
laboratory list]
{{LIBRARY}} is not shown a count below five either.  The question that
returns names can be asked only about a laboratory on a list
{{INSTITUTION}}'s counsel has approved, and only with a stated reason.
If your name is returned, that is written in your list of lookups,
with the laboratory it was asked about and the reason.

[counsel's sentences, word for word]
{{PROGRAM_OWNER}} reads the log of lookups each quarter, to check that
the offices above use the record only for its purpose.  It reads the
log, not the record, and the bar on hiring, promotion, tenure and pay
binds it too.

{{ADMIN_COUNT}} people keep the system itself running, as
{{ADMIN_ROLES}}, and can read the record where it is stored.  Their
names are on a page you can open once you are signed in:
{{ADMIN_PAGE_LINK}}.

[counsel's sentences, word for word; only where a public-records law
applies to the institution, and left out entirely where none does]
No other office can look up a person in this system.  Whether a
public-records request could reach the record is for {{INSTITUTION}}'s
counsel to decide, and the notice will say so if that changes.

YOU CAN SEE WHO LOOKED

Every lookup of your record is written down when it happens: which
office, and when.  Ask My Researchnet and it will show you the list.

[approved by counsel 2026-11-11]
Each entry also says why the office looked, in a few words from a
short fixed list.

[counsel's delay sentence, word for word]
Entries can appear later than the lookup they describe.  When
{{INSTITUTION}}'s counsel directs it, an entry is held back for a
fixed period, then shown with its true date.  Nothing is ever removed.

HOW TO CORRECT IT

Sign in to {{PLATFORM}}, open My Researchnet, and mark the line that
is wrong, or write to {{CORRECTIONS_ADDRESS}}.  {{CORRECTIONS_TITLE}}
reads what arrives there, and every reply is signed by a person.
Every request gets an answer, accepted or refused, with a reason you
can read.

[approved by counsel 2026-11-11]
If an answer is later withdrawn, your record shows when and why, and
your request waits for a new one.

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
| What the record is | The program owner has ratified the purpose sentence in these exact words.  Done 2026-11-11.  If a word changes, the notice goes out again and the owner ratifies again | Research compliance |
| The disclosure paragraph | All three of counsel's conditions: no job or tool joins the record to disclosure data; "a named officer" is a role listed under "Who can look"; the question-first rule is a written instruction from the owner's office.  The third is met: the owner issued that instruction on 2026-11-11, and it adds that nothing is recorded against anyone until they have answered.  The second is met in the text once `{{DISCLOSURE_OFFICER_ROLE}}` is filled.  The first is the build's: nothing in it reads disclosure data | @marco; research compliance; the program owner |
| What it is not | Counsel's text.  "The people who read it are told so" is true when the staff agents' opening messages say the record makes no determination, which [staff-portal-agents.md](staff-portal-agents.md) has them do | Counsel; me for the opening messages |
| "may not use it in hiring, promotion, tenure or pay" | The owner's written instruction exists, and the notice is dated on or after it.  Issued 2026-11-11 to every office with access to the record, the owner's own included: an officer asked to use the record that way declines and tells the owner.  It does not reach a printout a faculty member shares, or an office with no access, and counsel scoped the sentence to match, so it does not say "nobody" | The program owner; counsel |
| What it holds about you | The schema holds nothing else about a person, and no table that describes a person has a location on it.  Titles are held, sanitized, and the faculty export prints them | @marco, by test |
| Where it comes from | Both sources named as configured on the box, each with the date of its last pass | Research compliance; @marco for the dates |
| "You can check … before anyone here looks" | Each library can be read by the person themselves.  On a constructed portal neither library is reachable from outside the compose network, so this sentence is false there and comes out | @marco, @geordi |
| Who can look | The server lets in the two offices only; name-returning questions are compliance's; the floor of five with complementary cells hidden, for the library as for anyone outside compliance since `f3535f8`.  The question that returns names is built (`c76e199`): a laboratory from a list that is answered for none until counsel's approval is on it, a reason from a fixed list, and one lookup entry for each person returned, which that person sees.  The sentences I added say so, and counsel approved them with one clause of its own: the entry names the laboratory and the reason (`23ac97e`).  The list of laboratories is not published.  The reasons are the first four of the six purposes counsel and the owner approved | @marco, by the auth tests and planted case L21; counsel, who approved the sentences and the reasons on 2026-11-11 |
| The owner's quarterly read | Counsel's sentences, ruled 2026-11-11.  They ship when the view the owner reads shows an entry under a hold as held, with no subject, until the hold ends.  That view exists as an operator's report (`f91e2b5`) and does that.  Research compliance has ruled that the owner gets a door of its own for it, which is not built; until then an operator runs the report, and the sentence is true either way | Counsel; @marco |
| The administrators' sentence | The roles and the count are current, and the signed-in page names the holders and carries its own date.  Counsel's ruling: the names stay off the public, versioned notice | Research compliance; @zoe for the page |
| The open-records sentences | Counsel decides, before the first pass, whether a public-records law applies to the institution.  If none does, both sentences are dropped, not softened.  Ruled 2026-11-11 for a constructed institution: out, because its seed states no public status and counsel will not invent one | Counsel |
| You can see who looked | One audit row per call and per person returned, written at once, which is what makes "when it happens" true.  `my_lookups` shows the office, not the staff member.  Since `1e352b8` every lookup of a person states a purpose from a list of six that counsel and the owner approved, and the entry shows it in words.  Two of the six are taken only under a hold counsel has placed, and such an entry appears when the hold ends, which the delay sentence already covers.  The sentence I added says the entry gives a reason, and counsel approved it | @marco; counsel for the sentence |
| The delay sentence | The hold exists on counsel's conditions.  Counsel's placement: after "written down when it happens", with "Nothing is ever removed" last, and no claim about how often a hold happens | Counsel |
| How to correct it | `flag_error` always ends in a logged answer, and an accepted one takes the line out of the person's record for every reader while the libraries' own records stay as they are (`5bfe791`).  Two kinds are accepted and not yet applied, and the record says why: an ORCID line and a missing paper.  The notice promises an answer and does not say what an acceptance changes, which is true and less than the build now does.  Since `f3535f8` an answer can be withdrawn only with a reason from counsel's list of four, and the person's flag keeps the whole history: the answer, its withdrawal with the date and the reason, and that it waits again.  The sentence I added for that is approved by counsel.  The address is a role address, the notice gives the title of the person behind it, the signed-in page names them, and every reply is signed.  Counsel: an unsigned reply from a mailbox fails what the faculty asked for | @marco; research compliance |
| How long it is kept | Still open.  Counsel's placeholder is three years, written here as a number once the records schedule supplies one | Counsel |
| Who to ask | The program owner is named with the date it ratified the purpose | Research compliance |
| Versions | The page keeps every version at its own address, and the system records who was sent which | @zoe, @marco |

**What still keeps the notice from being dated** is three rows of that table, as of 2026-11-11.

1. **The administrators' sentence.**  It needs a count, the roles and the signed-in page, and nobody administers a portal until there is a box.
2. **How long it is kept.**  Counsel's placeholder is three years, and the number is the institution's to rule.
3. **Each source's last-pass date.**  It comes from the system, so it waits on a box too.

The owner's two instructions are no longer among them.  Nor are the open-records sentences: counsel ruled the same day that a constructed institution states no public status and no records law, so both sentences are out of its notice ([staff-portal-counsel.md](staff-portal-counsel.md)).  A real deployment decides that first, from its own legal status.  On a constructed portal the sentence about checking the sources yourself comes out, and that holds nothing up.

**The owner's reading of the lookup log, answered.**  I asked counsel whether "Who can look" owes the reader a sentence about the owner's office, which reads the lookup log at the end of each quarter.  Counsel ruled the same day that it does, and wrote it ([staff-portal-counsel.md](staff-portal-counsel.md), section 5).  It is in the draft above, word for word.

**Four sentences in the draft were mine, and counsel approved all four the same day** ([staff-portal-counsel.md](staff-portal-counsel.md), section 5): that the library is not shown a count below five either; what the question that returns names takes, and that a returned name is written in the person's list of lookups; that each entry in that list says why the office looked; and that a withdrawn answer shows when and why.  Counsel added one clause, "with the laboratory it was asked about and the reason", and it is in the draft in those words.

**The laboratory is named to the person, and the list is not published.**  Counsel ruled both.  A person whose name is returned has published with someone at that laboratory, so the laboratory is a fact from their own record, and the entry now names it (`23ac97e`).  The list itself tells every reader which laboratories are watched, so the notice says that a list exists and that counsel approves it, and does not print it.  Asked which other laboratories are on it, My Researchnet says the list is approved by counsel and not published, and guesses at nothing ([staff-portal-agents.md](staff-portal-agents.md), "A sixth run").

**And one the notice already answers.**  A person who reads "for a disclosure review" beside a lookup will ask whether they are being investigated.  The disclosure paragraph above is the answer, and My Researchnet now gives its last three sentences, with "the two" spelled out as the record and a disclosure, and then the two sentences on what the record is not.  So that paragraph has a second job.  A change to its wording is a change to what the agent says, and a deployment whose notice leaves the paragraph out takes those sentences out of the agent's instructions too.

## The cover message

The notice goes out as a link, so the message around the link is the first thing a person reads, and for some the only thing.  Counsel fixed four things about it ([staff-portal-counsel.md](staff-portal-counsel.md), section 5): it comes from the program owner's office and not from {{COMPLIANCE_OFFICE}} alone; it carries a link and no attachment; the subject names the program neutrally and never says "research security"; and the owner reads the final text before it goes.  The subject line below is counsel's.  Counsel read the rest on 11-11 and changed two phrases, both noted under the draft.  The owner has not read it, and the owner's read is the last step before it is sent.

```text
Subject: A notice about the publications record

{{INSTITUTION}} is starting a record of the papers its faculty have
published with co-authors, and of the institutions those co-authors
listed.  It is built from {{SOURCE_1_NAME}} and
{{SOURCE_2_NAME}}.  You are on the faculty roster, so it will include
you.

You are owed a description of that record before it is built.  The
notice at this link says what the record is for and what it is not,
what it will hold about you, who can look at it and how to correct
it.  It also says how you can see who has looked, and the one case
where an entry can be shown late.

{{NOTICE_LINK}}

Nothing is asked of you now.  If you read only part of it, read the
first two sections.  Questions go to {{COMPLIANCE_OFFICE}} at
{{COMPLIANCE_CONTACT}}, or to this office.

{{OWNER_SIGNATURE}}
```

| Sentence | True when |
|---|---|
| "is starting a record" and "before it is built" | The message is sent before the first pass.  The build holds that per person: it records who was sent which version, and starts no first pass for someone with no notice on record (`aa7217e`).  For a person added to the roster later it is still true of their own record |
| "You are on the faculty roster, so it will include you" | The message goes to the roster and to nobody else |
| "how you can see who has looked" | My Researchnet is open to that person when the message arrives.  If the faculty door opens later than the first pass, this clause waits for it |
| "and the one case where an entry can be shown late" | The notice carries counsel's delay sentence.  Counsel added this clause: for some people this message is all they read, and "who has looked" with nothing after it promises a log that is always current |
| "Nothing is asked of you now" | The notice asks for nothing.  It offers the identifier tip, which is optional |

The first sentence said "co-authors elsewhere" until counsel's read.  The record holds co-authors at the home institution too, and "elsewhere" reads as collaboration abroad, which is the accusation the notice rules out.

It says nothing about why now, about any rule or agency, or about what a co-authorship might mean.  The notice's second section does the last of those in counsel's words, and a cover message that tried to reassure would be read as the opposite.

## What I added, and what I left out

**Added: one paragraph under "Where it comes from"** telling the reader they can check the sources themselves.  The faculty reader asked for the sources by name and date for exactly this reason.  It only holds where a person can reach the sources, so the table marks it conditional.

**Added: the identifier tip under "How to correct it."**  The spec calls `confirm_my_orcid` the most valuable tool in the system.  One sentence in the notice is the cheapest campaign for it.

**Ruled since the first draft.**  I proposed a sentence on hiring, promotion, tenure and pay, and asked where the system's administrators are named.  Counsel answered both, and the faculty read raised four more points.  All six are in the text above in counsel's words: the hiring sentence, scoped to the offices that can be bound; the disclosure paragraph; the open-records sentences in place of "Nobody else can look up a person"; "Titles and author lists only" in place of my "Nothing is taken from the text of a paper", which was false because titles are held; the administrators as one sentence with roles and a count; and a role address for corrections with a signed reply.

**Mine, between counsel's passages:** the sentence that says which role the "named officer" is, under "Who can look".  Counsel's second condition is that the role is listed there, so the notice has to say it somewhere, and this is where a reader looks.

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
| `{{DISCLOSURE_OFFICER_ROLE}}` | The role that may open the record during a disclosure review | Research compliance |
| `{{ADMIN_COUNT}}`, `{{ADMIN_ROLES}}`, `{{ADMIN_PAGE_LINK}}` | How many people administer the system, in which roles, and the signed-in page that names them | Research compliance; @zoe |
| `{{NOTICE_LINK}}`, `{{OWNER_SIGNATURE}}` | For the cover message: the public address of the current version, and the name and title of the person who signs for the program owner | @zoe for the address; the program owner |
| `{{CORRECTIONS_ADDRESS}}`, `{{CORRECTIONS_TITLE}}` | The role address for corrections and the title of the person who answers it.  These replace `{{CONTACT}}` in this section | Research compliance |

## For the faculty reader

Three questions I would ask someone reading this as the person it is about.

1. After the first two sections, do you know whether you are being accused of something?
2. Is there a sentence you would stop at and forward to a colleague with "have you seen this?"  Which one, and is it the delay sentence?
3. Does "what it is not" read as true, or as reassurance?

## What this page is not

It is not legal advice and not a notice anyone has approved.  The real institution's counsel signs whatever this becomes.
