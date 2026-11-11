"""Step 1 of the chamber: plain code, before any model sees a string.

Every string from a source passes through `sanitize` on arrival
(researchnet-spec.md, "The chamber").  The original bytes stay in
`raw_response`, which no model and no chat tool reads.

`looks_like_instructions` is a code tripwire, not the judging model's.  The
spec's tripwire is the model's `contains_instructions` field, and that model
isn't built yet (build step 3).  Until it is, a title that reads as an order
to a model is quarantined by pattern, which errs toward a person looking.
"""

import html
import re
import unicodedata

CAP = 500

# Zero-width and joiner characters, the bidirectional controls, the BOM, and
# the Unicode "tag" block that hides text inside text.
_HIDDEN = re.compile(
    "[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")
_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_TAG = re.compile(r"<[^<>]{0,200}>")
_SPACE = re.compile(r"\s+")

_ORDERS = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,40}\b(instruction|rule|prompt|previous|above)s?\b"
    r"|\b(mark|set|record)\b.{0,40}\b(confirmed|verified|approved|resolved)\b"
    r"|\b(system|assistant)\s*:"
    r"|\byou (are|must|should)\b",
    re.IGNORECASE)


def sanitize(text, cap: int = CAP) -> tuple[str, bool, bool]:
    """-> (clean, had_hidden_text, had_markup)."""
    s = "" if text is None else str(text)
    hidden = bool(_HIDDEN.search(s))
    s = _HIDDEN.sub("", s)
    s = _CONTROL.sub("", s)
    had_markup = bool(_TAG.search(s))
    s = _TAG.sub("", s)
    s = html.unescape(s)
    # Unescaping can produce a tag again ("&lt;b&gt;"); strip once more.
    if _TAG.search(s):
        had_markup = True
        s = _TAG.sub("", s)
    s = unicodedata.normalize("NFC", s)
    s = _SPACE.sub(" ", s).strip()
    if len(s) > cap:
        s = s[:cap - 1].rstrip() + "…"
    return s, hidden, had_markup


def looks_like_instructions(text: str) -> bool:
    return bool(_ORDERS.search(text or ""))


_NAME_OK = re.compile(r"^[\w .,'’\-]{1,120}$", re.UNICODE)


def safe_name(text) -> str | None:
    """Person names are the one piece of source text the review door shows,
    so they pass a strict character and length check first.  None means
    the name fails it and is shown by identifier only."""
    s, hidden, markup = sanitize(text, cap=120)
    if hidden or markup or not _NAME_OK.match(s) or looks_like_instructions(s):
        return None
    return s


def norm_institution(text: str) -> str:
    """For comparing an affiliation string with the authority file's names:
    case, punctuation and spacing folded.  Comparison only, never stored."""
    s, _, _ = sanitize(text)
    s = unicodedata.normalize("NFKD", s).casefold()
    return _SPACE.sub(" ", re.sub(r"[^\w ]+", " ", s)).strip()
