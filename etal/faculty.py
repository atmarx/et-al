"""The faculty door: a roster member's own record, and nothing else.

There is no "which person" argument anywhere here.  The caller is the
email LibreChat stamped on the call, matched to the roster by `etal.auth`,
so there is no way to ask about someone else (researchnet-spec.md, "Faculty
see their own record").

What the answers look like is docs/staff-portal-screens.md, section 3: the
tool's text is the display, in a fixed order, every line with a handle
(I1, A2, C3, P4) and its source in words.  `flag_error` takes a handle, so
a person can say "C3 isn't my co-author" without quoting a title back.  The
handles of the last `my_record` answer are kept, so a flag means the line
the person saw.

This door shows titles, unlike the staff doors, because the record is the
person's own.  A quarantined paper still shows no title: it is "held for a
check", with its link.

`my_lookups` names the office that looked, never the person (departure 13),
counts only what the person can see, and carries the delay sentence on
every answer whether or not a hold has ever existed: shown only under a
hold, the sentence would be the disclosure (counsel, section 2).
"""

import json
import re
from datetime import datetime, timezone

from . import db as D
from . import exclusions, notice
from .purpose import SHOWN
from .chamber import looks_like_instructions
from .read import SOURCE_NAME, NotFound, _footer, _link, _name_only, _person_pass, _vouched, _works
from .review import Declined, target_line

OFFICE = {"compliance": "research compliance", "library": "the library"}
DID = {"person_summary": "looked at your record summary",
       "collaborators": "looked at your co-authors",
       "shared_works": "looked at the papers you share with someone",
       "decide": "recorded a decision on your record",
       "withdraw_decision": "withdrew a decision on your record",
       "who_published_with": "asked who has published with anyone at a listed laboratory, and your name was returned",
       "propose_match": "proposed an identity match for your record",
       "withdraw_proposal": "withdrew an identity proposal for your record",
       "mark_reviewed": "marked your record reviewed",
       "start_pass": "asked for your record to be refreshed",
       "refresh_person": "asked for your record to be refreshed"}
ANSWER = {"record-is-wrong": "research compliance agreed the line is wrong, and it is gone from your record.  "
                             "The library's own record still says what it said",
          "sources-agree-with-the-record": "the libraries' records agree with the line as it stands",
          "not-enough-to-change-it": "there wasn't enough to change the line",
          "outside-what-the-record-holds": "what you flagged is outside what the record holds"}
# A past answer, said back in a flag's history: short, and never claiming a
# state the record may no longer be in.
ONCE = {"record-is-wrong": "the line was wrong",
        "sources-agree-with-the-record": "the libraries agreed with the line",
        "not-enough-to-change-it": "there wasn't enough to change it",
        "outside-what-the-record-holds": "it was outside what the record holds"}
WITHDRAWN = {"entered-in-error": "it had been entered in error",
             "new-evidence": "new evidence came in",
             "person-requested": "you asked",
             "second-review": "a second review was asked for"}
SHORT = 5          # lines per section in the overview
PAGE = 25          # lines per page when a section is asked for
ORCID = re.compile(r"^(\d{4})-(\d{4})-(\d{4})-(\d{3}[\dX])$")
DOI = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]{1,200}$")


# Counsel's sentence (737cf0f), said by the list itself so any host says it:
# what the list cannot show.  Nobody is told whether a hold exists; telling
# would end it.
CANNOT_SHOW = ("This list shows the lookups that have been released to you.  A lookup can be held back for a "
               "fixed period and then shown with its true date, and this list cannot tell you whether one is.  "
               "A short or empty list is not an answer to whether anyone has looked.")


def delay_sentence(institution: str = "") -> str:
    who = f"{institution}'s counsel" if institution else "the institution's counsel"
    return (f"Entries can appear later than the lookup they describe.  When {who} directs it, an entry is "
            "held back for a fixed period, then shown with its true date.  Nothing is ever removed.")


def _d(iso: str | None) -> str:
    if not iso:
        return "?"
    d = datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{d.day} {d:%b %Y}"


def _me(db, email: str):
    e = db.execute("SELECT * FROM roster_entry WHERE email=?", (email,)).fetchone()
    if e is None:
        raise NotFound("The roster doesn't list you, so there is no record to show.")
    return e


# ---- lookups -------------------------------------------------------------------------------

