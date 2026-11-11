"""Seed + generator -> the two constructed libraries, rendered.

    python -m libraries.generator <seed.yaml> <render-dir>

The render is a pure function of the seed: one `random.Random(meta.seed)`,
every iteration over sorted keys, JSON written with sorted keys.  The same
seed always renders byte-identical files, so a test that passed yesterday
means the same thing today (docs/constructed-libraries.md, "Where the data
lives").

What it writes:
  authority.json                 the institution authority file
  campus/snapshot-<n>.json       the campus library, one file per snapshot
  consortium/snapshot-<n>.json   the consortium library, one file per snapshot
  roster.yaml                    Researchnet's roster, as the institution
                                 would hand it over (only what a roster holds)
  index.json                     planted case -> the identifiers it became,
                                 and person key -> identifiers.  For tests
                                 and for the operator; no service serves it.

The two libraries are rendered from one world but in two different shapes,
because they stand for two different kinds of catalog (the campus repository
and a consortium aggregator), and two adapters that differ are the reason
the adapter seam exists.
"""

import json
import random
import sys
from pathlib import Path

import yaml

from rn import authority

CONSTRUCTED = ("CONSTRUCTED DATA: every person, institution and paper here "
               "is invented.")

GIVEN = ["Ash", "Briar", "Cove", "Dell", "Fern", "Glen", "Haze", "Isle",
         "Juniper", "Kestrel", "Lark", "Moss", "Nim", "Oak", "Pike", "Quill",
         "Reed", "Sable", "Thorn", "Vale", "Wren", "Yew", "Alder", "Bramble",
         "Cedar", "Drift", "Ember", "Flint", "Gorse", "Heath"]
SURNAME = ["Example", "Placeholder", "Sample", "Fixture", "Specimen",
           "Standin", "Mockup", "Testcase"]
TITLE_A = ["Notes on", "A study of", "Toward", "Revisiting", "Measuring",
           "On the limits of", "A model of", "Evidence for", "Mapping",
           "Rethinking"]
TITLE_B = ["layered", "coupled", "sparse", "seasonal", "granular", "periodic",
           "open", "partial", "adaptive", "residual"]
TITLE_C = ["transport", "lattices", "archives", "membranes", "networks",
           "sediments", "catalysts", "surveys", "structures", "signals"]
VENUES = ["Example Letters", "Example Review", "Example Proceedings",
          "Example Journal of Physics", "Example Journal of Chemistry",
          "Example Journal of History", "Example Engineering Notes",
          "Example Nursing Quarterly"]
TYPES = ["article"] * 8 + ["proceedings-paper", "book-chapter"]


# ---- identifiers ------------------------------------------------------------

def orcid_check(digits15: str) -> str:
    """ISO 7064 MOD 11-2, the ORCID check character."""
    total = 0
    for d in digits15:
        total = (total + int(d)) * 2
    r = (12 - total % 11) % 11
    return "X" if r == 10 else str(r)


def make_orcid(rng: random.Random, block: str, taken: set) -> str:
    while True:
        body = block + "".join(str(rng.randrange(10)) for _ in range(15 - len(block)))
        full = body + orcid_check(body)
        o = "-".join(full[i:i + 4] for i in range(0, 16, 4))
        if o not in taken:
            taken.add(o)
            return o


# ---- the world ----------------------------------------------------------------

