"""The review door's work: the queue, decisions, proposals, reviews, and
passes asked for from the chat.

This door sees no source text (researchnet-spec.md, "Two doors for staff").
What it shows is identifiers, years, counts, fixed choices, DOI links,
institution names from the authority file, and person names that passed
the chamber's character check and tripwire.  A paper title or an
affiliation string as printed never appears here; the reviewer opens the
link and reads it outside any model.  tests/test_review.py checks every
answer against every title and affiliation string the libraries serve.

A decision is an item ID, a choice and a reason from a fixed list
(db.DECISIONS), never prose.  It is one more claim with source = staff; it
never overwrites a source row, and withdrawing it restores exactly what was
there.  There is no separate confirm step on the server: `decide` writes on
the call, and `withdraw_decision` is the undo.  The agent's instructions say
the decision back to the person before calling it.

A librarian may propose an identity match; compliance confirms; the
proposer can never be the one who confirms (docs/staff-portal.md,
departure 6).
"""

import json

from . import db as D
from . import authority, exclusions, retention
from .read import NotFound, SOURCE_NAME, _age, _footer, _link, find_roster

PREFIX = {"identity": "I", "conflict": "C", "quarantine": "Q", "institution": "K", "correction": "F",
          "roster": "R"}
KIND = {v: k for k, v in PREFIX.items()}
TABLE = {"identity": "identity_candidate", "conflict": "conflict", "quarantine": "quarantine",
         "institution": "institution_check", "correction": "correction", "roster": "roster_candidate"}
DONE = {("identity", "confirm"): "confirmed", ("identity", "reject"): "rejected",
        ("conflict", "resolve"): "resolved",
        ("quarantine", "release"): "released", ("quarantine", "keep"): "kept",
        ("institution", "accept"): "accepted", ("institution", "reject"): "rejected",
        ("correction", "accept"): "accepted", ("correction", "refuse"): "refused",
        ("roster", "reject"): "rejected"}
WITHDRAWN_NAME = "(withdrawn at the author's request)"


class Declined(NotFound):
    """The tool's answer is no, for a reason the person can act on.  Logged
    as declined, never as refused: the caller was allowed in."""


def parse_item(item: str) -> tuple[str, int]:
    s = (item or "").strip().upper()
    if len(s) < 2 or s[0] not in KIND or not s[1:].isdigit():
        raise Declined(f"'{item}' isn't an item ID.  An item ID is a letter and a number, as review_queue "
                       "lists it: I for identity, C for a conflict, Q for a quarantined record, K for an "
                       "institution check, F for a faculty member's correction, R for a roster candidate.")
    return KIND[s[0]], int(s[1:])


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _current_pass(db) -> int:
    return db.execute("SELECT coalesce(max(id), 0) FROM pass").fetchone()[0]


def _who(db, pid: int | None) -> str:
    if pid is None:
        return "the paper"
    r = db.execute("SELECT p.display_name, p.kind, p.withdrawn_at, e.email FROM person p "
                   "LEFT JOIN roster_entry e ON e.person_id=p.id WHERE p.id=?", (pid,)).fetchone()
    if r is None:
        return f"person {pid}"
    if r["withdrawn_at"]:
        return WITHDRAWN_NAME
    return f"{r['display_name']} ({r['email']})" if r["kind"] == "roster" else f"co-author {r['display_name']}"


def _inst(db, iid: str | None) -> str:
    if not iid:
        return "no institution"
    r = db.execute("SELECT name, country FROM institution WHERE id=?", (iid,)).fetchone()
    return f"{r['name']} ({r['country']})" if r else f"institution {iid}"


def _work(db, work_id: int, link_base: str) -> str:
    w = db.execute("SELECT doi, year FROM work WHERE id=?", (work_id,)).fetchone()
    if w is None:
        return "a paper no longer on file"
    if w["doi"]:
        link = _link(link_base, w["doi"])
    else:
        s = db.execute("SELECT source, source_record_id FROM work_source WHERE work_id=? ORDER BY source "
                       "LIMIT 1", (work_id,)).fetchone()
        link = _link(link_base, None, s["source"], s["source_record_id"]) if s else f"paper {work_id}"
    return f"{link} ({w['year'] or 'no year'})"


