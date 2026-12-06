"""Rule-based document classification from file name and first-page text.

Deterministic keyword scoring; the class only routes a document to the right
extractors, so a wrong guess is recoverable (the officer can override it via
the API).
"""
from __future__ import annotations

import re

DOC_CLASSES = {
    "schedule": ["schedule", "schedule-a", "schedule a", "schedule-b", "schedule-c", "schedule-d",
                 "list of structures", "existing chainage", "design chainage", "project highway"],
    "design_chapter": ["design report", "design standards", "geometric design", "chapter", "pavement design",
                       "design speed", "alignment"],
    "traffic_report": ["traffic", "pcu", "aadt", "classified volume count", "o-d survey", "turning movement",
                       "peak hour"],
    "tcs": ["typical cross section", "tcs", "cross-section"],
    "drawing": ["drawing", "gad", "general arrangement", "plan and profile", "strip plan", "dwg"],
    "boq": ["bill of quantities", "boq", "abstract of cost", "cost estimate", "rate analysis"],
    "environment": ["environment", "forest", "wildlife", "clearance", "eia", "land use"],
}


def classify(filename: str, first_text: str = "") -> str:
    name = filename.lower()
    text = (first_text or "")[:5000].lower()
    scores: dict[str, float] = {}
    for cls, kws in DOC_CLASSES.items():
        s = 0.0
        for kw in kws:
            if kw in name:
                s += 3.0
            s += min(len(re.findall(re.escape(kw), text)), 5) * 1.0
        scores[cls] = s
    if name.endswith((".xlsx", ".xlsm", ".xls", ".csv")) and max(scores.values()) == 0:
        return "spreadsheet"
    best = max(sorted(scores), key=lambda k: scores[k])
    return best if scores[best] > 0 else "other"