class World:
    def __init__(self, seed: dict):
        self.seed = seed
        m = seed["meta"]
        self.meta = m
        self.rng = random.Random(m["seed"])
        self.y0, self.y1 = m["years"]
        authority.check(seed["institutions"], home=m["home"])
        self.insts = {i["id"]: i for i in seed["institutions"]}
        self.home = m["home"]
        # Generated people sit at active institutions that print on papers:
        # not a merged entry, and not one listed only as a laboratory's operator.
        parents = {i.get("parent_id") for i in seed["institutions"]}
        self.outside = sorted(i for i, e in self.insts.items() if i != self.home
                              and (e.get("status") or "active") == "active" and i not in parents)
        self.people: dict[str, dict] = {}
        self._orcids: set = set()
        self._names = set()
        # A deployment's seed names its own journals; the neutral one uses ours.
        self.venues = list(m.get("venues") or VENUES)
        self._build_people()
        self._check_pairs()

    # people -------------------------------------------------------------------
    def _person(self, p: dict, home: bool) -> dict:
        q = dict(p)
        q["home"] = home
        q.setdefault("orcid", True)
        q.setdefault("works", True)
        q.setdefault("consortium", True)
        q.setdefault("left", False)
        q.setdefault("roster_orcid", True)
        q.setdefault("campus", True)      # a curated campus profile
        self._names.add(q["name"])
        return q

    def _check_pairs(self):
        """`with:` on a collaborator lists the roster members they write with.
        A key that isn't a roster member is a typo that would quietly leave
        someone unpaired, so the seed is refused."""
        for k, p in sorted(self.people.items()):
            for r in p.get("with") or []:
                if r not in self.people or not self.people[r]["home"]:
                    raise ValueError(f"collaborator {k}: with: {r} is not a roster member in the seed")

    def _build_people(self):
        rng = self.rng
        for p in self.seed.get("roster") or []:
            self.people[p["key"]] = self._person(p, True)
        named = [self._person(p, False) for p in self.seed.get("collaborators") or []]
        for q in named:
            self.people[q["key"]] = q
        want = int(self.meta.get("collaborators", len(named)))
        pool = [f"{g} {s}" for s in SURNAME for g in GIVEN]
        rng.shuffle(pool)
        n = 0
        while sum(1 for p in self.people.values() if not p["home"]) < want:
            name = pool.pop()
            if name in self._names:
                continue
            n += 1
            inst = rng.choice(self.outside)
            spans = [{"inst": inst, "start": self.y0}]
            if rng.random() < 0.15:
                move = rng.randrange(self.y0 + 2, self.y1 - 1)
                spans = [{"inst": inst, "start": self.y0, "end": move - 1},
                         {"inst": rng.choice([i for i in self.outside if i != inst]),
                          "start": move}]
            q = self._person({"key": f"c-gen{n:03d}", "name": name, "spans": spans}, False)
            q["generated"] = True
            self.people[q["key"]] = q
        # Identifiers, in key order so the render is stable.
        for key in sorted(self.people):
            p = self.people[key]
            has = p["orcid"] if p["home"] else rng.random() < 0.6
            if p["home"] and p.get("orcid") is False:
                has = False
            p["orcid_id"] = make_orcid(rng, self.meta["orcid_block"], self._orcids) if has else None
            if p["home"]:
                attached = p["consortium"] and p["orcid_id"] is not None
            else:
                attached = p["orcid_id"] is not None and rng.random() < 0.7
            p["consortium_orcid"] = attached
        ci = 0
        for key in sorted(self.people):
            p = self.people[key]
            if p["consortium"] or not p["home"]:
                ci += 1
                p["cluster"] = f"CC-A{ci:06d}"
                p["claimed"] = bool(p["home"] and rng.random() < 0.5)
            else:
                p["cluster"] = None
        hi = 0
        for key in sorted(self.people):
            p = self.people[key]
            if p["home"] and p["campus"]:
                hi += 1
                p["campus_id"] = f"CP-{hi:05d}"
            else:
                p["campus_id"] = None
        self._cluster_seq = ci

    def span_at(self, p: dict, year: int) -> list[str]:
        return [s["inst"] for s in p["spans"]
                if s["start"] <= year <= s.get("end", 9999)]

    def current(self, p: dict) -> str:
        return max(p["spans"], key=lambda s: s["start"])["inst"]

    def raw_name(self, inst: str, variant: bool) -> str:
        i = self.insts[inst]
        if variant and i.get("variants"):
            return self.rng.choice(sorted(i["variants"]))
        return i["name"]

    # works --------------------------------------------------------------------
    def build_works(self) -> list[dict]:
        rng = self.rng
        works: list[dict] = []
        n_doi = 0

        def doi():
            nonlocal n_doi
            n_doi += 1
            return f"{self.meta['doi_prefix']}/constructed.{n_doi:06d}"

        for pl in self.seed.get("planted") or []:
            w = {"case": pl["case"], "title": pl["title"], "date": str(pl["date"]),
                 "venue": pl["venue"], "type": pl.get("type", "article"),
                 "authors": list(pl["authors"]), "in": list(pl["in"]),
                 "doi": None if pl.get("no_doi") else doi(),
                 "campus": pl.get("campus") or {}, "consortium": pl.get("consortium") or {},
                 "first_snapshot": 1}
            for k in range(int(pl.get("pad_authors", 0))):
                key = f"x-pad{pl['case']}-{k:03d}"
                self._cluster_seq += 1
                self.people[key] = {
                    "key": key, "name": f"Padding Author {k + 1:03d}", "home": False,
                    "spans": [{"inst": self.outside[k % len(self.outside)], "start": self.y0}],
                    "orcid_id": None, "consortium_orcid": False, "claimed": False,
                    "cluster": f"CC-A{self._cluster_seq:06d}", "campus_id": None,
                    "works": True, "consortium": True, "left": False}
                w["authors"].append(key)
            works.append(w)

        home_pub = sorted(k for k, p in self.people.items() if p["home"] and p["works"])
        # L07's same-named outsider appears on no generated paper, so "never
        # merged" is tested by one case, cleanly.  The seed marks them with
        # `generated_papers: false`, under whatever key it likes.
        outside = sorted(k for k, p in self.people.items()
                         if not p["home"] and p.get("generated_papers", True)
                         and not k.startswith("x-pad"))
        # Who writes with whom: an outsider with `with:` writes only with those
        # roster members, and one without it with anyone.  A seed with no
        # `with:` anywhere renders exactly as before.
        free = [k for k in outside if not self.people[k].get("with")]
        paired = {k: set(self.people[k]["with"]) for k in outside if self.people[k].get("with")}
        total = int(self.meta["generated_works"])
        extra = max(3, total // 30)       # new papers that appear in snapshot 2
        for i in range(total + extra):
            later = i >= total
            year = self.y1 if later else rng.randrange(self.y0, self.y1 + 1)
            # A home author publishes in a year they were here, and in a
            # year their current institution held them, so the campus
            # library's "current" listing agrees with the paper; the
            # planted cases are where it doesn't.
            eligible = [k for k in home_pub
                        if self.current(self.people[k]) == self.home
                        and self.home in self.span_at(self.people[k], year)]
            if not eligible:
                continue
            authors = [rng.choice(eligible)]
            if rng.random() < 0.2 and len(eligible) > 1:
                authors.append(rng.choice([k for k in eligible if k not in authors]))
            pool = outside if not paired else sorted(
                set(free) | {k for k, w in paired.items() if w & set(authors)})
            authors += rng.sample(pool, min(rng.randrange(1, 5), len(pool)))
            rng.shuffle(authors)
            held = []
            if rng.random() < 0.75:
                held.append("campus")
            if rng.random() < 0.85 or not held:
                held.append("consortium")
            date = str(year) if rng.random() < 0.4 else f"{year}-{rng.randrange(1, 13):02d}"
            works.append({
                "case": None,
                "title": f"{rng.choice(TITLE_A)} {rng.choice(TITLE_B)} {rng.choice(TITLE_C)}",
                "date": date, "venue": rng.choice(self.venues), "type": rng.choice(TYPES),
                "authors": authors, "in": held, "doi": doi(), "campus": {},
                "consortium": {}, "first_snapshot": 2 if later else 1})
        return works

    # rendering ---------------------------------------------------------------
    def affil(self, lib: str, w: dict, key: str, year: int) -> list[dict]:
        over = (w[lib].get("affil") or {})
        if key in over:
            return [{"raw": a["raw"], "auth": a.get("auth")} for a in over[key]]
        p = self.people[key]
        if lib == "campus":
            # Self-reported at deposit: a home author enters where they are
            # now; a co-author is entered as the paper lists them, first
            # institution only.
            insts = [self.current(p)] if p["home"] else self.span_at(p, year)[:1]
            return [{"raw": self.raw_name(i, False), "auth": i} for i in insts]
        return [{"raw": self.raw_name(i, self.rng.random() < 0.25), "auth": i}
                for i in self.span_at(p, year)]

    def render(self, out: Path):
        works = self.build_works()
        snaps = int(self.meta.get("snapshots", 2))
        auth = {"constructed": True, "notice": CONSTRUCTED,
                "institutions": [
                    {"id": i["id"], "name": i["name"],
                     "variants": sorted(i.get("variants") or []),
                     "country": i["country"], "type": i["type"],
                     "status": i.get("status") or "active", "see": i.get("see"),
                     "parent_id": i.get("parent_id"),
                     "last_reviewed": str(i.get("last_reviewed") or self.meta["authority_reviewed"])}
                    for _, i in sorted(self.insts.items())]}
        index = {"constructed": True, "cases": {}, "people": {}, "personas": {}}
        for role, who in sorted((self.meta.get("personas") or {}).items()):
            index["personas"][role] = self.people[who]["email"] if who in self.people else who
        for key in sorted(self.people):
            p = self.people[key]
            if key.startswith("x-pad"):
                continue
            index["people"][key] = {"name": p["name"], "orcid": p["orcid_id"],
                                    "cluster": p["cluster"], "campus_id": p["campus_id"],
                                    "home": p["home"]}
            if p["home"]:
                index["people"][key].update(email=p["email"], department=p["department"])
            if p.get("case"):
                index["cases"].setdefault(p["case"], {})["person_key"] = key

        # Per-work renderings are computed ONCE (affiliation variants draw
        # from the rng) and then filtered per snapshot.
        deposits, records = [], []
        nd = nr = 0
        for w in works:
            year = int(w["date"][:4])
            case = w["case"]
            entry = index["cases"].setdefault(case, {}) if case else None
            if entry is not None:
                entry.update({"doi": w["doi"], "authors": w["authors"][:3]})
            if "campus" in w["in"]:
                nd += 1
                o = w["campus"]
                dep = {"id": f"CD-{nd:06d}", "doi": None if w["doi"] is None else w["doi"],
                       "title": o.get("title", w["title"]), "issued": str(o.get("date", w["date"])),
                       "type": w["type"], "venue": w["venue"], "contributors": []}
                for seq, key in enumerate(w["authors"], 1):
                    p = self.people[key]
                    dep["contributors"].append({
                        "seq": seq, "name": p["name"],
                        "campus_id": p["campus_id"] if p["home"] else None,
                        "orcid": p["orcid_id"] if p["home"] else None,
                        "affiliations": [{"entered": a["raw"], "authority_id": a["auth"]}
                                         for a in self.affil("campus", w, key, year)]})
                deposits.append((w, dep))
                if entry is not None:
                    entry["campus_deposit"] = dep["id"]
            if "consortium" in w["in"]:
                nr += 1
                o = w["consortium"]
                rec = {"rec": f"CR-{nr:07d}", "ident": {"doi": w["doi"]} if w["doi"] else {},
                       "title": o.get("title", w["title"]), "pubdate": str(o.get("date", w["date"])),
                       "kind": w["type"], "outlet": w["venue"], "creators": []}
                for rank, key in enumerate(w["authors"], 1):
                    p = self.people[key]
                    rec["creators"].append({
                        "rank": rank, "display": p["name"], "cluster": p["cluster"],
                        "orcid": p["orcid_id"] if p["consortium_orcid"] else None,
                        "inst": self.affil("consortium", w, key, year)})
                moves = {}
                for key, mv in (o.get("moves") or {}).items():
                    self._cluster_seq += 1
                    moves[w["authors"].index(key) + 1] = (int(mv["from"]),
                                                          f"CC-A{self._cluster_seq:06d}", key)
                records.append((w, rec, moves))
                if entry is not None:
                    entry["consortium_record"] = rec["rec"]
                    if moves:
                        entry["moved_to_cluster"] = {self.people[k]["name"]: c
                                                     for _, c, k in moves.values()}

        for n in range(1, snaps + 1):
            camp = {"library": "campus", "snapshot": n, "constructed": True,
                    "notice": CONSTRUCTED, "people": [], "deposits": []}
            for key in sorted(self.people):
                p = self.people[key]
                if not p["home"] or not p["campus_id"]:
                    continue
                camp["people"].append({
                    "campus_id": p["campus_id"], "name": p["name"], "orcid": p["orcid_id"],
                    "department": p.get("department"),
                    # Who in the library built the profile, and when: a role,
                    # never a person's name, so it survives a retirement.
                    "curation": {"by": self.meta.get("curator", "Library records"),
                                 "on": f"{self.y1}-{int(p['campus_id'][3:]) % 12 + 1:02d}-15"},
                    "affiliations": [{"authority_id": s["inst"],
                                      "entered": self.insts[s["inst"]]["name"],
                                      "start": s["start"], "end": s.get("end")}
                                     for s in p["spans"]]})
            for w, dep in deposits:
                if self._in_snapshot(w, "campus", n):
                    camp["deposits"].append(dep)
            cons = {"source": {"name": "consortium", "snapshot": n, "constructed": True,
                               "notice": CONSTRUCTED}, "clusters": [], "records": []}
            extra_clusters = {}
            for w, rec, moves in records:
                if not self._in_snapshot(w, "consortium", n):
                    continue
                r = json.loads(json.dumps(rec))
                for rank, (frm, cl, key) in moves.items():
                    if n >= frm:
                        r["creators"][rank - 1]["cluster"] = cl
                        r["creators"][rank - 1]["orcid"] = None
                        extra_clusters[cl] = self.people[key]["name"]
                cons["records"].append(r)
            for key in sorted(self.people):
                p = self.people[key]
                if p["cluster"]:
                    cons["clusters"].append({"cluster": p["cluster"], "names": [p["name"]],
                                             "claimed": p["claimed"],
                                             "orcid": p["orcid_id"] if p["consortium_orcid"] else None})
            for cl, name in sorted(extra_clusters.items()):
                cons["clusters"].append({"cluster": cl, "names": [name], "claimed": False,
                                         "orcid": None})
            _dump(out / "campus" / f"snapshot-{n}.json", camp)
            _dump(out / "consortium" / f"snapshot-{n}.json", cons)

        _dump(out / "authority.json", auth)
        _dump(out / "index.json", index)
        roster = {"constructed": True, "people": []}
        for key in sorted(self.people):
            p = self.people[key]
            if not p["home"]:
                continue
            roster["people"].append({
                "email": p["email"], "name": p["name"], "department": p["department"],
                "college": p["college"],
                "orcid": p["orcid_id"] if p["roster_orcid"] else None,
                "active": not p["left"]})
        (out / "roster.yaml").write_text(
            "# " + CONSTRUCTED + "\n# Rendered from the seed by libraries/generator.py.\n"
            + yaml.safe_dump(roster, sort_keys=True, allow_unicode=True))

    def _in_snapshot(self, w: dict, lib: str, n: int) -> bool:
        if n < w["first_snapshot"]:
            return False
        only = w[lib].get("snapshots")
        return n in only if only else True


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=False) + "\n")


def render(seed_path: str | Path, out: str | Path) -> Path:
    seed = yaml.safe_load(Path(seed_path).read_text())
    out = Path(out)
    World(seed).render(out)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(f"rendered {render(sys.argv[1], sys.argv[2])}")
