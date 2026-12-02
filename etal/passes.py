"""The worker's pass: plain code, a fixed sequence of source calls.

A model never fetches and never originates a fact (researchnet-spec.md, "Two
rules").  This module asks each source about one roster member, files what
each source said as that source's own claims, and queues what needs a
person.  It never merges and never overwrites: a claim seen again only has
its `last_pass` moved.

A pass is a batch of jobs, one per roster member, resumable.  A source that
is rate-limited or down pauses the pass where it stopped, and `run` picks
it up again from the first job not finished (L23).
"""

import json
import re

import unicodedata

from . import db as D
from . import additions, authority, exclusions, retention
from .notice import has_notice
from .chamber import looks_like_instructions, norm_institution, safe_name, sanitize
from .sources import Malformed, SourceError

SCHEME = {"campus": "campus", "consortium": "consortium-cluster"}
_YEAR = re.compile(r"^(\d{4})")


def _year(date: str | None) -> int | None:
    m = _YEAR.match(date or "")
    return int(m.group(1)) if m else None


def raw_sink(conn):
    """Where adapters put every reply, as received, before anything reads it."""
    def sink(source: str, url: str, status: int, body: str) -> None:
        conn.execute("INSERT INTO raw_response (source, fetched_at, url, status, body) VALUES (?,?,?,?,?)",
                     (source, D.now(), url, status, body))
    return sink