# ---- the queue ----------------------------------------------------------------------

def _identity_lines(db) -> list[str]:
    out = []
    for c in db.execute("SELECT * FROM identity_candidate WHERE status='open' ORDER BY person_id, id"):
        ev = json.loads(c["evidence"])
        insts = ", ".join(_inst(db, i) for i in ev.get("institutions_on_profile") or []) or "none listed"
        props = db.execute("SELECT role, reason FROM identity_proposal WHERE candidate_id=? AND status='open'",
                           (c["id"],)).fetchall()
        prop = ("; ".join(f"proposed by {p['role']} ({p['reason']})" for p in props)
                if props else "no proposal")
        out.append(
            f"- **I{c['id']}** identity.  Roster member: {_who(db, c['person_id'])}.  Candidate: "
            f"{SOURCE_NAME[c['source']]} author {c['source_author_id']}, held as {c['name']}.  "
            f"ORCID on the record: {'yes' if c['orcid'] else 'no'}.  Claimed by its author: "
            f"{'yes' if ev.get('claimed_by_author') else 'no'}.  Institutions on the record: {insts}.  "
            f"{_cap(prop)}.")
    return out


def _conflict_lines(db, link_base) -> list[str]:
    out = []
    for c in db.execute("SELECT * FROM conflict WHERE status='open' ORDER BY id"):
        if c["kind"] == "work-year":
            years = json.loads(c["claims"])
            sides = "the libraries give the years " + " and ".join(str(y) for y in years)
        else:
            parts = []
            for r in db.execute(
                    f"SELECT source, evidence_kind, institution_id FROM claim_work_affiliation WHERE id IN "
                    f"({','.join('?' * len(json.loads(c['claims'])))}) ORDER BY source",
                    tuple(json.loads(c["claims"]))):
                parts.append(f"the {SOURCE_NAME[r['source']]} [{r['evidence_kind']}] says "
                             f"{_inst(db, r['institution_id'])}")
            sides = "; ".join(parts)
        note = f"  Computed note: {c['hint']}" if c["hint"] else ""
        out.append(f"- **C{c['id']}** conflict ({c['kind']}).  {_cap(_who(db, c['person_id']))} on "
                   f"{_work(db, c['work_id'], link_base)}: {sides}.{note}")
    return out


def _quarantine_lines(db, link_base) -> list[str]:
    out = []
    for q in db.execute("SELECT * FROM quarantine WHERE status='open' ORDER BY id"):
        where = (_work(db, q["work_id"], link_base) if q["work_id"] else
                 _link(link_base, None, q["source"], q["source_record_id"]))
        out.append(f"- **Q{q['id']}** quarantined record ({q['reason']}).  The {SOURCE_NAME[q['source']]}'s "
                   f"record {q['source_record_id']}: {where}.  Read it at the link.")
    return out


def _institution_lines(db, link_base) -> list[str]:
    out = []
    for k in db.execute(
            "SELECT k.id, c.work_id, c.person_id, c.source, c.institution_id, c.raw_string "
            "FROM institution_check k JOIN claim_work_affiliation c ON c.id=k.claim_id "
            "WHERE k.status='open' ORDER BY k.id"):
        head = (f"- **K{k['id']}** institution check.  On {_work(db, k['work_id'], link_base)}, the "
                f"{SOURCE_NAME[k['source']]} resolved {_who(db, k['person_id'])}'s affiliation to "
                f"{_inst(db, k['institution_id'])}")
        near = authority.diacritics_only(db, k["raw_string"])
        if near:
            # The library's ruling on L24: a form without its diacritics
            # matches nothing until the library lists it.  The printed string
            # is source text, so it is described by the listed form, never quoted.
            out.append(f"{head}.  The affiliation as printed differs only by diacritics from \"{near[1]}\", "
                       f"a listed form of {_inst(db, near[0])}: it is that form with its diacritics taken off, "
                       "case and punctuation aside.  A form that differs "
                       "by diacritics matches nothing until the library lists it as a variant.  Accepting "
                       "settles this paper only; listing the form is the library's, in the authority file.")
        else:
            out.append(f"{head}, and the affiliation as printed matches neither that institution's name nor "
                       "any listed variant.  Read the affiliation at the link.")
    return out


