#!/usr/bin/env python3
"""Builds the Writing spell checker's word list (app/content/spelling/) from SCOWL's Hunspell dictionaries.

Only needed to refresh the list; the app ships with the result. Download the en_US, en_CA, en_GB-ise and
en_GB-ize Hunspell dictionaries from https://github.com/en-wl/wordlist/releases (SCOWL size 60, the
size meant for spell checking), unzip them, then run, for example:

    python scripts/build_spelling_words.py en_US/en_US.dic en_CA/en_CA.dic en_GB-ise/en_GB-ise.dic \
        en_GB-ize/en_GB-ize.dic --sizes wordlist/data/scowl-pre.txt

Each .dic needs its .aff beside it. The words of all four are joined, so American, Canadian and British
spellings are all accepted, as on the real test. --sizes takes data/scowl-pre.txt from the same SCOWL
release (https://github.com/en-wl/wordlist): how common each word is (SCOWL size 35 = most common,
60 = least), which only orders the suggestions. The list is SCOWL's work: see
app/content/spelling/COPYRIGHT.
"""

import argparse
import re
from collections import Counter
import sys
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "app" / "content" / "spelling"


def parse_aff(path: Path):
    prefixes, suffixes, rep = {}, {}, []
    nosuggest = onlyincompound = None
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        parts = lines[i].split()
        i += 1
        if not parts or parts[0].startswith("#"):
            continue
        key = parts[0]
        if key == "NOSUGGEST":
            nosuggest = parts[1]
        elif key == "ONLYINCOMPOUND":
            onlyincompound = parts[1]
        elif key == "REP" and len(parts) == 2:
            for _ in range(int(parts[1])):
                bad, good = lines[i].split()[1:3]
                rep.append((bad, good.replace("_", " ")))
                i += 1
        elif key in ("PFX", "SFX") and len(parts) == 4:
            flag, cross, count = parts[1], parts[2] == "Y", int(parts[3])
            rules = []
            for _ in range(count):
                _, _, strip, add, cond = lines[i].split()[:5]
                if "/" in add:
                    sys.exit(f"{path}: continuation classes aren't supported ({lines[i]!r})")
                strip = "" if strip == "0" else strip
                add = "" if add == "0" else add
                anchor = "^" if key == "PFX" else ""
                tail = "" if key == "PFX" else "$"
                rules.append((strip, add, re.compile(anchor + ("" if cond == "." else cond) + tail)))
                i += 1
            (prefixes if key == "PFX" else suffixes)[flag] = (cross, rules)
    return prefixes, suffixes, rep, nosuggest, onlyincompound


def expand(dic: Path):
    """Every word form a Hunspell dictionary accepts, as {word: suggestable}."""
    prefixes, suffixes, rep, nosuggest, onlyincompound = parse_aff(dic.with_suffix(".aff"))
    words = {}
    for line in dic.read_text(encoding="utf-8").splitlines()[1:]:
        root, _, flags = line.strip().partition("/")
        if not root or any(ch.isdigit() for ch in root) or (onlyincompound and onlyincompound in flags):
            continue
        ok = not (nosuggest and nosuggest in flags)
        forms = [root]
        crossing = []
        for flag in flags:
            if flag in suffixes:
                cross, rules = suffixes[flag]
                for strip, add, cond in rules:
                    if cond.search(root) and root.endswith(strip):
                        form = root[:len(root) - len(strip)] + add
                        forms.append(form)
                        if cross:
                            crossing.append(form)
        for flag in flags:
            if flag in prefixes:
                cross, rules = prefixes[flag]
                for strip, add, cond in rules:
                    if cond.search(root) and root.startswith(strip):
                        forms.append(add + root[len(strip):])
                        if cross:
                            forms.extend(add + f[len(strip):] for f in crossing)
        for form in forms:
            words[form] = words.get(form, False) or ok
    return words, rep


_SIZE_RE = re.compile(r"\d+")
_VARIANT_INFO_RE = re.compile(r"^(?:\+|(?:[ABZCD_][.=?v~V@x-]?\s*)+(?:\{\d+\})?)\s*:\s")
_STRIP = "*-@~!\u2020"


def scowl_sizes(path: Path) -> dict:
    """SCOWL's size for each word form in scowl-pre.txt: the smaller, the more common."""
    sizes = {}

    def note(word, size):
        word = word.strip().strip(_STRIP)
        if word and " " not in word and (len(word) > 2 or word.islower()):  # not a variant code (A, Cv)
            sizes[word] = min(size, sizes.get(word, 99))

    for line in path.read_text(encoding="utf-8").splitlines():
        if not line[:1].isdigit() or ": " not in line:
            continue
        info, rest = line.split(": ", 1)
        size = int(_SIZE_RE.match(info).group())
        rest = _VARIANT_INFO_RE.sub("", rest.split(" #", 1)[0])
        lemma_info, _, entries = rest.partition(": ")
        note(re.split(r" [<{(]", lemma_info, maxsplit=1)[0], size)
        for entry in entries.split(", "):
            for piece in entry.strip("()").split("|"):
                note(piece.split(": ", 1)[-1], size)
    return sizes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dics", nargs="+", type=Path, help="Hunspell .dic files (each with its .aff beside it)")
    ap.add_argument("--sizes", type=Path, help="SCOWL's data/scowl-pre.txt, to order the suggestions")
    args = ap.parse_args()

    words, rep = {}, []
    for dic in args.dics:
        found, dic_rep = expand(dic)
        for w, ok in found.items():
            words[w] = words.get(w, False) or ok
        rep += [r for r in dic_rep if r not in rep]
    sizes = scowl_sizes(args.sizes) if args.sizes else {}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Each word with its SCOWL size (35 most common ... 60), or 0: accepted but never suggested (taboo words).
    rows = [f"{w}\t{0 if not ok else min(sizes.get(w, 60), 60)}" for w, ok in sorted(words.items())]
    (OUT_DIR / "words.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (OUT_DIR / "rep.txt").write_text("".join(f"{a}\t{b}\n" for a, b in rep), encoding="utf-8")
    counts = Counter(r.rsplit("\t", 1)[1] for r in rows)
    print(f"{len(rows)} words by size {dict(sorted(counts.items()))}, {len(rep)} replacement rules -> {OUT_DIR}")


if __name__ == "__main__":
    main()
