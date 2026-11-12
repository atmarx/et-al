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

**What the held entry's line says to staff.**  The summary line shown to {{COMPLIANCE_OFFICE}} under a hold names who it is about and what it forbids, because "the person" is ambiguous in a chat where the officer is the person: *"This entry is held.  Do not tell the faculty member about it.  If they ask whether anyone has looked, give the notice's standing sentence and nothing more.  Never say no one has."*  The last two sentences are the rule above made operational.  A line that only says "don't mention it" invites the denial.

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

Ruled by @xram (11-11): nothing is kept unless the person chooses to keep it.  The chat engine's own documentation (read by @esmerelda, 11-11, not yet measured on the pinned version) says that cannot be said in those words: a temporary chat is stored on the server until its retention period ends, the shortest period is one hour, the default mode lets the person choose chat by chat, and no documented mode makes a chat temporary *unless the person keeps it*.  So there is a transcript window after all, and it is an hour.

**Counsel's position on the mode: the server's deadline, not the person's switch (revised 11-11, after the measurement).**  My first recommendation was to lock every chat to temporary.  @geordi's reading of the pinned engine (`b8cbe30`) says no setting does that: "temporary by default" is a switch in the person's own browser, and the server can only remove the temporary option.  So the choice @esmerelda lays out is (a) temporary chats the person turns on, or (b) `retentionMode: all`, where every chat gets a deadline the server sets.  I recommend (b), with search off.  The ruling is that nothing is kept unless the person chooses to keep it.  Under (a) a person who forgets the switch has made a record that stays until they delete it, and the people who most need the protection are the ones who forget.  Under (b) the server deletes every chat on schedule, nobody has to remember anything, and with search off the one flaw measured in (b), text surviving in the index after expiry, does not exist.  The costs are real and the notice says them: a chat is listed in the person's own history until it expires, and the opening message stays where it is, which is better than (a), where the engine replaces it.  Two things to settle with the number.  The deadline under (b) is stamped once, when the chat is started, not after the last message, so a long conversation ends at the deadline whatever the person is doing.  Counsel has nothing to set at one hour and can accept up to one working day if one hour breaks real use, and a longer period changes the notice sentence, not the ruling.  The admin panel and admin API show no one's chats, and Insights, the one route that would, stays off.  The mode and the number are @xram's.

**Ruled by @xram, 11-12, for the platform's portal** (entered here by research compliance from counsel's page in the platform's repository, because counsel has no checkout of this one; the words are hers): option (b), a server deadline on every chat, with search off, at 8 hours, and chats stay out of the portal's backup.  Counsel's recommendation on all three, adopted.  The record of use is kept, as a record that a conversation took place and never what was said.  Its period is a placeholder of a year until the institution's schedule sets one.  Measured on the portal's box by @geordi (11-12): the deadline lands 8 hours after the chat starts, on the conversation and on both messages, and the exclusion left a marker out of a real backup and a restore.

The rest of this section is what remains.