def target_line(db, kind: str | None, ref: dict, link_base: str, short: bool = False) -> str:
    """What a flagged line pointed at, in chamber-clean words: identifiers,
    authority names, checked person names and links.  Shared with the
    faculty door, which says the same thing back to the person."""
    if kind == "identity":
        return (f"the {ref['scheme']} identifier {ref['value']} from the "
                f"{SOURCE_NAME.get(ref['source'], ref['source'])}")
    if kind == "affiliation":
        years = f"{ref.get('start') or '?'} to {ref.get('end') or 'now'}"
        return f"the affiliation {_inst(db, ref['institution_id'])}, {years}"
    if kind == "coauthor":
        inst = _inst(db, ref["institution_id"]) if ref.get("institution_id") else "no resolved institution"
        if short:
            n, w = len(ref["people"]), len(ref["works"])
            return (f"the co-authors at {inst}, {n} entr{'y' if n == 1 else 'ies'} on {w} "
                    f"paper{'s' * (w != 1)}")
        names = ", ".join(_who(db, p) for p in ref["people"])
        works = "; ".join(_work(db, w, link_base) for w in ref["works"])
        return f"the co-authors at {inst} ({names}) on {works}"
    if kind == "paper":
        return f"the paper {_work(db, ref['work_id'], link_base)}"
    return f"a paper missing from the record, {_link(link_base, ref['doi'])}"


def correction_effect(db, row, applied: bool, decision: str, link_base: str) -> str:
    """What deciding a correction did to the record, said on the decision
    itself: an acceptance takes lines out of every reader's view, and the
    officer should hear which."""
    who = _who(db, row["person_id"])
    if decision != "accept":
        return f"  Nothing in the record of {who} changed."
    ref = json.loads(row["ref"])
    if not applied:
        why = ("a paper is added only when a library lists it, so take it up with the library"
               if row["target_kind"] is None else
               "which ORCID is theirs is settled on the roster or by a staff decision")
        return f"  Accepted, not yet applied: nothing in the record of {who} changed, because {why}."
    what = target_line(db, row["target_kind"], ref, link_base, short=True)
    if row["target_kind"] == "identity":
        n = db.execute("SELECT count(DISTINCT work_id) FROM claim_authorship WHERE person_id=? AND via=? "
                       "AND source=?", (row["person_id"], str(ref["value"]), ref["source"])).fetchone()[0]
        what += f", and the {n} paper{'s' * (n != 1)} filed under it"
    return (f"  Applied: {what} left the record of {who} in every view (their own, person_summary and "
            "collaborators).  The sources' claims are untouched.")


def _correction_lines(db, link_base) -> list[str]:
    out = []
    for f in db.execute("SELECT * FROM correction WHERE status='open' ORDER BY id"):
        what = target_line(db, f["target_kind"], json.loads(f["ref"]), link_base)
        out.append(f"- **F{f['id']}** correction from {_who(db, f['person_id'])}, on line "
                   f"{f['handle'] or '(none)'} of their record: {f['reason']}.  It points at {what}.  "
                   f"Flagged {f['at'][:10]}.")
    return out


DECIDED_ROWS = 25

_SUBJECT = {"identity": "SELECT person_id FROM identity_candidate WHERE id=?",
            "conflict": "SELECT person_id FROM conflict WHERE id=?",
            "correction": "SELECT person_id FROM correction WHERE id=?",
            "roster": "SELECT person_id FROM roster_candidate WHERE id=?",
            "institution": "SELECT c.person_id FROM institution_check k JOIN claim_work_affiliation c "
                           "ON c.id=k.claim_id WHERE k.id=?"}


