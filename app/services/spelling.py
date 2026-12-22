"""The Writing test's spell checker, matched to the real CELPIP one: no stronger, no weaker.

On the real computer-delivered test, misspelled words are underlined in red once you've typed them, and
clicking one shows a short list of spellings to choose from. Nothing is corrected automatically, and it
doesn't check grammar, punctuation, capital letters or a real word used wrongly ("their" for "there",
"except" for "accept"). American, Canadian and British spellings are all accepted. This module does
exactly that much:

- check(text) finds the words that aren't in the dictionary;
- suggest(word) gives up to four spellings for one of them.

The dictionary is SCOWL's spell-checking list (size 60) in its American, Canadian and two British
spellings: see app/content/spelling/ and scripts/build_spelling_words.py.
"""

import re
import threading
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "content" / "spelling"
MAX_SUGGESTIONS = 4
MAX_WORD = 40

_LETTERS = "A-Za-zÀ-ÖØ-öø-ÿ"
TOKEN_RE = re.compile(rf"[{_LETTERS}]+(?:['’][{_LETTERS}]+)*")
# Web and email addresses aren't words: leave them alone, as a word processor would.
_ADDRESS_RE = re.compile(r"@|://|^www\.|\.(?:com|ca|org|net|gov|edu|io|info|co)\b", re.I)
_SPACE_RE = re.compile(r"\s")

_lock = threading.Lock()
_dictionary = None  # (sizes, forms, rep): see _load()


def _load():
    """sizes: lowercased word -> SCOWL size, 35 (most common) to 60, or 0: accepted but never suggested.
    forms: lowercased word -> its spellings with capitals as in the dictionary (Toronto, polish/Polish).
    rep: common sound-alike mistakes, such as ("ei", "a"), from the Hunspell dictionary."""
    global _dictionary
    with _lock:
        if _dictionary is None:
            sizes, forms = {}, {}
            for line in (DATA_DIR / "words.txt").read_text(encoding="utf-8").splitlines():
                word, _, size = line.partition("\t")
                key = word.lower()
                size = int(size)
                if key in sizes:  # the same word with other capitals: never suggested if either is
                    size = 0 if 0 in (size, sizes[key]) else min(size, sizes[key])
                sizes[key] = size
                forms.setdefault(key, []).append(word)
            rep = [tuple(line.split("\t")) for line in (DATA_DIR / "rep.txt").read_text(encoding="utf-8").splitlines()
                   if line]
            _dictionary = (sizes, forms, rep)
    return _dictionary


def known(word: str) -> bool:
    """In the dictionary, whatever its capitals: the real checker doesn't check capital letters."""
    sizes = _load()[0]
    w = word.replace("’", "'").lower()
    if w in sizes:
        return True
    return w.endswith("'s") and w[:-2] in sizes  # possessive: Canada's, teacher's


def _skip(text: str, start: int, end: int, token: str) -> bool:
    if len(token) < 2 or (token.isupper() and "'" not in token and "’" not in token):
        return True  # single letters (a, I, e.g.) and acronyms (CELPIP, TTC), as word processors do
    before = text[start - 1] if start else " "
    after = text[end] if end < len(text) else " "
    if before.isalnum() or before == "_" or after.isalnum() or after == "_":
        return True  # part of 2nd, 3pm, A4, user_name
    left = max(text.rfind(c, 0, start) for c in " \t\r\n") + 1
    right = len(text) if (r := _SPACE_RE.search(text, end)) is None else r.start()
    return bool(_ADDRESS_RE.search(text[left:right]))  # the whole run of text around the word


def _utf16(text: str):
    """Converts a Python index into the browser's (UTF-16) index for the same place in the text."""
    if all(ord(c) <= 0xFFFF for c in text):
        return lambda i: i
    extra, n = [], 0
    for c in text:
        extra.append(n)
        n += ord(c) > 0xFFFF
    extra.append(n)
    return lambda i: i + extra[i]


def check(text: str) -> list[dict]:
    """The misspelled words, with where they are in the text (in the browser's character positions)."""
    pos = _utf16(text)
    found = []
    for m in TOKEN_RE.finditer(text):
        word = m.group()
        if _skip(text, m.start(), m.end(), word) or known(word):
            continue
        found.append({"start": pos(m.start()), "end": pos(m.end()), "word": word})
    return found


# ---------- suggestions ----------

_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
_KEY_AT = {ch: (r, c + (0, .25, .75)[r]) for r, row in enumerate(_ROWS) for c, ch in enumerate(row)}
_NEAR = {a: {b for b, (r2, c2) in _KEY_AT.items() if b != a and abs(r - r2) <= 1 and abs(c - c2) <= 1}
         for a, (r, c) in _KEY_AT.items()}
_VOWELS = set("aeiouy")
_ALPHABET = "abcdefghijklmnopqrstuvwxyz"