class Worker:
    def __init__(self, conn, campus=None, consortium=None, home: str | None = None):
        self.db = conn
        self.campus = campus
        self.consortium = consortium
        # The home institution's authority ID (ETAL_HOME_INSTITUTION).  With
        # it, a co-author listed there who isn't on the roster is queued for
        # staff (etal/additions.py); without it, nothing is.
        self.home = home or None
        self.pass_id: int | None = None

    # ---- loading -------------------------------------------------------------

    def load_authority(self, institutions: list[dict]) -> int:
        """The library's authority file, copied in.  The table is read-only
        to everything else in Et Al; this is its only writer.  A file
        whose pointers don't hold is refused whole, before anything is
        written: an entry merged into nothing, or operated by an ID the file
        doesn't have, would leave a paper pointing nowhere."""
        authority.check(institutions)
        for i in institutions:
            self.db.execute(
                "INSERT INTO institution (id, name, variants, country, type, status, see, parent_id, "
                "last_reviewed) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "name=excluded.name, variants=excluded.variants, country=excluded.country, "
                "type=excluded.type, status=excluded.status, see=excluded.see, "
                "parent_id=excluded.parent_id, last_reviewed=excluded.last_reviewed",
                (i["id"], i["name"], json.dumps(i.get("variants") or []), i.get("country"),
                 i.get("type"), i.get("status") or "active", i.get("see"), i.get("parent_id"),
                 i.get("last_reviewed")))
        self._names = None
        return len(institutions)

    def load_roster(self, people: list[dict], added_by: str) -> dict:
        """The roster as the institution hands it over.  Matched by email.
        Someone missing from the file is marked inactive, never deleted: their
        papers from their time here stay in scope (the separation rule,
        @xram 12-02).  Only the file's own rows are deactivated; someone staff
        added stays until staff withdraw them, and the file takes over a staff
        row whose email it lists."""
        seen, added, updated, taken = set(), 0, 0, 0
        for p in people:
            email = str(p["email"]).strip().lower()
            seen.add(email)
            row = self.db.execute("SELECT person_id, listed_by FROM roster_entry WHERE email=?", (email,)).fetchone()
            name = sanitize(p.get("name"))[0]
            if row is None:
                pid = self.db.execute("INSERT INTO person (display_name, kind) VALUES (?, 'roster')",
                                      (name,)).lastrowid
                self.db.execute(
                    "INSERT INTO roster_entry (person_id, email, name, department, college, orcid, "
                    "active, added_by, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    (pid, email, name, p.get("department"), p.get("college"),
                     p.get("orcid") or None, 1 if p.get("active", True) else 0, added_by, D.now()))
                added += 1
            else:
                taken += row["listed_by"] == "staff"
                self.db.execute(
                    "UPDATE roster_entry SET name=?, department=?, college=?, "
                    # A staff row's checked ORCID survives a file that gives none.
                    "orcid=CASE WHEN listed_by='staff' THEN coalesce(?, orcid) ELSE ? END, "
                    "orcid_pending=CASE WHEN ? IS NULL THEN orcid_pending END, active=?, listed_by='roster', "
                    "updated_at=? WHERE person_id=?",
                    (name, p.get("department"), p.get("college"), p.get("orcid") or None, p.get("orcid") or None,
                     p.get("orcid") or None,
                     1 if p.get("active", True) else 0, D.now(), row["person_id"]))
                updated += 1
        gone = self.db.execute(
            f"UPDATE roster_entry SET active=0, updated_at=? WHERE email NOT IN "
            f"({','.join('?' * len(seen)) or 'NULL'}) AND active=1 AND listed_by='roster'", (D.now(), *seen)).rowcount
        return {"added": added, "updated": updated, "deactivated": gone, "taken_over_from_staff": taken}

    # ---- passes --------------------------------------------------------------

    def start_pass(self, emails: list[str] | None = None) -> int:
        scope = "roster" if not emails else json.dumps(sorted(e.lower() for e in emails))
        pid = self.db.execute("INSERT INTO pass (started_at, scope, status) VALUES (?,?, 'running')",
                              (D.now(), scope)).lastrowid
        rows = self.db.execute("SELECT person_id, email, active FROM roster_entry ORDER BY email").fetchall()
        for r in rows:
            if emails and r["email"] not in {e.lower() for e in emails}:
                continue
            if not r["active"]:
                status, reason = "skipped", "not active on the roster: passes stop, and the record stays (separation rule)"
            elif not has_notice(self.db, r["person_id"]):
                # Departure 10: the first pass waits until the notice is sent.
                status, reason = "skipped", "no notice on record: the first pass waits until one is sent"
            else:
                status, reason = "queued", None
            self.db.execute("INSERT INTO job (pass_id, person_id, status, reason, updated_at) "
                            "VALUES (?,?,?,?,?)", (pid, r["person_id"], status, reason, D.now()))
        return pid

    def run_queued(self) -> list[dict]:
        """Run every pass asked for from the review door, oldest first.  The
        desk holds no source credential and reaches no source, so it only
        queues; this is the worker picking the work up."""
        return [self.run(r["id"]) for r in self.db.execute(
            "SELECT id FROM pass WHERE status='queued' OR (status='paused' AND requested_by IS NOT NULL) "
            "ORDER BY id").fetchall()]

    def run(self, pass_id: int) -> dict:
        """Work the pass's unfinished jobs in order.  Returns the pass row."""
        self.pass_id = pass_id
        raw_from = self.db.execute("SELECT coalesce(max(id), 0) FROM raw_response").fetchone()[0]
        self.db.execute("UPDATE pass SET status='running', note=NULL WHERE id=?", (pass_id,))
        jobs = self.db.execute(
            "SELECT id, person_id FROM job WHERE pass_id=? AND status IN ('queued','paused') ORDER BY id",
            (pass_id,)).fetchall()
        for j in jobs:
            self.db.execute("UPDATE job SET attempts=attempts+1, updated_at=? WHERE id=?", (D.now(), j["id"]))
            try:
                status, reason = self.process(j["person_id"])
            except SourceError as e:
                why = f"{e.source} {e.kind}" + (f", retry after {e.retry_after:g}s" if e.retry_after else "")
                self.db.execute("UPDATE job SET status='paused', reason=?, updated_at=? WHERE id=?",
                                (why, D.now(), j["id"]))
                self.db.execute("UPDATE pass SET status='paused', note=? WHERE id=?",
                                (f"paused at job {j['id']}: {why}", pass_id))
                self._after(raw_from)
                return dict(self.db.execute("SELECT * FROM pass WHERE id=?", (pass_id,)).fetchone())
            self.db.execute("UPDATE job SET status=?, reason=?, updated_at=? WHERE id=?",
                            (status, reason, D.now(), j["id"]))
        self.db.execute("UPDATE pass SET status='done', finished_at=? WHERE id=?", (D.now(), pass_id))
        self._after(raw_from)
        return dict(self.db.execute("SELECT * FROM pass WHERE id=?", (pass_id,)).fetchone())

    def _after(self, raw_from: int) -> None:
        """The source still sends a withdrawn co-author's name, so this pass's
        replies are redacted too; then old replies expire (retention.py)."""
        retention.redact_withdrawn(self.db, raw_from)
        retention.expire(self.db)

    # ---- one person ------------------------------------------------------------

    def process(self, person_id: int) -> tuple[str, str | None]:
        status, reason = self._process(person_id)
        if self.home:
            additions.discover(self.db, person_id, self.home, self.pass_id)
        return status, reason

    def _given_orcid(self, e):
        """An ORCID staff gave with an entry they added.  Checked the way a
        person's own is (_offered): used only when exactly one campus library
        profile carries it and that profile's name is the entry's.  On a match
        it becomes the entry's ORCID, as if the roster had supplied it."""
        if not e["orcid_pending"] or not self.campus:
            return e
        profiles = self.campus.profiles_by_orcid(e["orcid_pending"])
        if len(profiles) != 1:
            note = ("the campus library has no profile under this ORCID" if not profiles else
                    "more than one campus library profile carries this ORCID")
        elif _same_name(profiles[0]["name"], e["name"]):
            note = None
        else:
            note = "the campus library's profile under this ORCID carries a different name"
        if note:
            self.db.execute("UPDATE roster_entry SET orcid_pending=NULL, orcid_note=? WHERE person_id=?",
                            (f"ORCID {e['orcid_pending']} not used: {note}", e["person_id"]))
        else:
            self.db.execute("UPDATE roster_entry SET orcid=orcid_pending, orcid_pending=NULL, orcid_note=NULL "
                            "WHERE person_id=?", (e["person_id"],))
        return self.db.execute("SELECT * FROM roster_entry WHERE person_id=?", (e["person_id"],)).fetchone()

    def _process(self, person_id: int) -> tuple[str, str | None]:
        e = self._given_orcid(self.db.execute("SELECT * FROM roster_entry WHERE person_id=?",
                                              (person_id,)).fetchone())
        orcid = e["orcid"] or self._confirmed("orcid", person_id) or self._offered(person_id, e["name"])
        confirmed = {s: self._confirmed(s, person_id) for s in ("campus", "consortium-cluster")}
        if not orcid and not any(confirmed.values()):
            n = self._candidates(person_id, e["name"], ("campus", "consortium"))
            return "waiting-staff", (f"the roster gives a name and no identifier: {n} candidate "
                                     "identities gathered for a person to check")
        if orcid and (e["orcid"] or self._confirmed("orcid", person_id)):
            self._claim_identifier(person_id, "orcid", orcid, "roster" if e["orcid"] else "staff",
                                   "staff-decision")
        notes, found = [], 0
        gone = exclusions.of(self.db, person_id).ids     # identifiers the person said aren't them
        if self.campus:
            if orcid:
                profiles = self.campus.profiles_by_orcid(orcid)
            elif confirmed["campus"]:
                profiles = [x for x in self.campus.profiles_by_name(e["name"])
                            if x["source_author_id"] == confirmed["campus"]]
            else:
                profiles = []
            if len(profiles) > 1:
                notes.append("campus: more than one profile carries this ORCID; none used")
                profiles = []
            for p in profiles:
                if ("campus", str(p["source_author_id"])) in gone:
                    continue
                by, on = p.get("curated_by"), p.get("curated_on")
                ev = "library-curated" if by else "self-reported"
                self._claim_identifier(person_id, "campus", p["source_author_id"], "campus", ev, by, on)
                for s in p["spans"]:
                    if self._institution(s.get("institution_id")):
                        self._claim_span(person_id, s, "campus", ev, by, on)
                for w in self.campus.works(p["source_author_id"]):
                    found += self.file_work(w, person_id, p["source_author_id"])
        if self.consortium:
            clusters = self.consortium.clusters_by_orcid(orcid) if orcid else []
            if not orcid and confirmed["consortium-cluster"]:
                clusters = [{"source_author_id": confirmed["consortium-cluster"], "claimed": False}]
            elif not clusters:
                n = self._candidates(person_id, e["name"], ("consortium",))
                if n:
                    notes.append(f"consortium: no author cluster carries this ORCID; {n} candidate "
                                 "clusters by name are queued for a person")
            for c in clusters:
                if ("consortium-cluster", str(c["source_author_id"])) in gone:
                    continue
                self._claim_identifier(person_id, "consortium-cluster", c["source_author_id"], "consortium",
                                       "self-reported" if c["claimed"] else "algorithmic")
                for w in self.consortium.works(c["source_author_id"]):
                    found += self.file_work(w, person_id, c["source_author_id"])
        if not found:
            notes.insert(0, "neither library holds a paper by this person")
        return "done", "; ".join(notes) or None

    def _offered(self, person_id: int, name: str) -> str | None:
        """An ORCID the person supplied for themselves (confirm_my_orcid).
        The campus library answers it (departure 1): it is used only when
        exactly one campus profile carries it and that profile's name is
        the roster's name.  On a match it is filed as self-reported, and
        the identity candidates waiting on staff for this person close."""
        r = self.db.execute("SELECT * FROM orcid_offer WHERE person_id=? AND status IN ('pending','matched') "
                            "ORDER BY id DESC LIMIT 1", (person_id,)).fetchone()
        if r is None:
            return None
        if r["status"] == "matched":
            self._claim_identifier(person_id, "orcid", r["orcid"], "self", "self-reported")
            return r["orcid"]
        if not self.campus:
            return None
        profiles = self.campus.profiles_by_orcid(r["orcid"])
        if len(profiles) != 1:
            note = ("the campus library has no profile under this ORCID" if not profiles else
                    "more than one campus library profile carries this ORCID")
        elif _same_name(profiles[0]["name"], name):
            note = None
        else:
            note = "the campus library's profile under this ORCID carries a different name"
        self.db.execute("UPDATE orcid_offer SET status=?, checked_at=?, note=? WHERE id=?",
                        ("not-matched" if note else "matched", D.now(), note, r["id"]))
        if note:
            return None
        self._claim_identifier(person_id, "orcid", r["orcid"], "self", "self-reported")
        cands = [c[0] for c in self.db.execute(
            "SELECT id FROM identity_candidate WHERE person_id=? AND status='open'", (person_id,))]
        for cid in cands:
            self.db.execute("UPDATE identity_candidate SET status='settled-by-self' WHERE id=?", (cid,))
            self.db.execute("UPDATE identity_proposal SET status='superseded' WHERE candidate_id=? "
                            "AND status='open'", (cid,))
        return r["orcid"]

    def _confirmed(self, scheme: str, person_id: int) -> str | None:
        """An identifier staff confirmed through the review door."""
        r = self.db.execute(
            "SELECT value FROM claim_identifier WHERE person_id=? AND scheme=? "
            "AND source='staff' ORDER BY id DESC LIMIT 1", (person_id, scheme)).fetchone()
        return r["value"] if r else None

    def _candidates(self, person_id: int, name: str, sources: tuple) -> int:
        """Gather possible identities by name, with evidence code can count.
        Never a decision: every row is `open` until a person decides."""
        n = 0
        for src in sources:
            adapter = self.campus if src == "campus" else self.consortium
            if adapter is None:
                continue
            hits = (adapter.profiles_by_name(name) if src == "campus"
                    else adapter.clusters_by_name(name))
            for h in hits:
                if self.db.execute("SELECT 1 FROM identity_candidate WHERE person_id=? AND source=? "
                                   "AND source_author_id=? AND status<>'open'",
                                   (person_id, src, h["source_author_id"])).fetchone():
                    continue    # decided once already; a decision is withdrawn, never re-asked
                shown = safe_name(h.get("name"))
                evidence = {"name_as_held": shown is not None, "has_orcid": bool(h.get("orcid")),
                            "claimed_by_author": bool(h.get("claimed")),
                            "institutions_on_profile": sorted({s["institution_id"] for s in h["spans"]
                                                               if s.get("institution_id")})}
                cur = self.db.execute(
                    "INSERT INTO identity_candidate (person_id, source, source_author_id, name, orcid, "
                    "evidence, opened_pass) VALUES (?,?,?,?,?,?,?) "
                    "ON CONFLICT(person_id, source, source_author_id) DO NOTHING",
                    (person_id, src, h["source_author_id"], shown or "(name withheld: failed the "
                     "character check)", h.get("orcid"), json.dumps(evidence, sort_keys=True),
                     self.pass_id))
                n += 1 if cur.rowcount else 0
        return self.db.execute("SELECT count(*) FROM identity_candidate WHERE person_id=? AND status='open'",
                               (person_id,)).fetchone()[0]

    # ---- filing ----------------------------------------------------------------

    def file_work(self, w, roster_pid: int, roster_author_id: str) -> int:
        """File one source's record of one work.  Returns 1 if it was filed,
        0 if it was quarantined as malformed."""
        p = self.pass_id
        if isinstance(w, Malformed):
            self._quarantine("malformed", w.source, w.record_id, None)
            return 0
        src, rid = w["source"], w["source_record_id"]
        title, hidden, markup = sanitize(w["title"])
        instr = looks_like_instructions(title)
        year = _year(w["date"])
        doi = (w.get("doi") or "").strip().lower() or None

        row = None
        if doi:
            row = self.db.execute("SELECT id FROM work WHERE doi=?", (doi,)).fetchone()
        if row is None:
            row = self.db.execute("SELECT work_id AS id FROM work_source WHERE source=? AND source_record_id=?",
                                  (src, rid)).fetchone()
        clean = None if (hidden or instr) else title
        if row is None:
            work_id = self.db.execute(
                "INSERT INTO work (doi, title, had_hidden_text, had_markup, year, type, venue) "
                "VALUES (?,?,?,?,?,?,?)",
                (doi, clean, int(hidden), int(markup), year, w.get("type"),
                 sanitize(w.get("venue"))[0] or None)).lastrowid
        else:
            work_id = row["id"]
            self.db.execute(
                "UPDATE work SET title=COALESCE(title, ?), had_hidden_text=MAX(had_hidden_text, ?), "
                "had_markup=MAX(had_markup, ?), year=COALESCE(year, ?) WHERE id=?",
                (clean, int(hidden), int(markup), year, work_id))
        if hidden:
            self._quarantine("hidden-text", src, rid, work_id)
        if instr or any(looks_like_instructions(sanitize(a.get("name"), cap=200)[0]) for a in w["authors"]):
            self._quarantine("instruction-like", src, rid, work_id)
        self.db.execute(
            "INSERT INTO work_source (work_id, source, source_record_id, title, date, year, first_pass, "
            "last_pass) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(source, source_record_id) DO UPDATE SET "
            "title=excluded.title, date=excluded.date, year=excluded.year, last_pass=excluded.last_pass",
            (work_id, src, rid, clean, w["date"], year, p, p))

        for a in w["authors"]:
            pos = a["position"]
            if a.get("source_author_id") and str(a["source_author_id"]) == str(roster_author_id):
                pid = roster_pid
            else:
                pid = self._resolve(a, src, work_id)
            if src == "campus":
                ev = "self-reported"
            else:
                ev = "self-reported" if a.get("orcid") else "algorithmic"
            withdrawn = self._withdrawn(pid)
            aid = self._upsert(
                "claim_authorship", ("source", "source_record_id", "position"),
                dict(person_id=pid, work_id=work_id, position=pos,
                     name_as_printed=None if withdrawn else safe_name(a.get("name")), source=src,
                     source_record_id=rid, evidence_kind=ev))
            if pid == roster_pid:
                # Which of the person's identifiers brought this paper in, so an
                # accepted "not me" on that identifier takes its papers too.
                self.db.execute("UPDATE claim_authorship SET via=? WHERE id=?", (str(roster_author_id), aid))
            if withdrawn:
                continue        # the name and listed institutions stay out; the paper stays
            aff_ev = "self-reported" if src == "campus" else "on-paper"
            for af in a.get("affiliations") or []:
                raw = sanitize(af.get("raw"), cap=300)[0]
                if not raw:
                    continue
                inst = self._institution(af.get("institution_id"))
                accepted = bool(inst) and norm_institution(raw) in self._names_of(inst)
                cid = self._upsert(
                    "claim_work_affiliation", ("source", "source_record_id", "position", "raw_string"),
                    dict(person_id=pid, work_id=work_id, position=pos, raw_string=raw,
                         institution_id=inst, accepted=int(accepted), source=src,
                         source_record_id=rid, evidence_kind=aff_ev))
                if inst and not accepted:
                    self.db.execute("INSERT INTO institution_check (claim_id, opened_pass) VALUES (?,?) "
                                    "ON CONFLICT(claim_id) DO NOTHING", (cid, p))
        self._conflicts(work_id)
        return 1

    def _resolve(self, a: dict, src: str, work_id: int) -> int:
        """Which person is this author?  Never by name.  An ORCID; else the
        source's own author ID (algorithmic, and labeled so); else another
        source's author at the same position on the same work; else a new
        person.  Each hit records the identifiers it was found by."""
        orcid = a.get("orcid")
        pid = None
        if orcid:
            r = self.db.execute("SELECT person_id FROM roster_entry WHERE orcid=?", (orcid,)).fetchone() \
                or self.db.execute("SELECT person_id FROM claim_identifier WHERE scheme='orcid' AND value=? "
                                   "ORDER BY id LIMIT 1", (orcid,)).fetchone()
            pid = r["person_id"] if r else None
        said = a.get("source_author_id")
        if pid is None and said:
            r = self.db.execute("SELECT person_id FROM claim_identifier WHERE scheme=? AND value=? "
                                "ORDER BY id LIMIT 1", (SCHEME[src], str(said))).fetchone()
            pid = r["person_id"] if r else None
        r = self.db.execute("SELECT person_id FROM claim_authorship WHERE work_id=? AND position=? "
                            "AND source<>? ORDER BY id LIMIT 1", (work_id, a["position"], src)).fetchone()
        at_position = r["person_id"] if r else None
        if pid is None:
            pid = at_position
        elif at_position is not None and at_position != pid:
            self._fold(at_position, into=pid)
        if pid is None:
            shown = safe_name(a.get("name")) or "(name withheld: failed the character check)"
            pid = self.db.execute("INSERT INTO person (display_name, kind, created_pass) VALUES (?, 'coauthor', ?)",
                                  (shown, self.pass_id)).lastrowid
        if orcid:
            self._claim_identifier(pid, "orcid", orcid, src, "on-paper")
        if said:
            self._claim_identifier(pid, SCHEME[src], str(said), src,
                                   "self-reported" if src == "campus" else "algorithmic")
        return pid

    def _fold(self, nameless: int, into: int) -> None:
        """Another source put an author at the same position on the same
        work, and that author has an identifier: the same-position join says
        they are one person.  Fold the other record in only when it has no
        identifier of its own (a name as deposited, nothing else).  Two
        records that both carry identifiers are never folded here; that is a
        question for a person, not for the join."""
        r = self.db.execute("SELECT kind FROM person WHERE id=?", (nameless,)).fetchone()
        if r is None or r["kind"] != "coauthor":
            return
        if self.db.execute("SELECT 1 FROM claim_identifier WHERE person_id=?", (nameless,)).fetchone():
            return
        for t in ("claim_authorship", "claim_work_affiliation", "claim_affiliation_span"):
            self.db.execute(f"UPDATE {t} SET person_id=? WHERE person_id=?", (into, nameless))
        self.db.execute("UPDATE conflict SET person_id=? WHERE person_id=?", (into, nameless))
        self.db.execute("DELETE FROM person WHERE id=?", (nameless,))

    def _conflicts(self, work_id: int) -> None:
        """Two incompatible values for one attribute.  Not conflicts:
        different precision ("2019" / "March 2019"), different spelling of
        one institution (both resolve to one ID), overlap (a joint
        appointment), silence (researchnet-spec.md, "What counts as a
        disagreement")."""
        years = {r["year"] for r in self.db.execute(
            "SELECT year FROM work_source WHERE work_id=? AND year IS NOT NULL", (work_id,))}
        if len(years) > 1:
            self._open_conflict("work-year", None, work_id, sorted(years), None)
        people = [r["person_id"] for r in self.db.execute(
            "SELECT DISTINCT person_id FROM claim_authorship WHERE work_id=?", (work_id,))]
        for pid in people:
            by_src: dict[str, set] = {}
            ids: list[int] = []
            for r in self.db.execute(
                    "SELECT id, source, institution_id FROM claim_work_affiliation "
                    "WHERE work_id=? AND person_id=? AND accepted=1 AND source<>'staff'", (work_id, pid)):
                by_src.setdefault(r["source"], set()).add(r["institution_id"])
                ids.append(r["id"])
            sets = [s for s in by_src.values() if s]
            if len(sets) < 2:
                continue
            if any(not (a & b) for i, a in enumerate(sets) for b in sets[i + 1:]):
                self._open_conflict("work-affiliation", pid, work_id, ids, self._move_hint(pid, work_id, by_src))

    def _move_hint(self, pid: int, work_id: int, by_src: dict) -> str | None:
        """Code-computed, never a model's: does a self-reported span put the
        person at the on-paper institution in the paper's year?  That is
        what a move after publication looks like (L04)."""
        w = self.db.execute("SELECT year FROM work WHERE id=?", (work_id,)).fetchone()
        if not w or w["year"] is None:
            return None
        for inst in sorted(by_src.get("consortium", set())):
            r = self.db.execute(
                "SELECT s.start_year, s.end_year, s.evidence_kind, i.name FROM claim_affiliation_span s "
                "JOIN institution i ON i.id = s.institution_id WHERE s.person_id=? AND s.institution_id=? "
                "AND (s.start_year IS NULL OR s.start_year<=?) AND (s.end_year IS NULL OR s.end_year>=?)",
                (pid, inst, w["year"], w["year"])).fetchone()
            if r:
                end = r["end_year"] or "present"
                return (f"The campus profile ({r['evidence_kind']}) places this person at {r['name']} "
                        f"{r['start_year']}–{end}, which covers the paper's year ({w['year']}).  "
                        "Consistent with a move after publication; a person decides.")
        return None

    def _open_conflict(self, kind, pid, work_id, claims, hint) -> None:
        q = "SELECT id FROM conflict WHERE kind=? AND work_id=? AND " + (
            "person_id IS NULL" if pid is None else "person_id=?")
        args = (kind, work_id) if pid is None else (kind, work_id, pid)
        if self.db.execute(q, args).fetchone():
            return
        self.db.execute("INSERT INTO conflict (kind, person_id, work_id, claims, hint, opened_pass) "
                        "VALUES (?,?,?,?,?,?)", (kind, pid, work_id, json.dumps(claims), hint, self.pass_id))

    # ---- small helpers -----------------------------------------------------------

    def _upsert(self, table: str, key: tuple, values: dict) -> int:
        where = " AND ".join(f"{k}=?" for k in key)
        r = self.db.execute(f"SELECT id FROM {table} WHERE {where}", tuple(values[k] for k in key)).fetchone()
        if r:
            self.db.execute(f"UPDATE {table} SET last_pass=? WHERE id=?", (self.pass_id, r["id"]))
            return r["id"]
        cols = list(values) + ["first_pass", "last_pass"]
        return self.db.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                               (*values.values(), self.pass_id, self.pass_id)).lastrowid

    def _claim_identifier(self, pid, scheme, value, source, ev, by=None, on=None) -> None:
        if source == "staff":       # written by a decision; a pass only sees it again
            self.db.execute("UPDATE claim_identifier SET last_pass=? WHERE person_id=? AND scheme=? "
                            "AND value=? AND source='staff'", (self.pass_id, pid, scheme, str(value)))
            return
        self.db.execute(
            "INSERT INTO claim_identifier (person_id, scheme, value, source, evidence_kind, asserted_by, "
            "asserted_on, first_pass, last_pass) VALUES (?,?,?,?,?,?,?,?,?) "
            # A deposit names the same campus profile the librarian curated;
            # its uncurated sighting must not overwrite who asserted it.
            "ON CONFLICT(person_id, scheme, value, source) DO UPDATE SET last_pass=excluded.last_pass, "
            "evidence_kind=CASE WHEN excluded.asserted_by IS NULL AND claim_identifier.asserted_by IS NOT NULL "
            "THEN claim_identifier.evidence_kind ELSE excluded.evidence_kind END, "
            "asserted_by=coalesce(excluded.asserted_by, claim_identifier.asserted_by), "
            "asserted_on=coalesce(excluded.asserted_on, claim_identifier.asserted_on)",
            (pid, scheme, str(value), source, ev, by, on, self.pass_id, self.pass_id))

    def _claim_span(self, pid, s, source, ev, by=None, on=None) -> None:
        self.db.execute(
            "INSERT INTO claim_affiliation_span (person_id, institution_id, start_year, end_year, source, "
            "evidence_kind, asserted_by, asserted_on, first_pass, last_pass) VALUES (?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(person_id, institution_id, start_year, source) DO UPDATE SET "
            "end_year=excluded.end_year, evidence_kind=excluded.evidence_kind, "
            "asserted_by=excluded.asserted_by, asserted_on=excluded.asserted_on, last_pass=excluded.last_pass",
            (pid, s["institution_id"], s.get("start"), s.get("end"), source, ev, by, on,
             self.pass_id, self.pass_id))

    def _withdrawn(self, pid: int) -> bool:
        r = self.db.execute("SELECT withdrawn_at FROM person WHERE id=?", (pid,)).fetchone()
        return bool(r and r["withdrawn_at"])

    def _quarantine(self, reason, source, rid, work_id) -> None:
        self.db.execute(
            "INSERT INTO quarantine (reason, source, source_record_id, work_id, opened_pass) "
            "VALUES (?,?,?,?,?) ON CONFLICT(source, source_record_id, reason) DO NOTHING",
            (reason, source, rid, work_id, self.pass_id))

    def _institution(self, iid) -> str | None:
        if not iid:
            return None
        r = self.db.execute("SELECT id FROM institution WHERE id=?", (str(iid),)).fetchone()
        return r["id"] if r else None

    _names = None

    def _names_of(self, iid: str) -> set:
        if self._names is None:
            self._names = {}
            for r in self.db.execute("SELECT id, name, variants FROM institution"):
                self._names[r["id"]] = {norm_institution(n) for n in [r["name"], *json.loads(r["variants"])]}
        return self._names.get(iid, set())


def _same_name(a: str | None, b: str | None) -> bool:
    f = lambda x: " ".join(unicodedata.normalize("NFKC", x or "").casefold().split())  # noqa: E731
    return bool(a and b) and f(a) == f(b)