def _decided(db) -> list[str]:
    """The decisions in force, newest first, so any of them can be withdrawn
    without someone having kept its ID (counsel and @piper, 11-11)."""
    rows = db.execute("SELECT * FROM decision WHERE withdrawn_at IS NULL ORDER BY id DESC").fetchall()
    out = [f"**Decisions in force: {len(rows)}**, newest first.  withdraw_decision with a decision's ID "
           "undoes it and reopens its item."]
    for d in rows[:DECIDED_ROWS]:
        q = _SUBJECT.get(d["item_kind"])
        r = db.execute(q, (d["item_id"],)).fetchone() if q else None
        about = f" · about {_who(db, r[0])}" if r and r[0] else ""
        out.append(f"- **D{d['id']}** {PREFIX[d['item_kind']]}{d['item_id']} "
                   f"{DONE.get((d['item_kind'], d['decision']), d['decision'])} ({d['reason']}){about} · "
                   f"by {d['decided_by']} on {d['at'][:10]}" + (f" · {d['note']}" if d["note"] else ""))
    if len(rows) > DECIDED_ROWS:
        out.append(f"- and {len(rows) - DECIDED_ROWS} older.  person_summary lists a person's accepted "
                   "corrections with their decisions.")
    if not rows:
        out.append("- None.")
    return out


def queue(db, kind: str = "", role: str = "compliance", link_base: str = "",
          constructed: bool = False) -> tuple[str, None]:
    from . import additions
    want = (kind or "").strip().lower()
    groups = [("identity", "Identity candidates", lambda: _identity_lines(db)),
              ("conflict", "Conflicts", lambda: _conflict_lines(db, link_base)),
              ("quarantine", "Quarantined records", lambda: _quarantine_lines(db, link_base)),
              ("institution", "Institution checks", lambda: _institution_lines(db, link_base)),
              ("correction", "Corrections from faculty", lambda: _correction_lines(db, link_base)),
              ("roster", "Roster candidates", lambda: additions.candidate_lines(db, link_base))]
    if role != "compliance":
        # The library proposes identity matches; compliance's other work in
        # progress isn't its to see (researchnet-spec.md, "Who may use it").
        groups = groups[:1]
    if want == "decided" and role == "compliance":
        return "\n".join(_decided(db) + ["", _age(db)] + _footer(constructed)), None
    if want and want not in {g[0] for g in groups}:
        raise Declined(f"'{kind}' isn't a queue I can show you.  Ask for "
                       + ", ".join(g[0] for g in groups)
                       + (", decided (the decisions in force)" if role == "compliance" else "")
                       + ", or leave it empty for everything.")
    out, counts = [], []
    for key, title, lines in groups:
        if want and key != want:
            continue
        rows = lines()
        counts.append(f"{len(rows)} {title.lower()}")
        out += [f"**{title}: {len(rows)}**", *rows, ""]
    can = ("You are in research compliance: you can decide any item here by its ID, and withdraw a decision "
           "(ask for the decided queue to see the ones in force).  A roster candidate is added with add_people, "
           "which takes its ID and their email."
           if role == "compliance" else
           "You are in the library: you can propose a match on an identity candidate, or take your proposal "
           "back.  Research compliance decides; you can't.")
    head = ("The review queue: " + ", ".join(counts) + ".  Papers are links; open one to read its title "
            "and affiliations.  " + can)
    return "\n".join([head, "", *out, _age(db)] + _footer(constructed)), None


# ---- decisions -------------------------------------------------------------------------

def _options(kind: str) -> str:
    return "; ".join(f"{d}: {', '.join(rs)}" for d, rs in D.DECISIONS[kind].items())


PERSON = "confirmed-with-the-person"


def _orcid(v) -> str:
    s = str(v or "").strip().upper()
    for pre in ("HTTPS://ORCID.ORG/", "HTTP://ORCID.ORG/", "ORCID.ORG/"):
        s = s.removeprefix(pre)
    return s