def lookups(db, pid: int) -> list[dict]:
    """Every staff lookup of this person's record, oldest first, with when
    the person can see it.  `visible_from` is the true time unless a hold
    covered it."""
    now, out = D.now(), []
    for r in db.execute("SELECT at, role, tool, args, purpose, cites FROM audit_log WHERE subject_person_id=? "
                        "AND outcome='answered' AND role IN ('compliance','library') ORDER BY at, id", (pid,)):
        release = notice.release_of(db, pid, r["at"], r["cites"])
        did = DID.get(r["tool"], "looked at your record")
        if r["tool"] == "who_published_with":
            # The laboratory is a fact about their own record; the list isn't
            # published (counsel, section 5).
            lid = json.loads(r["args"]).get("laboratory_id")
            lab = db.execute("SELECT name FROM institution WHERE id=?", (lid,)).fetchone() if lid else None
            if lab:
                did = f"asked who has published with anyone at {lab[0]}, and your name was returned"
        if r["purpose"]:
            # A comma after "returned", so it doesn't read as returned in order to (Zoe).
            did += ("," if r["tool"] == "who_published_with" else "") + " " + SHOWN.get(r["purpose"], r["purpose"])
            if r["cites"] and r["cites"].startswith("F"):
                did += f" (your flag {r['cites']})"
        out.append({"at": r["at"], "office": OFFICE[r["role"]], "did": did,
                    "released": release, "visible_from": release or r["at"],
                    "visible": release is None or release <= now})
    return out


def my_lookups(db, email: str, offset: int = 0, constructed: bool = False,
               institution: str = "") -> tuple[str, int]:
    e = _me(db, email)
    pid = e["person_id"]
    seen = [x for x in lookups(db, pid) if x["visible"]]
    for i, x in enumerate(seen, 1):
        x["handle"] = f"L{i}"
    last = db.execute("SELECT max(at) FROM audit_log WHERE actor=? AND tool='my_lookups' AND outcome='answered'",
                      (email,)).fetchone()[0]
    year = D.now()[:4]
    this_year = sum(1 for x in seen if x["at"][:4] == year)
    out = [f"{this_year} lookup{'s' * (this_year != 1)} of your record this year, {len(seen)} in all."]

    def line(x):
        s = f"{x['handle']} {_d(x['at'])} · {x['office']} · {x['did']}"
        if x["released"]:
            s += f" · shown from {_d(x['released'])}, after a delay counsel set"
        return s

    if last:
        new = [x for x in seen if x["visible_from"] > last]
        out += ["", f"New since you last asked ({_d(last)}): {len(new)} entr{'y' if len(new) == 1 else 'ies'}"]
        out += [f"- {line(x)}" for x in reversed(new)]
    elif seen:
        out += ["", "This is the first time you've asked, so every entry is new to you."]
    if seen:
        page = list(reversed(seen))[max(0, int(offset or 0)):][:PAGE]
        out += ["", "All entries, newest first"] + [f"- {line(x)}" for x in page]
        end = max(0, int(offset or 0)) + len(page)
        if end < len(seen):
            out.append(f"Entries {end - len(page) + 1} to {end} of {len(seen)}.  Ask again with offset {end} "
                       "for older ones.")
    out += ["", "Each entry names the office that looked, not the person.  " + CANNOT_SHOW]
    return "\n".join(out + _footer(constructed)), pid


# ---- the record ----------------------------------------------------------------------------