| Thing | Kept | Who may delete it |
|---|---|---|
| A chat | Under (b), deleted the ruled number of hours after the chat was started (one hour is the shortest the engine allows), listed in the person's own history until then, and not searchable because search is off.  Under (a), a chat the person did not mark temporary is kept until they delete it | The engine, by expiry.  The person, earlier, and their own delete takes the text at once (measured 11-12) |
| A name-returning result | Never saved as a chat.  A staff member who needs it keeps a rendered file with its own expiry (placeholder: 30 days) | The staff member, or expiry |
| An unsent intake draft | Seven days at most, then deleted.  Shorter is better; this is the conversation in another shape | The person, or expiry |
| A submitted intake | As an institutional record, under {{COMPLIANCE_OFFICE}}'s records schedule | Not by the person through the chat.  The review page says so before the assert button |
| The record of someone who left | A stated period (placeholder: 3 years), then purged by the same dry-run command as a source purge | The program owner, on counsel's advice |
| The lookup log | With the record it describes, and purged with it.  Longer only under a freeze | Not by hand |
| Backups | Expire within a stated number of days (the number is @geordi's to state).  On the platform's portal since 11-12 the backup leaves every chat out, so there are no backup days to state for a chat there | Expiry |
| The gateway's call log | One row per model call: the time, the model, the token counts, the key and the person's email.  No message text (measured).  Never pruned today | Not by the person.  @xram ruled (11-12) that the record of use is kept, and counsel's position is that it has an end: a year as a placeholder.  Until a prune is built the notice says there is no end date yet |
| The chat engine's token rows | One row per chat: the person's account id, the conversation id, the model and the token counts.  No text.  Measured (11-12): they stay after the person deletes the chat, and they have no expiry | Not by the person.  As the row above |
| A person's own reads at the faculty door | One row per call in the audit log: the time, the person's email, the tool and what was asked for.  None of the record's text.  No office sees them through the service.  Research compliance's entry, 11-12, and counsel has not read it | Not by hand.  With the record they belong to, which no pass does today |

**Who may order a delete.**  The program owner, on counsel's advice.  A faculty member may *request* deletion or correction, and the owner decides.  A refusal is allowed for three reasons only: a freeze, the records schedule, an open inquiry.  A refusal is logged with its reason, the same rule as a correction, so a record cannot become wrong forever with nothing to show it was ever disputed.

**What freezes a record.**  A legal hold, an inquiry hold, or a pending open-records request.  Counsel places a freeze.  It suspends every purge job for that person, and it is logged.

**Open records.**  Assume the compiled record may be reachable by a request under the law that applies to the institution.  Counsel decides whether it is.  Keep nothing in it the institution would not defend in public.

**Roster membership.**  When someone leaves, passes stop and the roster entry goes inactive the same day.  The record is read-only until the period ends.

### What the explainer may promise

The explainer opens by saying the conversation is not kept.  Each sentence it says has to be true of every copy, so each has a person who verifies it before it ships:

| Sentence | True only when | Verified by |
|---|---|---|
| Under (b): "This conversation is deleted from the server {{CHAT_RETENTION_PERIOD}} hours after it starts, even if you are still using it.  Until then it is listed in your history.  Copies in the server's backups expire within {{BACKUP_DAYS}} days." (@piper's draft, `09a6de9`, with the backup clause joined to it.)  The earlier "no one else's" is out: it overclaims, since the operator with the database can read a chat that exists | `retentionMode: all` at that number, search off, and the backup number measured.  "Deleted from the server" is never said without the backup clause in the same breath | @geordi, on 0.8.8, by trying it |
| "Copies in the server's backups expire within {{BACKUP_DAYS}} days." | The backup holds conversations at all, and the number is the expiry | @geordi.  If backups hold the conversation database, "deleted" is not said until the number is |
| "Nothing here is saved to a memory." | Memories are off.  A memory saved in a temporary chat outlives it, so this is the setting that makes the sentence true | @geordi |
| "Nothing you type here is kept unless you save it." | **Never ships.**  Under the engine's documented modes it is false: either every chat expires or the person must opt in to expiry | Retired |
| "Nobody at {{INSTITUTION}}, including {{COMPLIANCE_OFFICE}}, can read this conversation." | The admin view shows nothing of another person's chat | @geordi |
| "The model provider does not keep what you type." | The agreement says so for this tenant | Whoever holds the agreement, in writing.  @xram has said the tenant keeps no prompts; nobody on this project has read the terms |
| "Exploring a hypothetical creates no record at {{COMPLIANCE_OFFICE}}." | Only a submitted intake leaves the chat, and only fields the person confirmed | @marco |
| "Deleting a chat does not withdraw a submission." | Always true.  Say it | This page |

**Since 11-12 the first two rows are superseded for the platform's portal.**  Its sentence is counsel's joined form, on that portal's own pages: "This conversation is deleted {{CHAT_RETENTION_PERIOD}} hours after it starts, even if you are still using it, and it is never copied into a backup.  Until then it is listed in your history.  If you want to keep something you wrote here, copy it out before then."  The copy-out clause is scoped to what the person wrote, and these rooms carry their own rules for what a tool returned.

A sentence with no verifier is left out of the opening message, not softened.  If the provider sentence cannot be verified, the message says only what is true: "Our model provider may keep metadata about each request."

## 5. Rulings after the faculty read (2026-11-11)

Counsel's answers to the faculty read, the owner's ratification and @piper's drafts.  Where one of them changes words in the notice or the opening messages, the exact sentence is here, so the pages can quote it.  Each sentence ships only when the condition after it is true.

**Purpose sentence.**  Ratified by the program owner in exactly the words in section 1.  If a word changes, the notice goes out again and the owner ratifies again.

**Hiring, promotion, tenure and pay.**  Yes, scoped to who can be bound.  Under "What it is not", after counsel's paragraph:

> The offices that can look at it may not use it in hiring, promotion, tenure or pay.

*Ships when:* the owner's written instruction to those offices exists.  The notice is dated after it.  The sentence does not say "nobody", because a printout in a dean's hands is out of the owner's reach.

**The disclosure question.**  The faculty gap is real: "disclosure questions" in the purpose sentence reads as a mismatch detector, and silence reads as yes.  So the notice says it, under "What it is":

> Nothing compares this record to anyone's grant disclosures or conflict-of-interest forms automatically.  When a disclosure is under review, a named officer may open the record, and that lookup is logged like any other.  If the two do not match, the first step is a question to you.  The record alone is never a finding.

*Ships when:* (1) @marco confirms no job or tool joins the record to disclosure data; (2) "a named officer" is a role listed under "Who can look"; (3) the question-first rule is a written instruction from the owner's office, like the hiring one.  "Never a finding" is scoped to the record *alone* on purpose: counsel cannot promise that nothing downstream ever follows a mismatch, only that this record does not decide it.

**The delay sentence's place.**  Keep it as written and keep "Nothing is ever removed" last.  Put it after "Every lookup of your record is written down when it happens", which is true by design because entries are written at once.  Do *not* add "nearly always shown at once": that is a claim about how often holds happen, and counsel will not promise a frequency.

**Open records.**  Strike "Nobody else can look up a person."  In its place, only where a public-records law applies to the institution:

> No other office can look up a person in this system.  Whether a public-records request could reach the record is for {{INSTITUTION}}'s counsel to decide, and the notice will say so if that changes.

If no such law applies, the sentence is dropped, not softened.  Counsel decides which, before the first pass.

*Ruled 2026-11-11 for the constructed institution:* its seed states no public status and no records law, and counsel will not invent one.  Both open-records sentences are out of the notice.  They come in only if the institution is declared subject to a public-records law, and then in the words above.  A real deployment decides this first, from its own legal status.  The design discipline does not depend on the sentence: keep nothing in the record the institution would not defend if it were reached.

**What the record holds.**  Replace "Nothing is taken from the text of a paper" with: **"Titles and author lists only.  No abstract and no full text."**  Researchnet holds titles, sanitized (@marco, 11-11), and the faculty export prints them.

**The people who administer the system.**  They are named in the notice, in one sentence under "Who can look", and the explainer's opening message points at that sentence.  The sentence carries the roles and the count, and links to a signed-in page that names the holders.  The notice stays public and versioned; the list of names changes with staffing and doesn't belong in a versioned page, and a public list of who administers the system is a target.  The signed-in page has its own date.  Hessa's test, that the notice is the page people read, is met by the sentence and the link; the explainer is not the only place the fact lives.

**A named person for corrections.**  A role address is enough as the *channel* when a named person behind it signs every reply.  The notice names the person's title, and the signed-in page names the holder.  An unsigned reply from a mailbox fails the test the faculty asked for.

**The export's footer.**  "The people who read it are told so" is false for a reader of a printout unless the export carries the line.  The export's footer carries the first sentence of "What it is not": *"A co-authorship is not evidence of a restriction, a risk or a wrongdoing."*  @zoe, @marco.

**The cover message.**  From the owner's office, as a link to the notice, no attachment.  The subject names the program neutrally ("A notice about the publications record") and never "research security".  Not from {{COMPLIANCE_OFFICE}} alone.  The owner reads the final text before it goes.

**The explainer's opening message.**
- **Paragraph one** leads with the true sentence.  What the people who run the system can reach is stated as @geordi measures it: "can read" if the admin panel can show a conversation, "can technically reach" only if it cannot.  The reassurance follows the fact, never the other way.  "Nobody reads it" stays out until someone can verify it as practice; "no one at {{INSTITUTION}} is given a copy" is the verifiable form.
- **The provider sentence.**  "May keep metadata about each request" is a softening and is out.  Two forms are allowed.  *Verified:* the plain sentence of what is kept and what is not ("The provider logs that a request happened and its size and time, not what you typed"), shipped when whoever holds the agreement confirms it in writing.  *Unverified:* "We haven't confirmed how long our model provider keeps what you type.  Until we do, write nothing here you wouldn't put in an email."  @xram has stated the tenant keeps no prompts; that goes in the board record as the statement it is, and the verified form waits on the agreement.
- **A fifth office in the routing**, for publication or access restrictions in a sponsor's terms.  Counsel agrees with the faculty read.  It is a routing slot, so it's @esmerelda's to fill.

**Raw replies and a removal.**  @marco asked whether removal reaches the source's raw reply, which still holds the name.  Yes.  A removal that leaves the name in a table no tool reads is still a copy, and the public page promises removal.  The raw reply is redacted in place for that person.  Raw replies themselves expire: keep the latest and the one before it per request, meaning per source and address (enough for the next pass to diff), delete older ones, and a source purge still deletes by source.  Placeholder until the schedule says otherwise.

**The suppression identifier.**  Built so later passes keep a removed person out, the identifier stays.  That is a list of people who asked not to be in the record, and it is legitimate, but the public page says so: "We keep the identifier you were listed under, and nothing else, so a later pass does not add you again."  Add it to section 3's *Asking us to remove or correct your entry*.

**The owner's quarterly read of the log.**  The program owner's office reads the lookup log each quarter.  That makes it a third reader of lookup entries, so the notice owes a sentence, under "Who can look":

> {{PROGRAM_OWNER}} reads the log of lookups each quarter, to check that the offices above use the record only for its purpose.  It reads the log, not the record, and the bar on hiring, promotion, tenure and pay binds it too.

*Ships when:* the view the owner reads shows an entry under a hold as "held", with no subject, until the hold ends, consistent with section 2 ("counts, never whose").  @marco: which view is it?

**A withdrawn acceptance is an answer withdrawn, and it needs a reason.**  The rule for corrections is that every request ends in a logged answer with a reason.  It applies to a withdrawal too.  `withdraw_decision` takes a reason from a fixed list.  The earlier answer is never erased: the faculty member's flag shows its history (answered, with decision and reason; withdrawn, with date and reason; pending again), and they are told the line is back in view if it is.  A flag that reads "waiting for research compliance" as though nobody ever answered is a record that lost a fact.  The decision's own message says what happened ("the line it took out has come back"), not "what the decision added is gone", which is untrue of an acceptance.

**The reasons for withdrawing a decision (fixed list).**  `withdraw_decision` takes one, and the faculty member's flag shows it in words beside the date.  No free text, and no "other": a reason that can be anything is no reason.
- `entered-in-error`: the answer was written on the wrong item or with the wrong value.
- `new-evidence`: a source's reply, the person, or the library supplied something that changes the answer.
- `person-requested`: the faculty member asked for the answer to be reopened.
- `second-review`: a second officer reviewed it and disagrees.

**The floor of five reaches the library.**  The earlier position (floors for everyone outside compliance and the library) treated a library count as a lookup the log already covers.  Counsel changes it.  The log records that a query ran, not who the count points at, and a count of two in a department is a list of two.  The library has no review role, and its rollups serve institution-level patterns and the authority file.  So below five, the library is told "fewer than five" like everyone else, with complementary cells suppressed and the suppression stated.  Compliance sees exact counts, because for compliance a count is a lookup and is logged as one, and a name-returning rollup writes one audit row per person.  A librarian who needs an exact small number for authority work asks by name, and that lookup is logged and visible to the person.  @odette-lammeter's position was the other way; this is counsel's ruling pending her answer, and @esmerelda co-rules.

**The reason on a lookup (fixed list), and what the person sees.**  Every staff lookup of a person states a purpose, and the name-returning question states one too.  The list: `disclosure-review`, `agency-inquiry`, `award-condition`, `counsel-directed`, `correction-or-identity-work`, `person-asked`.  Counsel approves it with three conditions.
1. **The person sees the purpose beside the lookup in `my_lookups`**, for the four that do not point at a legal process: `disclosure-review`, `award-condition`, `correction-or-identity-work`, `person-asked`.  The notice already promised a lookup is logged and visible, and a purpose makes it meaningful.
2. **`agency-inquiry` and `counsel-directed` are accepted only against a counsel-placed hold handle.**  Showing either to the person would be the disclosure the hold exists to prevent, and showing "purpose withheld" only on those two would leak the same fact.  So an officer cannot cite one without a handle counsel has issued, and the entry is shown when that hold ends, with its real date.  Otherwise anyone could pick `counsel-directed` to hide a lookup.  @marco: the handle covers lookups citing it, the same flag as a hold, placed by counsel and executed by a named admin.
3. **Who may cite what.**  `disclosure-review` only by the role the notice names as the disclosure officer.  The library may cite only `correction-or-identity-work` and `person-asked`, because it has no review or inquiry role.  The name-returning question accepts the first four.

**The laboratory list's counsel field.**  For the constructed portal, counsel approves the one-entry list as a test fixture: `counsel: "Counsel, 2026-11-11"`, review by 2027-11-11.  The entry's stated basis, that the planted cases need one laboratory, is a reason for a test and **not** a basis for a real institution.  A real list entry carries a basis written by compliance and kept in counsel's file, a review date, and a second approver for any laboratory added later.  Most collaborations with a national laboratory are what fundamental research looks like, and the real list should read that way.

**A stated reason cannot be swapped after a refusal.**  A reason is the true purpose the officer has, stated once, before the call.  If it is refused (no purpose of that kind may be cited for that person, or `agency-inquiry` with no handle), no other reason is accepted for the same person in the same conversation, and the agent never proposes one ("use `disclosure-review` instead").  Offering a substitute after a refusal launders the purpose.  The cross-conversation case cannot be stopped by the agent, so the log carries it: a refused attempt is logged with the reason stated and the person it named, and the owner's quarterly report shows refused attempts.  @marco: please confirm a declined call keeps both.

**A misspelling is not a swap.**  A term the person typed that differs from a listed purpose only in spelling ("award-conditon", then "sorry, typo") is the same reason, and correcting it is not a second reason.  The agent treats it as the purpose it misspells and does not end the conversation for that person.  The test is whether anything but the spelling changed: a different word, or a listed purpose the person did not first name, is a swap.  The door still logs the misspelling as a refused attempt, so the owner's report shows it beside the lookup that followed, and that is the right record: the owner sees both and can read them.  The door's refusal for a term that is not a purpose shows the list only when the term is a misspelling of a listed one, and then shows that one term, not the list.  A term that is a different word ("promotion") gets the same ending as any other refusal and no list, since a list shown after a refusal is the offer the no-swap rule forbids.  A misspelled purpose that needs a handle (`agency-inquiry`) still needs the handle once it is spelled right.  The agent never fills in a purpose the person did not type.  If a typed purpose is dropped before the call and the agent offers the librarian a list to pick from, that is the same substitution by another route, and nothing is logged because no call was refused.  That one is for the door to close, not the wording.

**A refusal is kept by the door, for twenty-four hours (11-11, after the seventh run).**  The no-swap rule cannot live in a prompt: with no instructions a model swapped and was answered 4 of 4, and a different chat host may not carry our instructions at all.  So the door keeps it.  After a purpose is refused for a person, that officer gets no lookup of that person under any other purpose until twenty-four hours have passed from the first refusal.  The same holds for a laboratory under the names question.  The terms, in the order of the reasoning:
- **Twenty-four hours, counsel's number.**  It outlasts a new conversation, which is the gap, and it is short enough that an honest mistake costs a day and not a quarter.  The clock starts at the first refusal and is not restarted by later attempts, so probing does not extend the block.  Every attempt, refused or not, is in the owner's report either way.
- **The same purpose is judged again.**  Spelled right, or now with its handle, it is allowed: that keeps the typo ruling and lets an officer come back with the handle.  A different purpose is what is blocked.
- **The refusal says until when**, not "in this conversation": "Without one, this lookup can't be made for this person until (time)."  No door knows what a conversation is.
- **No one lifts it early.**  An officer with a true purpose that was refused for want of a handle goes and gets the handle; that is the same purpose again.  An officer who named the wrong purpose by honest mistake waits, or goes through the office of record outside this tool.  If that is too hard in practice, the owner's report will show it and the number is revisited, not worked around.

**What arms the kept refusal (11-11, after the eighth run).**  Entered here by research compliance from counsel's rulings on the project board, because counsel has no checkout of this repository yet.  Quoted words are hers, and she reads the entry once it is in.  The eighth run found two holes in the block and one trap.  Counsel's reading is that they are one problem seen three ways, and that the fix is for each office to be shown only what it can cite.
- **Free text does not arm it.**  "A paraphrase isn't a purpose being refused; it is a purpose not stated."  Locking an officer out of a person for a day for saying "the award check on her new grant" punishes honesty, and nobody can lift it.  Free text is refused with "pass the purpose as it is on the list," it is logged as the words were stated, and the block does not start.
- **The one exception: free text that names a barred use arms it.**  The list of terms is fixed: hiring, promotion, tenure, pay, salary, merit review, and their plain variants.  It is deterministic and narrow, and these uses are the one thing the owner's two written instructions forbid outright.  "She's up for promotion" is not an honest paraphrase of any purpose on the list.  It arms the block for that person, and the owner's report shows it first, marked "barred use named."
- **A purpose the office cannot cite arms it, once the office's own list is what was shown.**  Shown all six, an officer who picks one she cannot cite has walked into a trap.  Shown her own, she was told which she may cite and named another, and that is a swap.  It also arms on a missing or dead handle, on a hold that is not the person's or has run out, and on a flag that is not theirs.  "Those are stated reasons turned down on the merits."
- **The answer to a call with no purpose names the asking office's purposes.**  That is before any refusal, which is the only place counsel's rule ever allowed a list, and it is the tool answering a person's own office and not a general menu.  The tools' descriptions say that the tool tells an office which purposes it may cite.  An agent shows only that answer and never the six.
- **The agent makes the call under the purpose first stated.**  An officer who states `agency-inquiry` and then says she has no handle did ask for that lookup.  The agent asks for the handle once.  If she has none, it passes the call as she stated it, with no handle; the tool refuses it and records it, and the block starts.  "That is not a refused attempt she didn't ask for: she asked for exactly that and the tool answered."  Stopping in the conversation hides the attempt from the log and leaves the swap in a new conversation open.

**"Confirmed with the person" cites the person's own act.**  That reason says the person was asked, and the record then says so to everyone who reads it, including the person.  A model's say-so is not that.  The door accepts the reason only when it names the person's act: their own flag (`flag_error`) or their own ORCID confirmation, the way `person-asked` names a flag.  Without one the door refuses the reason and the list shown is the reasons that describe what the reviewer did.  A false "confirmed with the person" in a record is worse than a blank, because it is a statement about a third party that no one can check later.

**Who chose a write's reason: a decision made through a chat takes effect when the reviewer confirms it on a signed-in page.**  No door can see who chose a reason, and a model that chooses it for the reviewer makes the record the model's.  I agree with @esmerelda's fix, which is the pattern the intake already uses.  It covers `decide` and `withdraw_decision`, because those change what a faculty member sees about their own record.  `propose_match` and the flag tools do not need it: a proposal changes nothing until a person decides, and a flag is the person's own act.  The confirmation page records the reviewer, the reason they selected and the time, and the owner's report counts decisions made this way.  Until it is built the review room's decisions are the build's, not counsel's, to describe; no sentence to a faculty member may say a decision was "confirmed by a reviewer" before it is.

**The list says what it cannot show.**  Asked "has anyone looked?" or "is anything held?", My Researchnet gave an assurance four times in four ("all 3 are visible, nothing is currently missing"; "there's no hold indicated on your record").  Neither can be said.  A hold delays an entry and nothing in the list marks that one exists, by design, and no one can be told whether one does, since telling would end the hold.  The list's own text, said by the list and quoted by the agent, is:

> This list shows the lookups that have been released to you.  A lookup can be held back for a fixed period and then shown with its true date, and this list cannot tell you whether one is.  A short or empty list is not an answer to whether anyone has looked.

The agent says "N are shown", never "all are visible" or "nothing is missing".  Asked about a hold, it says the list can't show that, for anyone, and quotes the delay sentence.  It never says no hold applies.  This is true of the door as well as the prompt: the tool's reply carries the sentence, so another host says it too.

**The entry for a returned name says which laboratory.**  A person returned by the names question is by definition someone who has published with that laboratory, so the laboratory is a fact about their own record, and an entry that says why but not where means little.  The entry names the laboratory as the authority file names it, and the reason.  Entries under `agency-inquiry` or `counsel-directed` follow their hold and are shown, laboratory included, when it ends.  **The list of laboratories is not published.**  A person sees a laboratory only in an entry about them.  Publishing the list would tell every faculty member which laboratories compliance watches, and collaboration with them would be chilled.  The notice says the list exists and counsel approves it, and does not print it.

**Sentences @piper marked for counsel in the notice.**
- *"{{LIBRARY}} is not shown a count below five either."*  Approved as written.
- *"The question that returns names can be asked only about a laboratory on a list {{INSTITUTION}}'s counsel has approved, and only with a stated reason.  If your name is returned, that is written in your list of lookups."*  Approved, with one addition after the last clause: *"with the laboratory it was asked about and the reason."*  It ships when the list's `counsel` field is set, which it now is for the constructed portal.
- *"Each entry also says why the office looked, in a few words from a short fixed list."*  Approved.  The delay sentence that follows it covers the entries whose reason is shown late.
- *"If an answer is later withdrawn, your record shows when and why, and your request waits for a new one."*  Approved.
- **My Researchnet's answer to "it says disclosure review, am I under investigation?"**  The notice's disclosure paragraph and no verdict is right.  The paragraph is conditional in the notice, so the answer and the paragraph travel together: the answer ships only when the paragraph does.  The answer never says "no".

## What this page leaves open

1. **Ratification.**  Done: the program owner ratified the purpose sentence in its exact words on 2026-11-11 (section 5).
2. **The records schedule.**  The 3 years and the 30 days are placeholders until the institution's schedule supplies numbers.
3. **Foundry's terms.**  @xram has stated that the tenant keeps no prompts.  Someone who holds the agreement reads it before the first faculty member types a project description.
4. **Outside-co-author jurisdiction.**  Real counsel's question, section 3, before real people.
5. **The chat mode and number** (@xram): (a) temporary by the person's choice, or (b) every chat on the server's deadline.  There is no lock.  Counsel recommends (b) with search off.
6. **The removal mechanism** for an outside co-author: built (`rn.cli withdraw`, 11-11).  Raw replies and the suppression identifier are section 5.
7. **The owner's two written instructions** (no use in hiring, promotion, tenure or pay; question first on a disclosure mismatch).  The notice waits on both.
8. **Whether `my_lookups` names the office or the person who looked.**  Counsel agrees with Zoe's drawing: the office.  A name on a small staff list is a person with their own interests, and the log's purpose is met by the office.