def persons_act(db, pid: int, candidate_orcid, reason: str, cites: str) -> str | None:
    """What a reason cites.  `confirmed-with-the-person` cites the person's own
    act, or the door refuses it (counsel, 737cf0f): a false one in the record
    is a statement about a third party nobody can check later.  The act is one
    of their flags, by its handle, or `orcid` when they supplied their ORCID
    themselves and it is this candidate's."""
    c = (cites or "").strip()
    if reason != PERSON:
        if c:
            raise Declined(f"{reason} cites nothing.  Only {PERSON} names the person's own act.")
        return None
    if not c:
        raise Declined(f"{PERSON} cites the person's own act: one of their flags, by its handle, or orcid if they "
                       "supplied their ORCID themselves and it is this candidate's.  Without one, this reason "
                       "can't be recorded.  Another reason from the list is the evidence you have, or nothing.")
    if c.lower() == "orcid":
        mine = db.execute("SELECT orcid FROM orcid_offer WHERE person_id=? AND status!='replaced'", (pid,)).fetchall()
        if candidate_orcid and any(_orcid(r["orcid"]) == _orcid(candidate_orcid) for r in mine):
            return "orcid"
        raise Declined("The person hasn't supplied this candidate's ORCID themselves, so orcid can't be cited.")
    s = c.upper().lstrip("F")
    f = (db.execute("SELECT id FROM correction WHERE id=? AND person_id=?", (int(s), pid)).fetchone()
         if s.isdigit() else None)
    if f is None:
        raise Declined(f"{c} isn't one of this person's flags, so it can't be cited.")
    return f"F{f['id']}"


def decide(db, actor: str, role: str, item: str, decision: str, reason: str,
           link_base: str = "", cites: str = "") -> tuple[str, int | None]:
    if role != "compliance":
        raise Declined("Decisions are research compliance's.  A librarian can propose an identity "
                       "match with propose_match.")
    decision, reason = (decision or "").strip().lower(), (reason or "").strip().lower()
    if not decision and not reason:
        # Asking for the lists, which the tool's description invites.  An
        # answer, so the log doesn't show a refusal before every decision.
        if not (item or "").strip():
            return "The decisions and their reasons, by kind of item:\n" + "\n".join(
                f"- {PREFIX[k]} ({k}): {_options(k)}" for k in D.DECISIONS), None
        kind, iid = parse_item(item)
        return f"For {item.strip().upper()} the decisions and their reasons are: {_options(kind)}.", None
    kind, iid = parse_item(item)
    row = db.execute(f"SELECT * FROM {TABLE[kind]} WHERE id=?", (iid,)).fetchone()
    if row is None:
        raise Declined(f"There is no item {item.upper()}.  review_queue lists the open ones.")
    if row["status"] != "open":
        raise Declined(f"{item.upper()} is already {row['status']}.  To change that, withdraw the decision "
                       "that settled it.")
    if kind == "roster" and decision == "add":
        raise Declined(f"Adding {item.upper()} takes their email, so it goes through add_people with candidate "
                       f"{item.upper()}.  decide only turns a roster candidate away: {_options(kind)}.")
    if decision not in D.DECISIONS[kind] or reason not in D.DECISIONS[kind][decision]:
        raise Declined(f"For {item.upper()} the decisions and their reasons are: {_options(kind)}.")
    subject, act = None, None
    if kind == "identity":
        subject = row["person_id"]
        act = persons_act(db, row["person_id"], row["orcid"], reason, cites)
        mine = db.execute("SELECT 1 FROM identity_proposal WHERE candidate_id=? AND status='open' "
                          "AND proposed_by=?", (iid, actor)).fetchone()
        if mine and decision == "confirm":
            raise Declined(f"You proposed {item.upper()}, so someone else in research compliance has to "
                           "confirm it.  The proposer is never the confirmer.")
    elif kind in ("conflict", "correction", "roster"):
        subject = row["person_id"]
    if kind != "identity" and (cites or "").strip():
        raise Declined(f"{reason} cites nothing.  Only {PERSON} names the person's own act.")
    did = db.execute("INSERT INTO decision (item_kind, item_id, decision, reason, decided_by, role, at, cites) "
                     "VALUES (?,?,?,?,?,?,?,?)", (kind, iid, decision, reason, actor, role, D.now(), act)).lastrowid
    p = _current_pass(db)
    if kind == "identity" and decision == "confirm":
        scheme = "campus" if row["source"] == "campus" else "consortium-cluster"
        pairs = [(scheme, row["source_author_id"])] + ([("orcid", row["orcid"])] if row["orcid"] else [])
        for sch, val in pairs:
            db.execute("INSERT INTO claim_identifier (person_id, scheme, value, source, evidence_kind, "
                       "decision_id, first_pass, last_pass) VALUES (?,?,?,'staff','staff-decision',?,?,?) "
                       "ON CONFLICT(person_id, scheme, value, source) DO UPDATE SET decision_id=excluded.decision_id",
                       (row["person_id"], sch, str(val), did, p, p))
    if kind == "institution" and decision == "accept":
        c = db.execute("SELECT * FROM claim_work_affiliation WHERE id=?", (row["claim_id"],)).fetchone()
        db.execute("INSERT INTO claim_work_affiliation (person_id, work_id, position, raw_string, institution_id, "
                   "accepted, source, decision_id, source_record_id, evidence_kind, first_pass, last_pass) "
                   "VALUES (?,?,?,?,?,1,'staff',?,?,'staff-decision',?,?)",
                   (c["person_id"], c["work_id"], c["position"], c["raw_string"], c["institution_id"], did,
                    f"decision-{did}", p, p))
        subject = c["person_id"]
    effect = ""
    if kind == "correction":
        effect = correction_effect(db, row, decision == "accept" and exclusions.apply(db, row, did, D.now()),
                                   decision, link_base)
    db.execute(f"UPDATE {TABLE[kind]} SET status=? WHERE id=?", (DONE[(kind, decision)], iid))
    if kind == "identity":
        db.execute("UPDATE identity_proposal SET status=? WHERE candidate_id=? AND status='open'",
                   ("confirmed" if decision == "confirm" else "rejected", iid))
    reason = reason + (f" (the person's own act: {act})" if act else "")
    return (f"Recorded as decision D{did}: {item.upper()} {DONE[(kind, decision)]}, reason {reason}, "
            f"by {actor} at {D.now()[:16].replace('T', ' ')} UTC.{effect}  To undo it, withdraw decision "
            f"D{did}."), subject