def _identity(db, pid: int) -> list[tuple[str, dict]]:
    order = {"orcid": 0, "campus": 1, "consortium-cluster": 2}
    src_order = {"roster": 0, "self": 1, "staff": 2, "campus": 3, "consortium": 4}
    gone = exclusions.of(db, pid).claims
    rows = sorted([r for r in db.execute("SELECT * FROM claim_identifier WHERE person_id=?", (pid,))
                   if r["id"] not in gone],
                  key=lambda r: (order.get(r["scheme"], 9), src_order.get(r["source"], 9), r["id"]))
    out = []
    for r in rows:
        ref = {"claim_id": r["id"], "scheme": r["scheme"], "value": r["value"], "source": r["source"]}
        what = {"orcid": f"ORCID {r['value']}", "campus": f"Campus library author profile {r['value']}",
                "consortium-cluster": f"Consortium library author cluster {r['value']}"}[r["scheme"]]
        if r["source"] == "roster":
            how = "from the roster"
        elif r["source"] == "self":
            o = db.execute("SELECT at FROM orcid_offer WHERE person_id=? AND orcid=? AND status='matched' "
                           "ORDER BY id DESC LIMIT 1", (pid, r["value"])).fetchone()
            how = (f"you supplied this{', ' + _d(o['at']) if o else ''}, and the campus library's profile "
                   "under it carries your name")
        elif r["source"] == "staff":
            how = "staff decision"
        elif r["evidence_kind"] == "library-curated":
            how = ("library-curated: a librarian asserted it"
                   + (f" ({r['asserted_by']}, {_d(r['asserted_on'])})" if r["asserted_by"] else "")
                   + ".  One source; it verifies nothing on its own")
        elif r["evidence_kind"] == "algorithmic":
            how = "the library's own automatic grouping, not confirmed by a person"
        elif r["evidence_kind"] == "self-reported":
            how = f"you claimed it at the {SOURCE_NAME.get(r['source'], r['source'])}"
        elif r["evidence_kind"] == "on-paper":
            how = f"the {SOURCE_NAME.get(r['source'], r['source'])} has it on your papers"
        else:
            how = f"{SOURCE_NAME.get(r['source'], r['source'])}, {r['evidence_kind']}"
        out.append((f"{what} · {how}", ref))
    return out


def _status(db, e, ids: list) -> str:
    srcs = {(r[1]["scheme"], r[1]["source"]) for r in ids}
    if ("orcid", "roster") in srcs or e["orcid"]:
        return "Your identity is settled by the ORCID the roster gives."
    if ("orcid", "self") in srcs:
        return "Your identity is settled by the ORCID you supplied."
    if any(s == "staff" for _, s in srcs):
        return "Your identity was confirmed by staff."
    n = db.execute("SELECT count(*) FROM identity_candidate WHERE person_id=? AND status='open'",
                   (e["person_id"],)).fetchone()[0]
    return (f"Your identity isn't settled: the roster gives your name and no identifier, and {n} possible "
            f"match{'es' * (n != 1)} wait on staff.  Supplying your ORCID here settles it.")


def _affiliations(db, pid: int) -> list[tuple[str, dict]]:
    groups: dict = {}
    gone = exclusions.of(db, pid).spans
    for s in db.execute(
            "SELECT s.*, i.name, i.country FROM claim_affiliation_span s JOIN institution i ON "
            "i.id=s.institution_id WHERE s.person_id=? ORDER BY coalesce(s.start_year, 0) DESC, i.name", (pid,)):
        if s["id"] in gone:
            continue
        g = groups.setdefault((s["institution_id"], s["start_year"], s["end_year"]),
                              {"row": s, "ids": [], "how": []})
        g["ids"].append(s["id"])
        how = SOURCE_NAME.get(s["source"], s["source"])
        if s["evidence_kind"] == "library-curated":
            how += (", library-curated: a librarian asserted it"
                    + (f" ({s['asserted_by']}, {_d(s['asserted_on'])})" if s["asserted_by"] else ""))
        else:
            how += f", {s['evidence_kind']}"
        g["how"].append(how)
    out = []
    for (iid, start, end), g in groups.items():
        r = g["row"]
        out.append((f"{r['name']} ({r['country']}), {start or '?'} to {end or 'now'} · " + "; ".join(g["how"]),
                    {"span_ids": g["ids"], "institution_id": iid, "start": start, "end": end}))
    return out


def _coauthors(db, pid: int, works: dict) -> tuple[list[tuple[str, dict]], set]:
    groups: dict = {}
    everyone = set()
    gone = exclusions.of(db, pid).pairs
    for wid, w in works.items():
        if w["quarantined"]:
            continue
        for a in db.execute("SELECT DISTINCT a.person_id, p.display_name FROM claim_authorship a JOIN person p "
                            "ON p.id=a.person_id WHERE a.work_id=? AND a.person_id<>?", (wid, pid)):
            if (a["person_id"], wid) in gone:
                continue
            everyone.add(a["person_id"])
            affs = db.execute("SELECT DISTINCT c.institution_id, c.accepted, c.source FROM claim_work_affiliation c "
                              "WHERE c.work_id=? AND c.person_id=?", (wid, a["person_id"])).fetchall()
            keys = {(f["institution_id"] if f["accepted"] else "unresolved") for f in affs} or {None}
            for k in keys:
                g = groups.setdefault(k, {"people": {}, "works": set(), "sources": set()})
                g["people"][a["person_id"]] = a["display_name"]
                g["works"].add(wid)
                g["sources"].update(SOURCE_NAME[f["source"]] for f in affs
                                    if (f["institution_id"] if f["accepted"] else "unresolved") == k)
    out = []
    for k, g in sorted(groups.items(), key=lambda kv: (-len(kv[1]["works"]), str(kv[0]))):
        if k in (None, "unresolved"):
            where = ("No institution listed" if k is None else
                     "Institution not resolved: the affiliation as printed matched nothing in the authority file")
        else:
            i = db.execute("SELECT name, country FROM institution WHERE id=?", (k,)).fetchone()
            where = f"{i['name']} ({i['country']})"
        names = sorted(g["people"].values())
        shown = ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
        n = len(g["works"])
        src = ", ".join(sorted(g["sources"])) or "no library lists an institution"
        out.append((f"{where} · {n} shared paper{'s' * (n != 1)} · {shown} · {src}",
                    {"institution_id": k if k not in (None, "unresolved") else None,
                     "people": sorted(g["people"]), "works": sorted(g["works"])}))
    return out, everyone


