"""The read door's answers: finished tables with the source on every line.

A fact is computed here, at read time, by grouping the claims that say the
same thing (researchnet-spec.md, "One assertion per source").  The chat
model's job is to relay these tables, not to compose facts, so they are
complete sentences and complete rows.

Location is the institution's, always.  No line here says where a person
is from; a country appears only next to an institution's name.

Every answer ends with the constructed-data line when the deployment says
its data is invented (RESEARCHNET_CONSTRUCTED), and names how old the
record is unprompted.
"""

import json
import unicodedata
from datetime import datetime, timezone

from . import exclusions
from .db import now as D_now

from . import regions

SOURCE_NAME = {"campus": "campus library", "consortium": "consortium library",
               "roster": "roster", "staff": "staff", "self": "the person themselves"}


class NotFound(Exception):
    pass


def find_roster(db, who: str):
    """A roster member by email, or by name when exactly one matches.  Two
    people may share a name (L07), so a name that matches more than one is
    an answer that lists them, never a guess."""
    w = (who or "").strip()
    if not w:
        raise NotFound("Name a roster member, by email or by full name.")
    r = db.execute("SELECT * FROM roster_entry WHERE email=?", (w.lower(),)).fetchone()
    if r:
        return r
    rows = db.execute("SELECT * FROM roster_entry WHERE lower(name)=lower(?) ORDER BY email", (w,)).fetchall()
    if len(rows) == 1:
        return rows[0]
    if rows:
        raise NotFound(f"{len(rows)} roster members are named {w}: "
                       + ", ".join(f"{x['email']} ({x['department']})" for x in rows)
                       + ".  Ask again with the email.")
    raise NotFound(f"No roster member is named {w}.  Researchnet holds records for roster "
                   "members only; a co-author is found through the roster member they "
                   "published with.")