def withdraw_decision(db, actor: str, role: str, decision_id: str, reason: str = "") -> tuple[str, int | None]:
    if role != "compliance":
        raise Declined("Decisions are research compliance's to withdraw.")
    reason = (reason or "").strip().lower()
    if not reason:
        # Asking for the list, as with decide: an answer, not a decline.
        return "A withdrawal takes a decision's ID, as the decision's answer gave it, and one of these reasons: " + \
            ", ".join(D.WITHDRAW_REASONS) + ".", None
    if reason not in D.WITHDRAW_REASONS:
        raise Declined("A withdrawal takes one of these reasons: " + ", ".join(D.WITHDRAW_REASONS) + ".")
    s = (decision_id or "").strip().upper().lstrip("D")
    if not s.isdigit():
        raise Declined(f"'{decision_id}' isn't a decision ID.  A decision ID is D and a number, as the "
                       "decision's answer gave it.")
    d = db.execute("SELECT * FROM decision WHERE id=?", (int(s),)).fetchone()
    if d is None:
        raise Declined(f"There is no decision D{s}.")
    if d["withdrawn_at"]:
        raise Declined(f"D{s} was already withdrawn, by {d['withdrawn_by']} at {d['withdrawn_at']}.")
    db.execute("DELETE FROM claim_identifier WHERE source='staff' AND decision_id=?", (d["id"],))
    db.execute("DELETE FROM claim_work_affiliation WHERE source='staff' AND decision_id=?", (d["id"],))
    restored = db.execute("DELETE FROM exclusion WHERE decision_id=?", (d["id"],)).rowcount
    db.execute(f"UPDATE {TABLE[d['item_kind']]} SET status='open' WHERE id=?", (d["item_id"],))
    if d["item_kind"] == "identity":
        db.execute("UPDATE identity_proposal SET status='open' WHERE candidate_id=? AND status<>'open'",
                   (d["item_id"],))
    db.execute("UPDATE decision SET withdrawn_at=?, withdrawn_by=?, withdrawn_reason=? WHERE id=?",
               (D.now(), actor, reason, d["id"]))
    item = f"{PREFIX[d['item_kind']]}{d['item_id']}"
    if d["item_kind"] == "correction":
        c = db.execute("SELECT person_id FROM correction WHERE id=?", (d["item_id"],)).fetchone()
        what = ("the line the acceptance took out is back in the record of " if restored else
                "nothing in the record changed, as nothing had been applied, for ") + _who(db, c["person_id"])
        return (f"Decision D{s} withdrawn ({reason}).  {item} is open again and waits for a new answer, and {what}.  "
                "The faculty member's flags show the answer was withdrawn."), c["person_id"]
    return (f"Decision D{s} withdrawn ({reason}).  {item} is open again, and what the decision added is gone; the "
            "sources' own claims were never touched."), None