def _papers(db, works: dict, link_base: str) -> list[tuple[str, dict]]:
    out = []
    for wid, w in sorted(works.items(), key=lambda kv: (-(kv[1]["year"] or 0), kv[0])):
        src = next(iter(w["records"]))
        link = _link(link_base, w["doi"], src, w["records"][src])
        if w["quarantined"]:
            out.append((f"{w['year'] or 'no year'} · Held for a check · {link} · see below", {"work_id": wid}))
            continue
        venue = db.execute("SELECT venue FROM work WHERE id=?", (wid,)).fetchone()["venue"]
        out.append((f"{w['year'] or 'no year'} · {w['title'] or '(no title)'}"
                    + (f" · {venue}" if venue else "") + f" · {link} · {_vouched(w)}", {"work_id": wid}))
    return out


def _flags(db, pid: int, office: str, link_base: str = "") -> list[str]:
    out = []
    for f in db.execute("SELECT * FROM correction WHERE person_id=? ORDER BY id", (pid,)):
        # The handle was the line's place in the record that day, and the
        # record moves, so the line is said back by what it pointed at.
        what = target_line(db, f["target_kind"], json.loads(f["ref"]), link_base, short=True)
        s = (f"F{f['id']} · you flagged {f['handle'] + ', ' if f['handle'] else ''}{what} ({f['reason']}) "
             f"on {_d(f['at'])}")
        # An answer given and then withdrawn is never erased: the flag keeps
        # its history (counsel, staff-portal-counsel.md section 5).
        for w in db.execute("SELECT decision, reason, at, withdrawn_at, withdrawn_reason FROM decision WHERE "
                            "item_kind='correction' AND item_id=? AND withdrawn_at IS NOT NULL ORDER BY id",
                            (f["id"],)):
            said = "accepted" if w["decision"] == "accept" else "refused"
            s += (f" · research compliance {said} it on {_d(w['at'])} ({ONCE.get(w['reason'], w['reason'])}), "
                  f"then withdrew that answer on {_d(w['withdrawn_at'])}"
                  + (f" because {WITHDRAWN.get(w['withdrawn_reason'], w['withdrawn_reason'])}"
                     if w["withdrawn_reason"] else "")
                  + (", and the line is back in your record" if w["decision"] == "accept" else ""))
        if f["status"] == "open":
            s += (" · waiting for a new answer" if " withdrew that answer " in s else
                  " · waiting for research compliance")
        elif f["status"] == "withdrawn":
            s += " · you took it back"
        else:
            d = db.execute("SELECT reason, at FROM decision WHERE item_kind='correction' AND item_id=? "
                           "AND withdrawn_at IS NULL ORDER BY id DESC LIMIT 1", (f["id"],)).fetchone()
            why = ANSWER.get(d["reason"], d["reason"]) if d else ""
            if f["status"] == "accepted" and not exclusions.applies(f["target_kind"], json.loads(f["ref"])):
                why = ("research compliance agreed, and the change is not yet applied.  "
                       + ("A paper is added only when a library lists it, so the office takes it up with the "
                          "library" if f["target_kind"] is None else
                          "Which ORCID is yours is settled on the roster or by a staff decision, and the office "
                          "makes that change"))
                s += f" · accepted, not yet applied, on {_d(d['at'] if d else None)}: {why}"
            else:
                s += f" · {f['status']} on {_d(d['at'] if d else None)}: {why}"
        out.append(f"- {s}")
    if out:
        out.append(f"A person in research compliance answers every flag.  To ask about one, contact {office}.")
    return out


