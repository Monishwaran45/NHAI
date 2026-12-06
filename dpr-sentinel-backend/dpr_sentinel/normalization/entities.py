"""Entity resolution for place names, structure ids and section labels.

Spelling variants (Dediapada / Dediyapada, Netrang / Netrung) and suffixes
(Bypass, Chokdi, Jn.) must collapse onto one canonical object before facts can
be compared across documents. Matching is deterministic: same inputs, same
clusters.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional

try:  # rapidfuzz is preferred; difflib keeps the module usable without it
    from rapidfuzz import fuzz as _fuzz

    def _ratio(a: str, b: str) -> float:
        return float(_fuzz.ratio(a, b))
except ImportError:  # pragma: no cover - exercised only when rapidfuzz is missing
    from difflib import SequenceMatcher

    def _ratio(a: str, b: str) -> float:
        return 100.0 * SequenceMatcher(None, a, b).ratio()


# Words that qualify a place but do not identify it.
QUALIFIERS = {
    "near", "at", "the", "village", "town", "bypass", "by", "pass", "chokdi", "chowkdi", "chowk",
    "junction", "jn", "jct", "crossing", "toll", "plaza", "naka", "bridge", "river", "end", "start",
    "of", "km", "ch",
}

# Common transliteration variants in Gujarati / Marathi place names.
_TRANSLIT = [
    (r"iya", "ia"), (r"aa", "a"), (r"ee", "i"), (r"oo", "u"), (r"w", "v"), (r"dh", "d"),
    (r"bh", "b"), (r"th", "t"), (r"kh", "k"), (r"ph", "f"), (r"z", "j"), (r"y(?=a)", ""),
]


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def core_name(text: str) -> str:
    """Strip qualifiers and apply transliteration folding: 'Near Sagbara Chokdi' -> 'sagbara'."""
    tokens = [t for t in fold(text).split() if t not in QUALIFIERS and not t.isdigit()]
    core = " ".join(tokens)
    for pat, rep in _TRANSLIT:
        core = re.sub(pat, rep, core)
    return core


def qualifiers(text: str) -> set[str]:
    return {t for t in fold(text).split() if t in QUALIFIERS} - {"near", "at", "the", "of"}


def similarity(a: str, b: str) -> float:
    ca, cb = core_name(a), core_name(b)
    if not ca or not cb:
        return 0.0
    if ca == cb:
        return 100.0
    return _ratio(ca, cb)


class EntityResolver:
    """Greedy, order-independent clustering of names into canonical entities."""

    def __init__(self, threshold: float = 85.0, aliases: Optional[dict[str, str]] = None):
        self.threshold = threshold
        self.aliases = {fold(k): v for k, v in (aliases or {}).items()}
        self._canon: dict[str, str] = {}

    def fit(self, names: Iterable[str]) -> "EntityResolver":
        # Sort for determinism; shorter names first so "Sagbara" becomes the anchor of "Sagbara Chokdi".
        uniq = sorted({n for n in names if n}, key=lambda s: (len(core_name(s)), s))
        anchors: list[str] = []
        for n in uniq:
            if fold(n) in self.aliases:
                self._canon[n] = self.aliases[fold(n)]
                continue
            best, best_score = None, 0.0
            for a in anchors:
                s = similarity(n, a)
                if s > best_score:
                    best, best_score = a, s
            if best is not None and best_score >= self.threshold:
                self._canon[n] = self._canon[best]
            else:
                anchors.append(n)
                self._canon[n] = core_name(n) or fold(n)
        return self

    def canonical(self, name: Optional[str]) -> Optional[str]:
        if not name:
            return None
        if name not in self._canon:
            self.fit(list(self._canon) + [name])
        return self._canon[name]

    def same(self, a: str, b: str) -> bool:
        return self.canonical(a) == self.canonical(b)


STRUCTURE_TYPES = {
    "major_bridge": ["major bridge", "mjb", "major br"],
    "minor_bridge": ["minor bridge", "mnb", "minor br"],
    "box_culvert": ["box culvert", "slab culvert", "bc"],
    "pipe_culvert": ["pipe culvert", "hpc", "pc"],
    "syphon": ["syphon", "siphon"],
    "rob": ["rob", "road over bridge", "railway over bridge"],
    "vup": ["vup", "vehicular underpass"],
    "pup": ["pup", "pedestrian underpass"],
    "flyover": ["flyover"],
}


def normalize_structure_type(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    t = fold(text)
    for canon, variants in STRUCTURE_TYPES.items():
        if t == canon.replace("_", " ") or t in variants:
            return canon
    for canon, variants in STRUCTURE_TYPES.items():
        for v in variants:
            if len(v) > 3 and v in t:
                return canon
    return None
