"""Templated wording for coded checks.

Report text is generated only from the structured finding, so it can contain
nothing the evidence does not support. Each template has the failed statement,
the suggested action, and the summary used in the passed-checks list.
"""
from __future__ import annotations

TEMPLATES: dict[str, dict[str, str]] = {
    "structure_count": {
        "fail": "{type} count differs between sources: stated {stated}, structure schedule lists {actual} rows.",
        "action": "Reconcile the {type} count in the summary with the structure schedule; identify the missing or "
                  "additional structure and correct the summary, schedule and dependent quantities.",
        "pass": "Structure counts in summaries agree with the structure schedule",
    },
    "lane_config": {
        "fail": "Lane configuration of the stretch Ch. {from} to Ch. {to} ({length_km} km) is described "
                "inconsistently: text states {text_cfg}, section table gives {table_cfg}.",
        "action": "Confirm the existing lane configuration of this stretch from the inventory survey and make the "
                  "text, section table and improvement proposal consistent.",
        "pass": "Lane configuration in text agrees with the section table",
    },
    "chainage_limits": {
        "fail": "{what} at Ch. {ch} lies outside the project limits Ch. {start} to Ch. {end}.",
        "action": "Check the chainage (existing vs design axis) and correct it, or explain why the item lies "
                  "outside the project.",
        "pass": "All chainages lie within the project limits",
    },
    "survey_location": {
        "fail": "Survey location name and chainage disagree: '{name}' is given at Ch. {ch}, but {anchor} is at "
                "Ch. {anchor_ch} ({dist_km} km apart, tolerance {tol_km} km).",
        "action": "Correct the location description or the chainage of the survey station; confirm which "
                  "homogeneous section the count represents.",
        "pass": "Survey locations agree with the chainages of the named places",
    },
    "duplicate_structure": {
        "fail": "Two structures are listed at nearly the same chainage: {a} at Ch. {ch_a} and {b} at Ch. {ch_b}.",
        "action": "Confirm whether these are two structures or one duplicated entry and correct the schedule.",
        "pass": "No duplicate structure entries found",
    },
    "structure_order": {
        "fail": "Structure {id} (existing Ch. {existing}, design Ch. {design}) is out of sequence with its "
                "neighbours; the design chainage may be mistyped or swapped.",
        "action": "Verify the existing and design chainages of this structure against the strip plan.",
        "pass": "Structure chainages increase consistently on both axes",
    },
    "length_vs_chainage": {
        "fail": "Stated length of {what} (Ch. {from} to Ch. {to}) is {stated} m, but the chainage difference is "
                "{computed} m (difference {diff} m).",
        "action": "Correct the stated length or the chainages.",
        "pass": "Stated lengths agree with chainage differences",
    },
    "contiguity": {
        "fail": "Sections are not contiguous on the {axis} axis: a section ends at Ch. {end} and the next starts at "
                "Ch. {start} ({kind} of {gap} m).",
        "action": "Close the {kind} in the section table or explain the excluded length.",
        "pass": "Sections are contiguous",
    },
    "stated_total": {
        "fail": "Stated total of {what} does not match its rows: stated {stated}, rows sum to {computed} "
                "({n} rows, difference {diff}).",
        "action": "Recompute the total from the rows and correct the table; check whether a row is missing or "
                  "mistyped.",
        "pass": "Stated totals agree with the sum of their rows",
    },
    "traffic_total": {
        "fail": "Recomputed traffic total differs from the stated total at {location}: categories sum to "
                "{computed}, stated {stated} (difference {diff}).",
        "action": "Recompute the total from the category counts; if the difference comes from rounding of "
                  "averages, state the rounding convention.",
        "pass": "Traffic totals agree with the sum of vehicle categories",
    },
    "district_split": {
        "fail": "District-wise lengths sum to {computed} m, but the project length is {total} m (difference {diff} m).",
        "action": "Reconcile the district split with the project length.",
        "pass": "District-wise split adds up to the project length",
    },
    "protected_segments": {
        "fail": "The {category} length stated in the text ({stated} m) differs from the sum of the mapped segments "
                "({computed} m, {n} segments).",
        "action": "Reconcile the stated length with the land-use schedule.",
        "pass": "Protected-area lengths in text agree with the mapped segments",
    },
    "numbered_sequence": {
        "fail": "Numbered {label} series {lo} to {hi} is incomplete: {missing} not present.",
        "action": "Add the missing item(s) or confirm that the numbering skips them intentionally and renumber.",
        "pass": "Numbered series are complete",
    },
    "structure_type_rows": {
        "fail": "{stated} {type}(s) are stated but the structure schedule has no rows of this type.",
        "action": "Add the schedule rows for this structure type or correct the summary.",
        "pass": "Every structure type in the summary has schedule rows",
    },
    "source_present": {
        "fail": "No {label} was found in the submitted documents, so checks that depend on it were not run.",
        "action": "Upload the {label} or confirm that it is not part of this DPR.",
        "pass": "Source data present",
    },
}


def render(template: str, kind: str, params: dict) -> str:
    if template == "rule":
        return params.get("message" if kind == "fail" else "title", "")
    t = TEMPLATES.get(template, {}).get(kind, "")

    class _D(dict):
        def __missing__(self, key):
            return "?"

    out = t.format_map(_D(params))
    return out[:1].upper() + out[1:]


def action(template: str, params: dict) -> str:
    if template == "rule":
        return params.get("suggested_action", "")
    return render(template, "action", params)