PARTS = {"": None, "co-authors": "C", "papers": "P", "identity": "I", "affiliations": "A", "flags": "F"}


NOT_A_FORM = "(not one of its forms)"


def logged_args(args: dict) -> dict:
    """The faculty door's arguments as its audit row keeps them.

    Counsel kept the log of a person's own reads on one condition among four
    (2026-11-12): what was asked for is a fixed field, a tool's section, a
    handle, a fixed-list reason or an identifier, and never the person's
    words.  The door logs a call before it knows whether it will be answered,
    and a refused `part` used to be stored as typed, so a row could quote
    what someone wrote.  Now each value is kept in its normal form if it has
    one, and as NOT_A_FORM if it doesn't.  An ORCID and a DOI are kept: they
    are identifiers the person supplied, and the office answers by them.
    """
    return {k: _fixed(k, v) for k, v in args.items()}


def _fixed(key: str, v):
    if key == "offset":
        return v if isinstance(v, int) and not isinstance(v, bool) else NOT_A_FORM
    s = str(v if v is not None else "").strip()
    if not s:
        return ""
    if key == "part":
        w = s.lower().replace("coauthors", "co-authors")
        m = re.fullmatch(r"([iacp])(\d+)", w.replace(" ", ""))
        return w if w in PARTS else f"{m.group(1).upper()}{int(m.group(2))}" if m else NOT_A_FORM
    if key == "line":
        m = re.fullmatch(r"([IACP])(\d+)", s.upper())
        return f"{m.group(1)}{int(m.group(2))}" if m else NOT_A_FORM
    if key == "reason":
        w = s.lower()
        return w if any(w in r for r in D.FLAG_REASONS.values()) else NOT_A_FORM
    if key == "doi":
        d = s.removeprefix("https://doi.org/").removeprefix("doi:").lower()
        return d if DOI.match(d) and not looks_like_instructions(d) else NOT_A_FORM
    if key == "orcid":
        return _orcid_ok(s) or NOT_A_FORM
    if key == "flag":
        n = s.upper().removeprefix("F")
        return f"F{int(n)}" if n.isdigit() else NOT_A_FORM
    return NOT_A_FORM


