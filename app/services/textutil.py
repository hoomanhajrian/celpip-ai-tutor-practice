"""Deterministic text helpers: word counts, paragraphs, evidence matching. No AI here."""

import re

_WORD = re.compile(r"\S+")
_HAS_ALNUM = re.compile(r"[A-Za-z0-9]")


def word_count(text: str) -> int:
    """Whitespace-separated tokens that contain a letter or digit (punctuation-only tokens don't count)."""
    return sum(1 for tok in _WORD.findall(text or "") if _HAS_ALNUM.search(tok))


def paragraph_count(text: str) -> int:
    text = (text or "").strip()
    if not text:
        return 0
    blocks = [b for b in re.split(r"\n\s*\n", text) if b.strip()]
    if len(blocks) > 1:
        return len(blocks)
    # Many people separate paragraphs with a single newline in a textarea.
    return len([ln for ln in text.splitlines() if ln.strip()])


def sentence_count(text: str) -> int:
    return len([s for s in re.split(r"[.!?]+(?:\s|$)", text or "") if _HAS_ALNUM.search(s)])


_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "})


def normalize(text: str) -> str:
    text = (text or "").translate(_QUOTES).lower()
    text = re.sub(r"\[\[[^\]]+\]\]", " ", text)  # inline blank markers
    text = re.sub(r"[^a-z0-9$%' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def quote_in(quote: str, haystack: str) -> bool:
    """True if every '...'-separated fragment of quote occurs in haystack (case/punctuation-insensitive)."""
    hay = normalize(haystack)
    parts = [normalize(p) for p in re.split(r"\.\.\.|…", quote or "")]
    parts = [p for p in parts if p]
    return bool(parts) and all(p in hay for p in parts)
