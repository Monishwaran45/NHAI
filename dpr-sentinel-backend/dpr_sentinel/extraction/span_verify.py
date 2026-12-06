"""Source-span verification.

Any value proposed by a parser or a language model must be found verbatim (after
light numeric normalisation) in the source text. Values that cannot be located
are rejected, so the model can only *read*, never invent.
"""
from __future__ import annotations

import re
from typing import Any, Optional


def _num_variants(value: float) -> list[str]:
    out = set()
    if float(value).is_integer():
        i = int(value)
        out.update({str(i), f"{i:,}"})
        # Indian grouping, e.g. 1,23,456
        s = str(abs(i))
        if len(s) > 3:
            head, tail = s[:-3], s[-3:]
            groups = []
            while len(head) > 2:
                groups.insert(0, head[-2:])
                head = head[:-2]
            if head:
                groups.insert(0, head)
            out.add(("-" if i < 0 else "") + ",".join(groups + [tail]))
    for dp in (1, 2, 3):
        out.add(f"{value:.{dp}f}")
        out.add(f"{value:,.{dp}f}")
    return sorted(out, key=len, reverse=True)


def locate(value: Any, text: str) -> Optional[tuple[int, int]]:
    """Return (start, end) of the value in ``text`` or None."""
    if value is None or not text:
        return None
    candidates: list[str]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        candidates = _num_variants(float(value))
        for c in candidates:
            m = re.search(r"(?<![\d.,])" + re.escape(c) + r"(?![\d])", text)
            if m:
                return m.start(), m.end()
        return None
    s = str(value).strip()
    if not s:
        return None
    idx = text.find(s)
    if idx >= 0:
        return idx, idx + len(s)
    # whitespace / case insensitive fallback
    pattern = r"\s+".join(re.escape(p) for p in s.split())
    m = re.search(pattern, text, re.I)
    return (m.start(), m.end()) if m else None


def chainage_in_text(metres: int, text: str) -> Optional[tuple[int, int]]:
    km, m = divmod(int(metres), 1000)
    for pat in (rf"{km}\s*\+\s*{m:03d}", rf"{km}\s*/\s*{m:03d}", rf"{km}\.{m:03d}"):
        mt = re.search(pat, text)
        if mt:
            return mt.start(), mt.end()
    return None


def verify_record_values(data: dict, text: str, skip: set[str] = frozenset()) -> tuple[dict, dict, list[str]]:
    """Split a candidate record into (verified fields, spans, rejected field names)."""
    verified, spans, rejected = {}, {}, []
    for k, v in data.items():
        if k in skip or v is None:
            verified[k] = v
            continue
        span = None
        if k.endswith("_m") and "ch" in k and isinstance(v, (int, float)):
            span = chainage_in_text(int(v), text)
        if span is None:
            span = locate(v, text)
        if span is None:
            rejected.append(k)
        else:
            verified[k] = v
            spans[k] = list(span)
    return verified, spans, rejected