def propose_match(db, actor: str, role: str, item: str, reason: str, cites: str = "") -> tuple[str, int | None]:
    if not (reason or "").strip():
        # Asking for the list, as with decide: an answer, not a decline.
        return "A proposal takes an identity candidate's ID, from review_queue, and one of these reasons: " + \
            ", ".join(D.PROPOSAL_REASONS) + ".", None
    kind, iid = parse_item(item)
    if kind != "identity":
        raise Declined("Only identity candidates take a proposal.  Conflicts and checks are decided by "
                       "research compliance.")
    reason = (reason or "").strip().lower()
    c = db.execute("SELECT * FROM identity_candidate WHERE id=?", (iid,)).fetchone()
    if c is None or c["status"] != "open":
        raise Declined(f"{item.upper()} isn't an open identity candidate.")
    if reason not in D.PROPOSAL_REASONS:
        raise Declined("A proposal takes one of these reasons: " + ", ".join(D.PROPOSAL_REASONS) + ".")
    act = persons_act(db, c["person_id"], c["orcid"], reason, cites)
    if db.execute("SELECT 1 FROM identity_proposal WHERE candidate_id=? AND proposed_by=? AND status='open'",
                  (iid, actor)).fetchone():
        raise Declined(f"You already have an open proposal on {item.upper()}.")
    db.execute("INSERT INTO identity_proposal (candidate_id, proposed_by, role, reason, at, cites) "
               "VALUES (?,?,?,?,?,?)", (iid, actor, role, reason, D.now(), act))
    reason = reason + (f" (the person's own act: {act})" if act else "")
    return (f"Proposed: {item.upper()} is {_who(db, c['person_id'])}, reason {reason}.  It waits for "
            "someone in research compliance other than you to confirm or reject it."), c["person_id"]


def withdraw_proposal(db, actor: str, role: str, item: str) -> tuple[str, int | None]:
    kind, iid = parse_item(item)
    r = db.execute("SELECT p.id, c.person_id FROM identity_proposal p JOIN identity_candidate c ON "
                   "c.id=p.candidate_id WHERE p.candidate_id=? AND p.proposed_by=? AND p.status='open'",
                   (iid, actor)).fetchone() if kind == "identity" else None
    if r is None:
        raise Declined(f"You have no open proposal on {item.upper()}.  Only the proposer can take one back.")
    db.execute("UPDATE identity_proposal SET status='withdrawn' WHERE id=?", (r["id"],))
    return f"Your proposal on {item.upper()} is withdrawn.  The candidate stays open in the queue.", r["person_id"]


def mark_reviewed(db, actor: str, role: str, person: str) -> tuple[str, int]:
    if role != "compliance":
        raise Declined("Review marks are research compliance's.")
    e = find_roster(db, person)
    db.execute("INSERT INTO review (person_id, reviewed_by, role, at) VALUES (?,?,?,?)",
               (e["person_id"], actor, role, D.now()))
    return f"{e['name']} marked reviewed by {actor} as of {D.now()[:10]}.", e["person_id"]


