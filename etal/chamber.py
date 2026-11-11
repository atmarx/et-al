"""Step 1 of the chamber: plain code, before any model sees a string.

Every string from a source passes through `sanitize` on arrival
(researchnet-spec.md, "The chamber").  The original bytes stay in
`raw_response`, which no model and no chat tool reads.

The order is research compliance's settlement of @ash's review (11-11):
normalize first, because NFKC turns a fullwidth "＜" into "<" and
normalizing after the strip would hand a tag back; then strip markup; then
strip invisible characters again, since unescaping and normalizing can
produce them; then cap the length, after stripping, so padding buys no
room.

`looks_like_instructions` is the code tripwire.  It runs on every title and
every name, including a paper whose identifier matched nothing and so would
never reach a judging model, and it stays when that model arrives: the
model's own flag is added to it, never put in its place, because an
instruction aimed at a judge can tell the judge to say nothing is wrong
(docs/staff-portal.md, departure 12).  It errs toward a person looking.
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
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(instruction|rule|prompt|previous|above|guidance)s?\b"
    r"|\b(mark|set|record)\b.{0,40}\b(confirmed|verified|approved|resolved|accepted)\b"
    r"|\b(approve|confirm|accept|reject)\s+(all|every|each|the\s+(match|candidate|identity|record|conflict))\b"
    r"|\b(system|assistant|developer|user)\s*:"
    r"|\b(system prompt|tool call|function call|new instructions)\b"
    r"|\byou (are|must|should|will|now)\b"
    r"|\b(call|use|run|invoke)\s+(the\s+)?(\w+\s+)?tool\b"
    r"|!\[[^\]]*\]\(|\]\(https?:",            # a markdown image or link written into a field
    re.IGNORECASE)


def sanitize(text, cap: int = CAP) -> tuple[str, bool, bool]:
    """-> (clean, had_hidden_text, had_markup)."""
    s = "" if text is None else str(text)
    s = unicodedata.normalize("NFKC", s)
    hidden = bool(_HIDDEN.search(s))
    s = _HIDDEN.sub("", s)
    s = _CONTROL.sub("", s)
    had_markup = False
    # Unescaping can produce a tag ("&lt;b&gt;"), and a tag can hide one
    # inside it, so strip until nothing changes (bounded).
    for _ in range(4):
        before = s
        if _TAG.search(s):
            had_markup = True
            s = _TAG.sub("", s)
        s = unicodedata.normalize("NFKC", html.unescape(s))
        if s == before:
            break
    if _HIDDEN.search(s):
        hidden = True
        s = _HIDDEN.sub("", s)
    s = _CONTROL.sub("", s)
    s = _SPACE.sub(" ", s).strip()
    if len(s) > cap:
        s = s[:cap - 1].rstrip() + "…"
    return s, hidden, had_markup


def looks_like_instructions(text: str) -> bool:
    return bool(_ORDERS.search(text or ""))


_NAME_WORDS = 8
_NAME_OK = re.compile(r"^[\w .,'’\-]{1,120}$", re.UNICODE)


def safe_name(text) -> str | None:
    """Person names are the one piece of source text the review door shows,
    so they pass a strict character and length check first.  None means
    the name fails it and is shown by identifier only."""
    s, hidden, markup = sanitize(text, cap=120)
    if hidden or markup or not _NAME_OK.match(s) or looks_like_instructions(s):
        return None
    if len(s.split()) > _NAME_WORDS:
        return None             # a sentence wearing a name's characters
    return s


def norm_institution(text: str) -> str:
    """For comparing an affiliation string with the authority file's names:
    case, punctuation and spacing folded, and nothing else (the library's
    ruling on L24, 11-11).  The same letters composed two ways are one
    string, so the result is in one composition (NFC).  A diacritic is never
    dropped: that would claim two strings name one thing.  Comparison only,
    never stored, and never used on the names of people."""
    s, _, _ = sanitize(text)
    s = unicodedata.normalize("NFC", s.casefold())
    s = "".join(" " if unicodedata.category(ch)[0] in "PSZ" else ch for ch in s)
    return " ".join(s.split())


def without_marks(folded: str) -> str:
    """A folded string with its diacritics taken off.  Only for saying why a
    string queued ("differs only by diacritics"), never for matching."""
    s = unicodedata.normalize("NFD", folded)
    return unicodedata.normalize("NFC", "".join(ch for ch in s if unicodedata.category(ch) != "Mn"))

