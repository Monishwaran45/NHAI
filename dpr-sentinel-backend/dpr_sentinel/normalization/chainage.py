"""Chainage parsing and existing -> design chainage mapping.

DPRs mix existing chainage (along the old road) and design chainage (along the
proposed alignment). Bypasses and realignments make the offset between the two
non-constant, so a single shift is wrong. We build a piecewise-linear map from
control points taken from the schedule (sections, structures listed with both
chainages) and place every record on the design axis before comparing.
"""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

_CH_PLUS = re.compile(r"(?:km\.?\s*|ch\.?\s*)?(\d{1,4})\s*[+/]\s*(\d{1,3}(?:\.\d+)?)", re.I)
_CH_DEC = re.compile(r"(?:km\.?\s*|ch\.?\s*)?(\d{1,4}\.\d{1,3})\b", re.I)


def parse_chainage(text) -> Optional[int]:
    """Parse '116+670', 'Km 116+670', '116/670', '116.670' (km) or metres into metres.

    Returns None when the text does not contain a recognisable chainage.
    """
    if text is None:
        return None
    if isinstance(text, (int, float)):
        # Heuristic: values below 2000 are kilometres (NH chainages rarely exceed 2000 km
        # but a metre value along a 56 km project is always > 2000 after the first 2 km).
        return int(round(text * 1000)) if text < 2000 else int(round(text))
    s = str(text).strip().replace(",", "")
    m = _CH_PLUS.search(s)
    if m:
        km, metres = int(m.group(1)), float(m.group(2))
        if metres >= 1000:
            return None
        return int(round(km * 1000 + metres))
    m = _CH_DEC.search(s)
    if m:
        return int(round(float(m.group(1)) * 1000))
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return parse_chainage(float(s))
    return None


def format_chainage(metres: Optional[float]) -> str:
    if metres is None:
        return "?"
    metres = int(round(metres))
    return f"{metres // 1000}+{metres % 1000:03d}"


@dataclass
class ChainageMap:
    """Piecewise-linear map from existing to design chainage."""
    existing: list[int] = field(default_factory=list)
    design: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @classmethod
    def from_pairs(cls, pairs: Iterable[tuple[int, int]]) -> "ChainageMap":
        clean = sorted({(int(e), int(d)) for e, d in pairs if e is not None and d is not None})
        m = cls()
        for e, d in clean:
            if m.existing and e == m.existing[-1]:
                m.warnings.append(f"Duplicate existing chainage {format_chainage(e)} with different design values")
                continue
            if m.design and d < m.design[-1]:
                m.warnings.append(
                    f"Non-monotonic control point: existing {format_chainage(e)} -> design {format_chainage(d)}")
                continue
            m.existing.append(e)
            m.design.append(d)
        return m

    @property
    def usable(self) -> bool:
        return len(self.existing) >= 2

    def to_design(self, existing_m: Optional[int], max_extrapolation_m: int = 2000) -> tuple[Optional[int], float]:
        """Return (design chainage, confidence). Confidence drops when extrapolating."""
        if existing_m is None or not self.existing:
            return None, 0.0
        if len(self.existing) == 1:
            return existing_m + (self.design[0] - self.existing[0]), 0.5
        xs, ys = self.existing, self.design
        if existing_m < xs[0] or existing_m > xs[-1]:
            i = 0 if existing_m < xs[0] else len(xs) - 2
            dist = xs[0] - existing_m if existing_m < xs[0] else existing_m - xs[-1]
            if dist > max_extrapolation_m:
                return None, 0.0
            conf = 0.6
        else:
            i = max(0, min(bisect.bisect_right(xs, existing_m) - 1, len(xs) - 2))
            conf = 1.0 if existing_m in xs else 0.9
        x0, x1, y0, y1 = xs[i], xs[i + 1], ys[i], ys[i + 1]
        if x1 == x0:
            return y0, conf
        return int(round(y0 + (existing_m - x0) * (y1 - y0) / (x1 - x0))), conf


def build_chainage_map(records) -> ChainageMap:
    """Collect (existing, design) pairs from any record that carries both."""
    from ..models import RecordKind

    pairs: list[tuple[int, int]] = []
    for r in records:
        d = r.data
        if r.kind == RecordKind.CHAINAGE_CONTROL:
            pairs.append((d.get("existing_m"), d.get("design_m")))
        elif r.kind == RecordKind.SECTION:
            pairs.append((d.get("existing_from_m"), d.get("design_from_m")))
            pairs.append((d.get("existing_to_m"), d.get("design_to_m")))
        elif r.kind == RecordKind.STRUCTURE:
            pairs.append((d.get("existing_ch_m"), d.get("design_ch_m")))
    return ChainageMap.from_pairs((e, d) for e, d in pairs if e is not None and d is not None)


def apply_design_axis(records, cmap: ChainageMap) -> list[str]:
    """Fill in missing design chainages in-place. Returns notes about what was derived."""
    notes: list[str] = []
    field_pairs = [("existing_ch_m", "design_ch_m"), ("existing_from_m", "design_from_m"),
                   ("existing_to_m", "design_to_m"), ("location_existing_ch_m", "location_ch_m")]
    for r in records:
        for src, dst in field_pairs:
            if r.data.get(src) is not None and r.data.get(dst) is None:
                val, conf = cmap.to_design(r.data[src])
                if val is not None:
                    r.data[dst] = val
                    r.data.setdefault("_derived", []).append(dst)
                    r.confidence = min(r.confidence, conf)
                    notes.append(f"{r.kind.value} {r.id}: {dst} derived from {src} (conf {conf:.2f})")
    return notes