def my_record(db, email: str, part: str = "", offset: int = 0, link_base: str = "",
              constructed: bool = False, office: str = "research compliance",
              institution: str = "") -> tuple[str, int]:
    e = _me(db, email)
    pid = e["person_id"]
    want = (part or "").strip().lower().replace("coauthors", "co-authors")
    line = re.fullmatch(r"([iacp])(\d+)", want.replace(" ", ""))
    if want not in PARTS and not line:
        raise Declined(f"'{part}' isn't a part of the record.  Ask for co-authors, papers, identity, "
                       "affiliations or flags, or for one line in full by its handle as the record shows it, or leave it empty for the "
                       "whole record.")
    # Whose record this is, on every answer: asked about a colleague, the
    # door still shows the asker's own, and the reader has to be able to tell.
    whose = f"Your own record, {e['name']} ({e['email']})"
    current = _person_pass(db, pid)
    works = _works(db, pid, current)
    sections = {"I": _identity(db, pid), "A": _affiliations(db, pid)}
    sections["C"], coauthors = _coauthors(db, pid, works)
    sections["P"] = _papers(db, works, link_base)

    # The handles of this answer, kept so flag_error means the line the person saw.
    db.execute("DELETE FROM record_handle WHERE person_id=?", (pid,))
    kinds = {"I": "identity", "A": "affiliation", "C": "coauthor", "P": "paper"}
    for k, rows in sections.items():
        for n, (_, ref) in enumerate(rows, 1):
            db.execute("INSERT INTO record_handle (person_id, handle, kind, ref, at) VALUES (?,?,?,?,?)",
                       (pid, f"{k}{n}", kinds[k], json.dumps(ref, sort_keys=True), D.now()))

    last = db.execute("SELECT max(updated_at) FROM job WHERE person_id=? AND status='done'", (pid,)).fetchone()[0]
    waited = db.execute("SELECT max(updated_at) FROM job WHERE person_id=? AND status='waiting-staff'",
                        (pid,)).fetchone()[0]
    fresh = (f"Last refreshed {_d(last)}." if last else
             f"The last pass, on {_d(waited)}, stopped at who you are and gathered nothing else." if waited else
             "No pass has reached your record yet.")
    # The flag examples name lines this record has, or none.
    ex = [f'"{k}1 isn\'t my {w}"' for k, w in (("C", "co-author"), ("P", "paper")) if sections[k]]
    flag_line = ("- Say what's wrong with a line by its handle: " + " or ".join(ex) + "." if ex else
                 "- Say what's wrong with a line by its handle.")
    if line:
        k, n = line.group(1).upper(), int(line.group(2))
        if not 1 <= n <= len(sections[k]):
            raise Declined(f"There's no line {k}{n} in your record; that section has {len(sections[k])}.")
        out = [f"{whose}: line {k}{n} in full.  {fresh}", ""] + _full(db, k, n, sections[k][n - 1],
                                                                          works, link_base)
        out += ["", flag_line.replace("a line by its handle", "this line or another by its handle")]
        return "\n".join(out + _footer(constructed)), pid

    lead = {"C": "Busiest first.  The country is the institution's, never a person's."}

    def block(k: str, title: str, more: str, limit: int, start: int = 0) -> list[str]:
        rows = sections[k]
        out = ["", title] + ([lead[k]] if k in lead and rows else [])
        if not rows:
            return out + ["- Nothing on file."]
        page = list(enumerate(rows, 1))[start:start + limit]
        out += [f"- {k}{n} {text}" for n, (text, _) in page]
        rest = len(rows) - (start + len(page))
        if rest > 0:
            out.append(f"- and {rest} more.  {more}" + (f" (offset {start + len(page)})" if want else ""))
        return out

    held = [w for w in works.values() if w["quarantined"]]
    counted = len(works) - len(held)
    if want == "flags":
        flags = _flags(db, pid, office, link_base)
        out = [f"{whose}: your flags.  {fresh}", ""] + (flags or ["- You haven't flagged anything."])
        return "\n".join(out + _footer(constructed)), pid
    if want:
        k = PARTS[want]
        titles = {"I": "Who the record thinks you are", "A": "Institutions you've listed",
                  "C": "Your co-authors, by their institution, busiest first", "P": "Your papers, newest first"}
        out = [f"{whose}: {want}.  {fresh}"] + block(k, titles[k], f"Ask for {want} again with the offset "
                                                         "shown, or for one line in full by its handle.",
                                                         PAGE, max(0, int(offset or 0)))
        out += ["", flag_line]
        return "\n".join(out + _footer(constructed)), pid

    seen = [x for x in lookups(db, pid) if x["visible"] and x["at"][:4] == D.now()[:4]]
    sent = notice.latest_sent(db, pid)
    nameonly = _name_only(db, coauthors)
    short = [f"{counted} paper{'s' * (counted != 1)}."
             + (f"  {len(coauthors)} co-author entr{'y' if len(coauthors) == 1 else 'ies'} at "
                f"{len(sections['C'])} institution{'s' * (len(sections['C']) != 1)}" if coauthors else "")
             + (f"; {nameonly} of those {'is' if nameonly == 1 else 'are'} by name only and may be fewer people."
                if nameonly else "." if coauthors else ""),
             _status(db, e, sections["I"]),
             fresh,
             f"Looked at {len(seen)} time{'s' * (len(seen) != 1)} this year.",
             (f"{len(held)} paper{'s' * (len(held) != 1)} {'is' if len(held) == 1 else 'are'} held for a check."
              if held else ""),
             (f"You were sent notice version {sent['version']} on {_d(sent['sent_at'])}." if sent else
              "No notice is on record for you yet, so no pass will run on your record until one is sent.")]
    out = [f"{whose}.  This door shows no one else's.",
           "In short: " + "  ".join(s for s in short if s)]
    offers = db.execute("SELECT * FROM orcid_offer WHERE person_id=? AND status IN ('pending','not-matched') "
                        "ORDER BY id DESC LIMIT 1", (pid,)).fetchone()
    out += block("I", "Who the record thinks you are", "Ask for identity.", SHORT)
    if offers and offers["status"] == "pending":
        out.append(f"- Your ORCID {offers['orcid']}, supplied {_d(offers['at'])}: waiting for the next pass to "
                   "check it against the campus library.")
    elif offers:
        out.append(f"- Your ORCID {offers['orcid']}, supplied {_d(offers['at'])}, wasn't used: {offers['note']}.  "
                   f"{office[0].upper() + office[1:]} can help.")
    out += block("A", "Institutions you've listed", "Ask for affiliations.", SHORT)
    out += block("C", "Your co-authors, by their institution",
                 'Ask for "co-authors", or for one line in full by its handle to see every name on it.', SHORT)
    out += block("P", "Your papers, newest first", 'Ask for "papers".', SHORT)
    if held:
        out += ["", "Held for a check"]
        for n, (text, ref) in enumerate(sections["P"], 1):
            w = works[ref["work_id"]]
            if w["quarantined"]:
                src = next(iter(w["records"]))
                out.append(f"- P{n} {_link(link_base, w['doi'], src, w['records'][src])} · This paper's catalogue entry didn't pass an automatic text check, so its title "
                           "isn't shown and it isn't counted yet.  That's about the catalogue's text, not about "
                           "you or the paper.  Staff will look at it.  The link opens it at the publisher.")
    flags = _flags(db, pid, office, link_base)
    if flags:
        out += ["", "Your flags"] + flags
    out += ["", "What you can do here",
            flag_line,
            "- Take back a flag you made by mistake, while it waits for an answer.",
            "- Supply your ORCID, if the record doesn't use it yet.",
            "- Ask who has looked at your record.",
            "", delay_sentence(institution)]
    return "\n".join(out + _footer(constructed)), pid


