"""The institution authority file, as Researchnet reads it.

The library keeps the file and its rules (docs/constructed-libraries.md, "The
institution authority file").  Researchnet copies it in and checks only what
it needs to be safe to read: every pointer lands on an entry the file has,
and every status is one of three.  The list of types is open, so a type is
never checked.

`check(..., home=)` adds the seed rule the generator holds a seed to: no bare
place-name is a variant, except the home institution's.  Code can catch the
bare form that is one word of the authorized name ("Sallowby" for
"Sallowby University").  It can't catch a variant that drops a
distinguishing word ("Quenchford Laboratory" for "Quenchford National
Laboratory"); that stays the library's read.

`diacritics_only` says why a string queued when the reason is the one the
library ruled on for L24: the string matches a listed form once diacritics
are taken off both, and not before.
"""

import json

from .chamber import norm_institution, without_marks

STATUS = ("active", "merged", "closed")


def check(institutions: list[dict], home: str | None = None) -> None:
    ids = [i.get("id") for i in institutions]
    seen = set()
    for i in institutions:
        iid = i.get("id")
        if not iid or not i.get("name"):
            raise ValueError(f"authority entry {iid or '(no id)'}: an ID and a name are both required")
        if iid in seen:
            raise ValueError(f"authority entry {iid}: the ID appears twice; IDs are never reused")
        seen.add(iid)
        status = i.get("status") or "active"
        if status not in STATUS:
            raise ValueError(f"authority entry {iid}: status {status!r} is not one of {', '.join(STATUS)}")
        see = i.get("see")
        if status == "merged" and not see:
            raise ValueError(f"authority entry {iid}: merged, with no `see` pointer to its successor")
        if see and status != "merged":
            raise ValueError(f"authority entry {iid}: a `see` pointer belongs only on a merged entry")
        for field, target in (("see", see), ("parent_id", i.get("parent_id"))):
            if target and (target == iid or target not in ids):
                raise ValueError(f"authority entry {iid}: {field} {target} is not another entry in the file")
        if home is not None and iid != home:
            words = set(norm_institution(i["name"]).split())
            for v in i.get("variants") or []:
                nv = norm_institution(v)
                if " " not in nv and nv in words:
                    raise ValueError(f"authority entry {iid}: {v!r} is a bare place-name, and only the "
                                     "home institution may list one")


def diacritics_only(db, raw: str) -> tuple[str, str] | None:
    """(institution id, the listed form) when `raw` differs from a listed name
    or variant only by diacritics; None otherwise."""
    folded = norm_institution(raw)
    bare = without_marks(folded)
    for r in db.execute("SELECT id, name, variants FROM institution ORDER BY id"):
        for form in [r["name"], *json.loads(r["variants"])]:
            nf = norm_institution(form)
            if nf != folded and without_marks(nf) == bare:
                return r["id"], form
    return None