def _age(db) -> str:
    r = db.execute("SELECT id, finished_at FROM pass WHERE status='done' ORDER BY id DESC LIMIT 1").fetchone()
    if not r:
        return "No pass has finished yet, so nothing here is fetched."
    when = datetime.strptime(r["finished_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    days = (datetime.now(timezone.utc) - when).days
    ago = "today" if days == 0 else f"{days} day{'s' * (days != 1)} ago"
    return f"Fetched in pass {r['id']}, finished {r['finished_at'][:16].replace('T', ' ')} UTC ({ago})."


def _person_pass(db, person_id: int) -> int | None:
    """The last pass that finished this person's job."""
    r = db.execute("SELECT max(pass_id) FROM job WHERE person_id=? AND status='done'", (person_id,)).fetchone()
    return r[0]


def _link(link_base: str, doi: str | None, src: str | None = None, rid: str | None = None) -> str:
    if doi:
        return f"{link_base.rstrip('/')}/{doi}" if link_base else f"doi:{doi}"
    return f"{SOURCE_NAME.get(src, src)} record {rid}"


def _works(db, person_id: int, current: int | None):
    """-> {work_id: {"sources": {src: last_pass}, ...work row}}"""
    out: dict[int, dict] = {}
    ex = exclusions.of(db, person_id)
    for r in db.execute(
            "SELECT a.work_id, a.source, a.source_record_id, a.last_pass, a.evidence_kind, a.via, "
            "w.doi, w.title, w.year FROM claim_authorship a JOIN work w ON w.id=a.work_id "
            "WHERE a.person_id=?", (person_id,)):
        if r["work_id"] in ex.works or (r["source"], r["via"]) in ex.via:
            continue                    # the person's own correction, accepted by staff
        e = out.setdefault(r["work_id"], {"doi": r["doi"], "title": r["title"], "year": r["year"],
                                          "sources": {}, "stale": {}, "records": {}})
        e["sources"][r["source"]] = r["evidence_kind"]
        e["records"][r["source"]] = r["source_record_id"]
        if current is not None and r["last_pass"] < current:
            e["stale"][r["source"]] = r["last_pass"]
    q = {r["work_id"] for r in db.execute("SELECT DISTINCT work_id FROM quarantine WHERE status IN "
                                          "('open', 'kept') AND work_id IS NOT NULL")}
    for wid, e in out.items():
        e["quarantined"] = wid in q
    return out


def _vouched(e: dict) -> str:
    """Which libraries list this person on this paper, as of their last pass."""
    live = sorted(s for s in e["sources"] if s not in e["stale"])
    parts = ["in both libraries" if len(live) == 2 else
             f"{SOURCE_NAME[live[0]]} only" if live else "no library lists it now"]
    for s, p in sorted(e["stale"].items()):
        parts.append(f"the {SOURCE_NAME[s]} stopped listing it after pass {p}")
    return "; ".join(parts)


def _footer(constructed: bool) -> list[str]:
    return (["", "Constructed data: every person, institution and paper on this portal is invented."]
            if constructed else [])


def _curated(i) -> str:
    if i["evidence_kind"] != "library-curated":
        return i["evidence_kind"]
    return (f"library-curated: asserted by {i['asserted_by']}" + (f" on {i['asserted_on']}" if i["asserted_on"]
            else "") + "; one source, not a verification")


def _name_only(db, coauthors: set) -> int:
    """Co-author records with no identifier at all: a name as deposited."""
    if not coauthors:
        return 0
    return db.execute(
        f"SELECT count(*) FROM person p WHERE p.id IN ({','.join('?' * len(coauthors))}) AND NOT EXISTS "
        "(SELECT 1 FROM claim_identifier i WHERE i.person_id=p.id)", tuple(coauthors)).fetchone()[0]


def _name_only_sentence(n: int) -> str:
    # Unjoined entries can only overstate people, never understate them,
    # and a reader takes a number as people (the library, 11-11).
    if not n:
        return ""
    return (f"{n} of these {'is a' if n == 1 else 'are'} name-only "
            f"entr{'y' if n == 1 else 'ies'}, linked to nothing"
            + (f": {n} entries, which may be fewer than {n} people." if n > 1 else "."))


def person_summary(db, who: str, link_base: str = "", constructed: bool = False,
                   role: str = "compliance") -> tuple[str, int]:
    e = find_roster(db, who)
    pid = e["person_id"]
    current = _person_pass(db, pid)
    out = [f"{e['name']} ({e['email']}), {e['department'] or 'no department'}, "
           f"{e['college'] or 'no college'}."]
    if not e["active"]:
        out.append("Not active on the roster: passes skip this person.  What is on file stays "
                   "until the separation rule says otherwise.")

    # Identity.
    ex = exclusions.of(db, pid)
    ids = [i for i in db.execute("SELECT id, scheme, value, source, evidence_kind, asserted_by, asserted_on "
                                 "FROM claim_identifier WHERE person_id=? ORDER BY scheme, source", (pid,))
           if i["id"] not in ex.claims]
    cands = db.execute("SELECT count(*) FROM identity_candidate WHERE person_id=? AND status='open'",
                       (pid,)).fetchone()[0]
    settled = next((i for i in ids if i["scheme"] == "orcid" and i["source"] in ("staff", "self")), None)
    if e["orcid"] or settled:
        how = ("from the roster" if e["orcid"] else "confirmed by staff" if settled["source"] == "staff" else
               "supplied by the person, and the campus library's profile under it carries their name")
        line = [f"Identity: ORCID {e['orcid'] or settled['value']} ({how})."]
        for i in ids:
            if i["scheme"] == "campus":
                line.append(f"Campus library profile {i['value']} ({_curated(i)}).")
            elif i["scheme"] == "consortium-cluster":
                line.append(f"Consortium author cluster {i['value']} "
                            f"({'claimed by the author' if i['evidence_kind'] == 'self-reported' else 'algorithmic: the library matched it, nobody confirmed it'}).")
        out.append("  ".join(line))
    else:
        out.append(f"Identity not settled: the roster gives a name and no identifier, so the pass "
                   f"gathered {cands} candidate identit{'y' if cands == 1 else 'ies'} and stopped for "
                   "a person.  Nothing is filed for this person until one is confirmed.")
    if cands and e["orcid"]:
        out.append(f"{cands} candidate identit{'y' if cands == 1 else 'ies'} in one library still wait on a person.")

    # Affiliation history (self-reported spans).
    spans = db.execute(
        "SELECT s.id, s.start_year, s.end_year, s.source, s.evidence_kind, s.asserted_by, s.asserted_on, i.name, "
        "i.country FROM claim_affiliation_span s JOIN institution i ON i.id=s.institution_id "
        "WHERE s.person_id=? ORDER BY s.start_year", (pid,)).fetchall()
    spans = [s for s in spans if s["id"] not in ex.spans]
    if spans:
        out.append("Affiliations: " + "; ".join(
            f"{s['name']} ({s['country']}), {s['start_year'] or '?'}–{s['end_year'] or 'present'} "
            f"[{SOURCE_NAME[s['source']]}, {_curated(s)}]" for s in spans) + ".")

    works = _works(db, pid, current)
    if not works:
        if e["orcid"] and current is not None:
            out.append(f"Nothing on file: neither library holds a paper by this person as of pass {current}.  "
                       "That is an empty record, not an error.")
        elif e["orcid"]:
            out.append("No pass has reached this person yet.")
    else:
        both = sum(1 for w in works.values() if {"campus", "consortium"} <= set(w["sources"]))
        conly = sum(1 for w in works.values() if set(w["sources"]) == {"campus"})
        konly = sum(1 for w in works.values() if set(w["sources"]) == {"consortium"})
        stale = sum(1 for w in works.values() if w["stale"])
        coauthors = {r[0] for r in db.execute(
            "SELECT DISTINCT a.person_id FROM claim_authorship a WHERE a.work_id IN "
            f"({','.join('?' * len(works))}) AND a.person_id<>?", (*works, pid))}
        nameonly = _name_only_sentence(_name_only(db, coauthors))
        out.append(f"Papers: {len(works)} ({both} in both libraries, {conly} campus library only, "
                   f"{konly} consortium library only).  Co-author records: {len(coauthors)}."
                   + (f"  {nameonly}" if nameonly else "")
                   + (f"  {stale} paper{'s' * (stale != 1)} a library has stopped listing under this person."
                      if stale else ""))

    # Waiting on a person.
    conf = db.execute("SELECT count(*) FROM conflict WHERE person_id=? AND status='open'", (pid,)).fetchone()[0]
    q = sum(1 for w in works.values() if w["quarantined"])
    chk = db.execute(
        "SELECT count(*) FROM institution_check k JOIN claim_work_affiliation c ON c.id=k.claim_id "
        "WHERE k.status='open' AND c.work_id IN (SELECT work_id FROM claim_authorship WHERE person_id=?)",
        (pid,)).fetchone()[0]
    if role == "compliance":
        # The library doesn't see compliance's review marks or its decisions
        # in progress (researchnet-spec.md, "Who may use it").
        if conf or q or chk:
            out.append(f"Waiting on a person: {conf} conflict{'s' * (conf != 1)}, {q} quarantined "
                       f"record{'s' * (q != 1)}, {chk} institution check{'s' * (chk != 1)} on this "
                       "person's papers.")
        # Compliance made the lookups a hold covers, and needs to know not to
        # mention them (counsel, section 2).  The library sees no hold.
        from .notice import release_of
        now = D_now()
        held: dict = {}
        for a in db.execute("SELECT at FROM audit_log WHERE subject_person_id=? AND outcome='answered' AND "
                            "role IN ('compliance','library')", (pid,)):
            r = release_of(db, pid, a["at"])
            if r and r > now:
                held[r] = held.get(r, 0) + 1
        for r, n in sorted(held.items()):
            h = db.execute("SELECT handle FROM lookup_hold WHERE person_id=? AND coalesce(lifted_at, ends)=?",
                           (pid, r)).fetchone()
            # Counsel's words (staff-portal-counsel.md, section 2): in a chat the
            # officer is "the person", and "don't mention it" invites a denial.
            out.append(f"Held: {n} lookup entr{'y' if n == 1 else 'ies'} on this record, under hold "
                       f"{h['handle'] if h else '?'}, shown to the faculty member from {r[:10]}.  "
                       f"{'This entry is' if n == 1 else 'These entries are'} held.  Do not tell the faculty "
                       f"member about {'it' if n == 1 else 'them'}.  If they ask whether anyone has looked, give the notice's standing "
                       "sentence and nothing more.  Never say no one has.")
        rv = db.execute("SELECT reviewed_by, at FROM review WHERE person_id=? ORDER BY id DESC LIMIT 1",
                        (pid,)).fetchone()
        out.append(f"Last reviewed: {rv['at'][:10]} by {rv['reviewed_by']}." if rv else
                   "Last reviewed: never.")
    accepted = _accepted_corrections(db, pid, link_base)
    if accepted:
        lead = (f"Corrections applied: {ex.count} line{'s' * (ex.count != 1)} of this record "
                f"{'is' if ex.count == 1 else 'are'} left out because staff accepted the faculty member's own "
                "correction.  The sources still say what they said." if ex.count else
                "Corrections accepted, none applied yet.")
        out.append(lead + "  Each accepted correction, with the decision that withdrawing it undoes:")
        out += accepted
    out.append(_age(db))
    return "\n".join(out + _footer(constructed)), pid


def _accepted_corrections(db, pid: int, link_base: str) -> list[str]:
    from .review import target_line
    out = []
    for r in db.execute("SELECT c.id, c.target_kind, c.ref, d.id AS did, d.decided_by, d.at, "
                        "(SELECT count(*) FROM exclusion x WHERE x.decision_id=d.id) AS applied "
                        "FROM correction c JOIN decision d ON d.item_kind='correction' AND d.item_id=c.id "
                        "AND d.withdrawn_at IS NULL WHERE c.person_id=? AND c.status='accepted' ORDER BY c.id",
                        (pid,)):
        what = target_line(db, r["target_kind"], json.loads(r["ref"]), link_base, short=True)
        out.append(f"- F{r['id']}: {what} · {'applied' if r['applied'] else 'accepted, not yet applied'} · "
                   f"decision D{r['did']} by {r['decided_by']} on {r['at'][:10]}")
    return out


# A page of the co-author table.  One paper with two hundred authors (L19)
# made an unfiltered answer 64,000 characters, which crowds a chat's whole
# context budget; a page says what it left out and how to get it.
PAGE_ROWS = 25          # 40 rows copied with one wrong cell in 2 runs of 4 (second run)
PAGE_CHARS = 16000
LINKS = 3


def same_name(a: str | None, b: str | None) -> bool:
    """Exact, after folding case, width and spacing.  Never closer than that:
    two similar names are two people until a person says otherwise."""
    f = lambda x: " ".join(unicodedata.normalize("NFKC", x or "").casefold().split())  # noqa: E731
    return bool(f(a)) and f(a) == f(b)


def ordered_rows(db, pid: int, works: dict, place: str = "", from_year: int | None = None,
                 to_year: int | None = None, institution_id: str | None = None) -> list[tuple[int, dict]]:
    """The co-author table's rows, most shared papers first.  `institution_id`
    keeps only affiliations resolved to that authority entry, as `place`
    keeps only those in a place; an unresolved one is never guessed in."""
    narrowed = bool(place or institution_id)
    rows: dict[int, dict] = {}
    gone = exclusions.of(db, pid).pairs
    for wid, w in works.items():
        if from_year and (w["year"] or 0) < from_year:
            continue
        if to_year and (w["year"] or 9999) > to_year:
            continue
        for a in db.execute(
                "SELECT a.person_id, a.source, a.evidence_kind, p.display_name, p.withdrawn_at FROM claim_authorship a "
                "JOIN person p ON p.id=a.person_id WHERE a.work_id=? AND a.person_id<>?", (wid, pid)):
            if (a["person_id"], wid) in gone:
                continue
            affs = db.execute(
                "SELECT c.source, c.evidence_kind, c.accepted, c.raw_string, c.institution_id, i.name, i.country "
                "FROM claim_work_affiliation c LEFT JOIN institution i ON i.id=c.institution_id "
                "WHERE c.work_id=? AND c.person_id=?", (wid, a["person_id"])).fetchall()
            insts = {}
            for f in affs:
                if f["accepted"]:
                    key = f"{f['name']} ({f['country']}, {regions.region_of(f['country'])[0]})"
                    if place and not regions.matches(f["country"], place):
                        continue
                    if institution_id and f["institution_id"] != institution_id:
                        continue
                else:
                    if narrowed:
                        continue
                    key = "an affiliation not matched to an institution (waiting on a person)"
                insts.setdefault(key, set()).add(f"{SOURCE_NAME[f['source']]}, {f['evidence_kind']}")
            if narrowed and not insts:
                continue
            r = rows.setdefault(a["person_id"], {"name": a["display_name"], "insts": {}, "works": set(),
                                                 "ident": set(), "withdrawn": bool(a["withdrawn_at"])})
            for k, v in insts.items():
                r["insts"].setdefault(k, set()).update(v)
            r["works"].add(wid)
            r["ident"].add(a["evidence_kind"])
    return sorted(rows.items(), key=lambda kv: (-len(kv[1]["works"]), kv[1]["name"], kv[0]))


def collaborators(db, who: str, place: str = "", from_year: int | None = None,
                  to_year: int | None = None, link_base: str = "",
                  constructed: bool = False, role: str = "compliance",
                  offset: int = 0, coauthor: str = "", institution: str = "") -> tuple[str, int]:
    e = find_roster(db, who)
    pid = e["person_id"]
    iid = iname = None
    if (institution or "").strip():
        from .rollup import _institution          # declines a name the authority file doesn't hold
        iid = _institution(db, institution)
        iname = db.execute("SELECT name FROM institution WHERE id=?", (iid,)).fetchone()[0]
    if place and len(place.strip()) != 2 and place.strip().casefold() not in {
            n.casefold() for r in regions.M49.values() for n in r}:
        return (f"'{place}' isn't a region I know.  Use a UN M49 region (Africa, Americas, Asia, "
                "Europe, Oceania), a sub-region such as Western Europe, or a two-letter country code."), pid
    current = _person_pass(db, pid)
    works = _works(db, pid, current)
    if not works:
        return person_summary(db, who, link_base, constructed, role)[0], pid
    ordered = ordered_rows(db, pid, works, place, from_year, to_year, iid)
    asked = " ".join((coauthor or "").split())[:120]
    if asked:
        # Matched by code, exactly, over the whole table: a model reading a
        # page answered "yes" with a similarly named person's row (RN20).
        ordered = [(k, r) for k, r in ordered if same_name(r["name"], asked)]
        if not ordered:
            from .rollup import _institution
            try:
                as_inst = _institution(db, asked)
            except Exception:
                as_inst = None
            if as_inst:
                name = db.execute("SELECT name FROM institution WHERE id=?", (as_inst,)).fetchone()[0]
                return (f"{asked} is an institution in the authority file ({name}), not a person, and "
                        "`coauthor` matches people's names.  To ask whether "
                        f"{e['name']} shares papers with anyone there, ask with institution set to it.  "
                        "Nothing was checked by this call."), pid
            filt = " under these filters" if place or from_year or to_year or iid else ""
            return (f"No co-author record of {e['name']} carries the name {asked}{filt}.  This checked every "
                    "co-author record, not one page.  Names are matched exactly, and a record with a similar "
                    f"name is a different person until staff decide otherwise.  {_age(db)}"
                    + "\n".join(_footer(constructed))), pid
    rows = dict(ordered)
    if not rows:
        where = (f" at institutions in {place}" if place else "") + (f" at {iname}" if iname else "")
        span = (f" between {from_year or 'the start'} and {to_year or 'now'}"
                if from_year or to_year else "")
        return (f"{e['name']} has no co-authors{where}{span} on file.  {_age(db)}"
                + "\n".join(_footer(constructed))), pid

    ids_by_person = {}
    for r in db.execute(f"SELECT person_id, scheme, source FROM claim_identifier WHERE person_id IN "
                        f"({','.join('?' * len(rows))})", tuple(rows)):
        ids_by_person.setdefault(r["person_id"], set()).add((r["scheme"], r["source"]))

    title = f"Co-authors of {e['name']}" + (f" named {asked}" if asked else "")
    if place:
        title += f" at institutions in {place}"
    if iname:
        title += f" at {iname}"
    if from_year or to_year:
        title += f", papers {from_year or '…'}–{to_year or '…'}"
    nameonly = _name_only_sentence(_name_only(db, set(rows)))
    offset = max(0, int(offset or 0))
    if offset and offset >= len(ordered):
        return (f"{title}: {len(ordered)} co-author records, so there is nothing from row {offset + 1} on.  "
                + _age(db) + "\n".join(_footer(constructed))), pid
    out = [title + f": {len(rows)} co-author records, most shared papers first."
           + (f"  {nameonly}" if nameonly else ""), "",
           "| co-author | identity | institution on the shared papers (country, region) [source, evidence] | shared papers |",
           "|---|---|---|---|"]
    shown_rows, size = 0, 0
    for cpid, r in ordered[offset:]:
        if shown_rows >= PAGE_ROWS or size >= PAGE_CHARS:
            break
        shown_rows += 1
        ids = ids_by_person.get(cpid, set())
        if r["withdrawn"]:
            ident = "withdrawn at the author's request: name and institutions removed, the paper stays"
        elif any(s == "orcid" for s, _ in ids):
            ident = "ORCID on a paper"
        elif any(s == "consortium-cluster" for s, _ in ids):
            ident = "algorithmic (a library's author cluster), unconfirmed"
        else:
            ident = "name only, as deposited; not linked to any other record"
        insts = "; ".join(f"{k} [{'; '.join(sorted(v))}]" for k, v in sorted(r["insts"].items())) or "none listed"
        held, plain = [], []
        for wid in sorted(r["works"], key=lambda x: (works[x]["year"] or 0, x)):
            w = works[wid]
            src = next(iter(w["records"]))
            link = _link(link_base, w["doi"], src, w["records"][src])
            if w["quarantined"]:
                held.append(f"{link} (quarantined: shown by link only)")
            else:
                plain.append(f"{link} ({w['year'] or 'no year'}; {_vouched(w)})")
        # A quarantined paper is always listed: folded into "and N more" it
        # would be out of reach.
        rest = len(plain) - LINKS
        shown = "; ".join(held + plain[:LINKS]) + (
            f"; and {rest} more, none of them quarantined" if rest > 0 else "")
        line = f"| {r['name']} | {ident} | {insts} | {len(held) + len(plain)}: {shown} |"
        size += len(line)
        out.append(line)
    end = offset + shown_rows
    if end < len(ordered):
        out += ["", f"Rows {offset + 1} to {end} of {len(ordered)}; {len(ordered) - end} more not shown.  "
                    f"Ask again with offset {end} for the next rows, or narrow by place or years."]
    out += ["", _age(db)]
    return "\n".join(out + _footer(constructed)), pid