def request_pass(db, actor: str, role: str, people: list[str] | None = None) -> tuple[str, int | None]:
    """Queue a pass for the worker.  The desk reaches no source, so this only
    writes the pass and its jobs; the worker runs queued passes."""
    if role != "compliance":
        raise Declined("Starting work is research compliance's.")
    from .notice import has_notice
    from .passes import Worker
    emails = None
    if people:
        emails = [find_roster(db, p)["email"] for p in people]
    scope = db.execute("SELECT person_id, name, active FROM roster_entry" + (
        f" WHERE email IN ({','.join('?' * len(emails))})" if emails else ""), tuple(emails or ())).fetchall()
    if not any(r["active"] and has_notice(db, r["person_id"]) for r in scope):
        why = "; ".join(f"{r['name']}: " + ("not active on the roster" if not r["active"] else "no notice on record")
                        for r in scope[:10]) or "the roster is empty"
        return (f"No pass queued: nobody asked for can be passed over ({why}).  A person who has left the "
                "roster isn't passed over, and a first pass waits for the notice."), None
    pid = Worker(db).start_pass(emails)
    db.execute("UPDATE pass SET status='queued', requested_by=? WHERE id=?", (actor, pid))
    counts = {r["status"]: r["n"] for r in db.execute(
        "SELECT status, count(*) n FROM job WHERE pass_id=? GROUP BY status", (pid,))}
    skipped = counts.get("skipped", 0)
    subject = (db.execute("SELECT person_id FROM roster_entry WHERE email=?", (emails[0],)).fetchone()[0]
               if emails and len(emails) == 1 else None)
    return (f"Pass {pid} is queued for {counts.get('queued', 0)} "
            f"{'person' if counts.get('queued', 0) == 1 else 'people'}"
            + (f" ({skipped} skipped: not active on the roster, or no notice on record)" if skipped else "")
            + ".  The worker picks it up within a minute; ask how it's going any time."), subject


# ---- operator only: never reachable from a chat --------------------------------------------

def withdraw_person(db, person_id: int, by: str, request_ref: str) -> dict:
    """Removal on request (counsel, 11-11): an outside co-author's name and
    listed institutions leave the record, and the paper stays.  Their
    identifiers stay, so a later pass recognizes them and keeps them out;
    a later record that carries a name and no identifier can't be
    recognized, because nothing is ever joined by name."""
    p = db.execute("SELECT * FROM person WHERE id=?", (person_id,)).fetchone()
    if p is None or p["kind"] != "coauthor":
        raise ValueError("only an outside co-author can be withdrawn this way")
    if p["withdrawn_at"]:
        return {"already": p["withdrawn_at"]}
    claims = [r["id"] for r in db.execute("SELECT id FROM claim_work_affiliation WHERE person_id=?", (person_id,))]
    if claims:
        q = ",".join("?" * len(claims))
        db.execute(f"DELETE FROM institution_check WHERE claim_id IN ({q})", claims)
    db.execute("DELETE FROM conflict WHERE person_id=?", (person_id,))
    n_aff = db.execute("DELETE FROM claim_work_affiliation WHERE person_id=?", (person_id,)).rowcount
    n_span = db.execute("DELETE FROM claim_affiliation_span WHERE person_id=?", (person_id,)).rowcount
    db.execute("UPDATE claim_authorship SET name_as_printed=NULL WHERE person_id=?", (person_id,))
    db.execute("UPDATE person SET display_name=?, withdrawn_at=? WHERE id=?", (WITHDRAWN_NAME, D.now(), person_id))
    db.execute("INSERT INTO withdrawal (person_id, at, by, request_ref) VALUES (?,?,?,?)",
               (person_id, D.now(), by, request_ref))
    # Removal reaches the stored replies too (counsel, 11-11).
    n_raw = retention.redact(db, person_id)
    return {"affiliations_removed": n_aff, "spans_removed": n_span, "raw_entries_redacted": n_raw}