def _edits(w: str):
    """One typing slip away from w, with a cost: likelier slips cost less."""
    n = len(w)
    for i in range(n - 1):  # swapped letters: becuase
        if w[i] != w[i + 1]:
            yield w[:i] + w[i + 1] + w[i] + w[i + 2:], .5
    for i in range(n):  # an extra letter: untill
        doubled = (i and w[i - 1] == w[i]) or (i + 1 < n and w[i + 1] == w[i])
        yield w[:i] + w[i + 1:], .5 if doubled else 1.0
    for i in range(n + 1):  # a missing letter: acommodate, dont
        yield w[:i] + "'" + w[i:], .4
        for ch in _ALPHABET:
            doubled = (i and w[i - 1] == ch) or (i < n and w[i] == ch)
            silent = ch == "h" and i and w[i - 1] in "wtscg"  # wich, wether, tought
            yield w[:i] + ch + w[i:], .5 if doubled else .7 if silent else 1.0
    for i in range(n):  # a wrong letter: definately
        for ch in _ALPHABET:
            if ch != w[i]:
                close = ch in _NEAR.get(w[i], ()) or (ch in _VOWELS and w[i] in _VOWELS)
                yield w[:i] + ch + w[i + 1:], .7 if close else 1.0


def _sound_alikes(w: str, rep):
    for bad, good in rep:
        if bad == w:  # a known misspelling of a whole word: alot
            yield good, .3
            continue
        start = w.find(bad)
        while start != -1:
            yield w[:start] + good + w[start + len(bad):], .8
            start = w.find(bad, start + 1)


def _splits(w: str):
    """Two words run together: infact, eventhough."""
    for i in range(1, len(w)):
        a, b = w[:i], w[i:]
        if (len(a) > 1 or a == "a") and len(b) > 1:
            yield f"{a} {b}", 1.2


_RARITY = {35: 0, 40: .1, 50: .2, 55: .25, 60: .35}


def _pairs(w: str) -> set:
    return {w[i:i + 2] for i in range(len(w) - 1)}


def _likeness(a: str, b: str) -> float:
    """How many letter pairs two spellings share, 0 to 1: breaks ties between equally small slips."""
    pa, pb = _pairs(a), _pairs(b)
    return 2 * len(pa & pb) / (len(pa) + len(pb)) if pa and pb else 0


def _restore_case(original: str, key: str, forms) -> str:
    """Spell the suggestion with capitals: the dictionary's (Toronto), or the writer's (Because)."""
    out = []
    for i, part in enumerate(key.split(" ")):
        spellings = forms.get(part, [part])
        word = next((s for s in spellings if s == s.lower()), spellings[0])
        if i == 0 and original[:1].isupper() and word[:1].islower():
            word = word[:1].upper() + word[1:]
        out.append(word)
    return " ".join(out)


@lru_cache(maxsize=2048)
def suggest(word: str) -> list[str]:
    """Up to four spellings for a misspelled word, likeliest first; none for a word that's spelled right."""
    word = word.replace("’", "'")
    if not word or len(word) > MAX_WORD or not TOKEN_RE.fullmatch(word) or known(word):
        return []
    sizes, forms, rep = _load()
    w = word.lower()
    capitalised = word[:1].isupper()

    def ordinary(part):  # has a lower-case spelling: not only a name or an abbreviation
        return any(s == s.lower() for s in forms.get(part, ()))

    costs = {}

    def offer(candidate, cost):
        if candidate != w and cost < costs.get(candidate, 9):
            parts = candidate.split(" ")
            if all(sizes.get(p) for p in parts):  # size 0 is never suggested
                if len(parts) == 1 or all(ordinary(p) and sizes[p] == 35 for p in parts):
                    costs[candidate] = cost

    first = list(_edits(w)) + list(_sound_alikes(w, rep))
    for candidate, cost in first + list(_splits(w)):
        offer(candidate, cost)
    if sum(1 for c in costs.values() if c <= 1) < MAX_SUGGESTIONS:  # look two slips away
        for once, cost1 in first:
            for twice, cost2 in _edits(once):
                if twice in sizes:
                    offer(twice, cost1 + cost2)

    def score(item):
        candidate, cost = item
        parts = candidate.split(" ")
        cost += max(_RARITY.get(sizes[p], .35) for p in parts)
        if not capitalised and not all(ordinary(p) for p in parts):
            cost += .3  # a name or an abbreviation, for a word written in lower case
        if candidate[0] != w[0]:
            cost += .3  # people rarely get the first letter wrong
        return cost + .05 * abs(len(candidate) - len(w)) - .2 * _likeness(w, candidate), candidate

    out = []
    for candidate, _ in sorted(costs.items(), key=score):
        spelled = _restore_case(word, candidate, forms)
        if spelled not in out:
            out.append(spelled)
        if len(out) == MAX_SUGGESTIONS:
            break
    return out
