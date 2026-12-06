"""Shared state handed to every validation check."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from ..config import settings
from ..models import Record, RecordKind
from ..normalization.chainage import ChainageMap, apply_design_axis, build_chainage_map
from ..normalization.entities import EntityResolver


def load_yaml(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _source_order(r: Record):
    """Order records by where they come from, never by their (random) ids, so runs are reproducible."""
    p = r.provenance
    return (r.kind.value, p.document_name or "", p.page if p.page is not None else -1, p.table or "",
            p.row if p.row is not None else -1, r.stable_key())


@dataclass
class ValidationContext:
    records: list[Record]
    tolerances: dict[str, Any]
    by_kind: dict[RecordKind, list[Record]] = field(default_factory=lambda: defaultdict(list))
    chainage_map: Optional[ChainageMap] = None
    resolver: Optional[EntityResolver] = None
    notes: list[str] = field(default_factory=list)

    @classmethod
    def build(cls, records: list[Record], rules_dir: Optional[Path] = None) -> "ValidationContext":
        rules_dir = Path(rules_dir or settings.rules_dir)
        tol_path = rules_dir / "tolerances.yaml"
        tolerances = load_yaml(tol_path) if tol_path.exists() else {}
        # work on copies so normalisation never mutates stored records
        recs = sorted((r.model_copy(deep=True) for r in records), key=_source_order)
        ctx = cls(records=recs, tolerances=tolerances)
        for r in recs:
            ctx.by_kind[r.kind].append(r)
        ctx.chainage_map = build_chainage_map(recs)
        ctx.notes.extend(ctx.chainage_map.warnings)
        if ctx.chainage_map.usable:
            ctx.notes.extend(apply_design_axis(recs, ctx.chainage_map))
        names = [r.get("name") for r in ctx.of(RecordKind.NAMED_PLACE)]
        names += [r.get("location") for r in ctx.of(RecordKind.TRAFFIC_COUNT) + ctx.of(RecordKind.TRAFFIC_SURVEY)]
        ctx.resolver = EntityResolver(threshold=float(tolerances.get("entity_match_threshold", 85))).fit(
            [n for n in names if n])
        return ctx

    def of(self, kind: RecordKind) -> list[Record]:
        return self.by_kind.get(kind, [])

    def tol(self, key: str, default: Any = None) -> Any:
        cur: Any = self.tolerances
        for part in key.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur

    # ------------------------------------------------------------ project facts
    def project(self) -> Optional[Record]:
        p = self.of(RecordKind.PROJECT)
        return p[0] if p else None

    def project_limits(self) -> tuple[Optional[int], Optional[int]]:
        p = self.project()
        if p and p.get("design_start_m") is not None and p.get("design_end_m") is not None:
            return p.get("design_start_m"), p.get("design_end_m")
        secs = [s for s in self.of(RecordKind.SECTION) if s.get("design_from_m") is not None]
        if secs:
            return min(s.get("design_from_m") for s in secs), max(s.get("design_to_m") for s in secs)
        return None, None