def _full(db, k: str, n: int, row: tuple, works: dict, link_base: str) -> list[str]:
    """One line of the record, with everything behind it: every name on a
    co-author line and every paper it counts."""
    text, ref = row
    out = [f"- {k}{n} {text}"]
    if k == "C":
        names = db.execute(f"SELECT display_name FROM person WHERE id IN ({','.join('?' * len(ref['people']))}) "
                           "ORDER BY display_name, id", tuple(ref["people"])).fetchall()
        out += ["", f"Co-author entries on this line ({len(names)}; entries, which may be fewer people):"]
        out += [f"- {r[0]}" for r in names]
        out += ["", f"The papers this line counts ({len(ref['works'])}):"]
        for wid in sorted(ref["works"], key=lambda w: (-(works[w]["year"] or 0), w)):
            w = works[wid]
            src = next(iter(w["records"]))
            out.append(f"- {w['year'] or 'no year'} · {w['title'] or '(no title)'} · "
                       f"{_link(link_base, w['doi'], src, w['records'][src])}")
    elif k == "P" and not works[ref["work_id"]]["quarantined"]:
        n_co = db.execute("SELECT count(DISTINCT person_id) FROM claim_authorship WHERE work_id=?",
                          (ref["work_id"],)).fetchone()[0] - 1
        out.append(f"- {n_co} other author entr{'y' if n_co == 1 else 'ies'} on this paper.")
    return out


# ---- what the person can do ------------------------------------------------------------------

def _orcid_ok(s: str) -> str | None:
    s = (s or "").strip().upper().removeprefix("HTTPS://ORCID.ORG/").removeprefix("HTTP://ORCID.ORG/")
    m = ORCID.match(s)
    if not m:
        return None
    digits = "".join(m.groups())
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    check = (12 - total % 11) % 11
    return s if digits[-1] == ("X" if check == 10 else str(check)) else None


def confirm_my_orcid(db, email: str, orcid: str, office: str = "research compliance") -> tuple[str, int]:
    from .passes import Worker
    e = _me(db, email)
    pid = e["person_id"]
    value = _orcid_ok(orcid)
    if value is None:
        raise Declined(f"'{orcid}' isn't an ORCID.  One looks like 0000-0002-1825-0097: sixteen digits in "
                       "four groups, the last of which may be X, and the last digit is a check digit.")
    if e["orcid"]:
        if e["orcid"].upper() == value:
            return f"The roster already gives ORCID {value} for you, so your record uses it.  Nothing to do.", pid
        raise Declined(f"The roster gives a different ORCID for you ({e['orcid']}).  If that one is wrong, "
                       "flag its line in your record as not-me, and research compliance will answer.")
    staff = db.execute("SELECT value FROM claim_identifier WHERE person_id=? AND scheme='orcid' AND "
                       "source IN ('staff','self') ORDER BY id DESC LIMIT 1", (pid,)).fetchone()
    if staff:
        if staff["value"].upper() == value:
            return f"Your record already uses ORCID {value}.  Nothing to do.", pid
        raise Declined(f"Your record already uses ORCID {staff['value']}.  To change it, contact {office}.")
    pending = db.execute("SELECT * FROM orcid_offer WHERE person_id=? AND status='pending'", (pid,)).fetchone()
    if pending and pending["orcid"] == value:
        return (f"ORCID {value} is already waiting for the next pass, supplied {_d(pending['at'])}.  "
                "Ask for your record after it runs to see the result."), pid
    if pending:
        db.execute("UPDATE orcid_offer SET status='replaced', checked_at=? WHERE id=?", (D.now(), pending["id"]))
    db.execute("INSERT INTO orcid_offer (person_id, orcid, at) VALUES (?,?,?)", (pid, value, D.now()))
    if not notice.has_notice(db, pid):
        return (f"Recorded: ORCID {value}.  No notice is on record for you yet, so no pass runs on your record "
                "until one is sent; the ORCID is checked then."), pid
    pass_id = Worker(db).start_pass([e["email"]])
    db.execute("UPDATE pass SET status='queued', requested_by=? WHERE id=?", (email, pass_id))
    return (f"Recorded: ORCID {value}.  A pass over your record is queued now.  It asks the campus library "
            "for the profile under that ORCID, and uses the ORCID only if that profile carries your name as "
            "the roster has it.  Ask for your record after the pass to see the result; if it isn't used, the "
            "record says why."), pid


def withdraw_flag(db, email: str, flag: str, office: str = "research compliance") -> tuple[str, int]:
    e = _me(db, email)
    pid = e["person_id"]
    s = (flag or "").strip().upper().lstrip("F")
    f = db.execute("SELECT * FROM correction WHERE id=? AND person_id=?", (int(s), pid)).fetchone() \
        if s.isdigit() else None
    if f is None:
        raise Declined(f"You have no flag {flag}.  Your flags are listed in your record, each with its handle.")
    if f["status"] != "open":
        raise Declined(f"F{f['id']} was already {f['status']}, so it can't be taken back.  To ask about the "
                       f"answer, contact {office}.")
    db.execute("UPDATE correction SET status='withdrawn' WHERE id=?", (f["id"],))
    return f"F{f['id']} is taken back.  Nothing was changed by it, and research compliance won't answer it.", pid


def flag_error(db, email: str, handle: str = "", reason: str = "", doi: str = "",
               link_base: str = "", office: str = "research compliance") -> tuple[str, int]:
    e = _me(db, email)
    pid = e["person_id"]
    h = (handle or "").strip().upper()
    reason = (reason or "").strip().lower()
    if not h:
        if reason != "something-missing":
            raise Declined("Name the line by its handle (C3, P2), or, for a paper that's missing from your "
                           "record, use the reason something-missing with the paper's DOI.")
        d = (doi or "").strip().removeprefix("https://doi.org/").removeprefix("doi:").lower()
        if not DOI.match(d) or looks_like_instructions(d):
            raise Declined(f"'{doi}' isn't a DOI.  One looks like 10.1234/abcd.5678.")
        kind, ref = None, {"doi": d}
    else:
        row = db.execute("SELECT kind, ref FROM record_handle WHERE person_id=? AND handle=?", (pid, h)).fetchone()
        if row is None:
            raise Declined(f"There's no line {h} in your record.  Ask for your record first; the handles are "
                           "on its lines.")
        kind, ref = row["kind"], json.loads(row["ref"])
        if reason not in D.FLAG_REASONS[kind]:
            raise Declined(f"A {kind} line takes one of these reasons: {', '.join(D.FLAG_REASONS[kind])}.")
    for f in db.execute("SELECT id, ref, reason FROM correction WHERE person_id=? AND status='open' AND "
                        "target_kind IS ?", (pid, kind)):
        if json.loads(f["ref"]) == ref:
            raise Declined(f"You already flagged that line (F{f['id']}, {f['reason']}), and it is waiting for an "
                           "answer.")
    fid = db.execute("INSERT INTO correction (person_id, handle, target_kind, ref, reason, at) VALUES "
                     "(?,?,?,?,?,?)", (pid, h or None, kind, json.dumps(ref, sort_keys=True), reason, D.now())
                     ).lastrowid
    what = target_line(db, kind, ref, link_base, short=True)
    return (f"Flagged as F{fid}: {h + ', ' if h else ''}{what}, {reason}.  Nothing in your record changes until "
            "research compliance answers, and every flag gets an answer with a reason, under \"Your flags\" in "
            f"your record.  A person answers; to ask about it, contact {office}."), pid
