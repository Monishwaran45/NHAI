"""Build the reconstructed NH-753B canonical fixture.

IMPORTANT: this is NOT extracted from the DPR. It reconstructs, in the
canonical record format, the figures quoted in the concept note's preliminary
review (Section 7), so the pipeline can be demonstrated end to end before the
real pages are ingested. Values the note does not give (most chainages,
structure lengths, category counts) are placeholders chosen to be internally
consistent, so that only the discrepancies the note reports show up.
Replace this fixture with records ingested from the actual DPR files.

Run:  python tests/fixtures/build_nh753b_fixture.py
"""
from __future__ import annotations

import json
from pathlib import Path

DOC = {"summary": "NH753B review summary (reconstructed)", "schedule": "Schedule (reconstructed)",
       "traffic": "Traffic report (reconstructed)", "design": "Design report (reconstructed)",
       "tcs": "TCS index (reconstructed)", "env": "Environment chapter (reconstructed)"}


def rec(kind, doc, table=None, row=None, raw=None, method="manual", **data):
    return {"kind": kind, "data": data,
            "provenance": {"document_name": DOC[doc], "table": table, "row": row, "raw_text": raw,
                           "method": method, "confidence": 1.0}}


def build() -> list[dict]:
    R = []
    R.append(rec("project", "summary", name="NH-753B GJ/MH Border - Sagbara - Dediapada - Netrang",
                 design_start_m=116670, design_end_m=172900, stated_length_m=56230, mode="HAM"))

    # Sections: contiguous on both axes; the existing-design offset changes along the road.
    sections = [  # id, ex_from, ex_to, de_from, de_to, district
        ("S1", 100000, 117050, 116670, 134000, "Narmada"),
        ("S2", 117050, 133900, 134000, 150500, "Narmada"),
        ("S3", 133900, 156000, 150500, 172740, "Bharuch"),
        ("S4", 156000, 156160, 172740, 172900, "Bharuch"),
    ]
    for i, (sid, ef, et, df, dt, dist) in enumerate(sections, 1):
        R.append(rec("section", "schedule", "Project sections", i, section_id=sid, existing_from_m=ef,
                     existing_to_m=et, design_from_m=df, design_to_m=dt, stated_length_m=dt - df,
                     length_axis="design", district=dist, lane_config="2L+PS"))
    R.append(rec("district_split", "summary", "District split", 1, district="Narmada", stated_length_m=33830))
    R.append(rec("district_split", "summary", "District split", 2, district="Bharuch", stated_length_m=22400))

    # O-02: text says the last 0.160 km is already four-lane; the table says 2L+PS.
    R.append(rec("lane_statement", "design", raw="The last 0.160 km of the project road is already four-lane.",
                 method="text", position="last", length_m=160.0, lanes="4L", existing=True, source="text"))

    # Structures. O-01: summary states 20 minor bridges, the schedule has 21 rows.
    def ex_of(design):  # existing chainage consistent with the section map
        for _, ef, et, df, dt, _ in sections:
            if df <= design <= dt:
                return int(round(ef + (design - df) * (et - ef) / (dt - df)))
    mnb = [118200, 120950, 122400, 125030, 127800, 129650, 131900, 135400, 137250, 139900, 141600, 143850,
           146200, 148950, 151700, 154300, 157800, 160450, 163900, 167200, 170350]
    for i, ch in enumerate(mnb, 1):
        R.append(rec("structure", "schedule", "List of minor bridges", i, structure_id=f"MNB-{i}",
                     type="minor_bridge", existing_ch_m=ex_of(ch), design_ch_m=ch,
                     span_arrangement="3 x 10.0 m", total_length_m=30.0 + (i % 3) * 5, deck_width_m=12.5))
    for i, ch in enumerate([133150, 159600], 1):
        R.append(rec("structure", "schedule", "List of major bridges", i, structure_id=f"MJB-{i}",
                     type="major_bridge", existing_ch_m=ex_of(ch), design_ch_m=ch,
                     span_arrangement="6 x 25.0 m", total_length_m=150.0, deck_width_m=12.5))
    R.append(rec("structure_summary", "summary", "Abstract of structures", 1, type="minor_bridge", stated_count=20))
    R.append(rec("structure_summary", "summary", "Abstract of structures", 2, type="major_bridge", stated_count=2))

    # Design speed. O-04: restricted-speed rows sum to 24,756 m, stated total 24,760 m.
    ds = [(118000, 126420, 80), (128000, 134115, 60), (140000, 145301, 80), (150000, 154920, 60)]
    for i, (a, b, v) in enumerate(ds, 1):
        R.append(rec("design_speed_section", "design", "Restricted design speed sections", i,
                     from_m=a, to_m=b, design_speed_kmph=v, stated_length_m=b - a, restricted=True))
    R.append(rec("stated_total", "design", "Restricted design speed sections", 5,
                 subject="design_speed_section.stated_length_m", value=24760,
                 scope="Restricted design speed sections", label="restricted-speed section lengths (m)"))
    for i, (cid, ch, r, v) in enumerate([("HC-1", 121300, 400, 80), ("HC-2", 130100, 180, 60),
                                          ("HC-3", 147800, 700, 100)], 1):
        R.append(rec("horizontal_curve", "design", "Horizontal curves", i, curve_id=cid, design_ch_m=ch,
                     radius_m=r, design_speed_kmph=v))

    # Named places (exact positions from the junction list).
    R.append(rec("named_place", "schedule", "Major junctions", 1, name="Sagbara Chokdi", design_ch_m=123410))
    R.append(rec("named_place", "schedule", "Major junctions", 2, name="Dediyapada Bypass", design_ch_m=146900))

    # Traffic. O-03: peak-hour PCU below 0.5 x vehicles. O-08: ADT total 13,794 vs categories 13,796.
    for i, (loc, ch, d, v, p) in enumerate([("Dediyapada Bypass", 146900, "UP", 3530, 1050),
                                             ("Dediyapada Bypass", 146900, "DOWN", 3507, 350),
                                             ("Sagbara Chokdi", 123410, "UP", 3679, 1116),
                                             ("Sagbara Chokdi", 123410, "DOWN", 3205, 933)], 1):
        R.append(rec("traffic_count", "traffic", "Peak hour traffic", i, location=loc, location_ch_m=ch,
                     direction=d, period="peak hour", vehicles_total=v, pcu_total=p))
    cats = {"Car/Jeep/Van": 5120, "Two wheeler": 3846, "Auto": 612, "Bus": 410, "LCV": 1180, "2-Axle": 1205,
            "3-Axle": 803, "MAV": 520, "Tractor": 100}           # sums to 13,796
    R.append(rec("traffic_count", "traffic", "Average daily traffic", 1, location="Netrang", location_ch_m=171500,
                 period="7-day ADT", vehicles_total=13794, pcu_total=24310.0, categories=cats))
    # O-05 and O-07: survey station "near Sagbara" at Ch 137+800; 7-day average over 7-14 March 2026.
    R.append(rec("traffic_survey", "traffic", "Survey locations", 1, location="Near Sagbara",
                 location_ch_m=137800, start_date="2026-03-07", end_date="2026-03-14", averaging_basis_days=7))

    # TCS. O-06: TCS-9 missing from the index.
    for i, n in enumerate([1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12], 1):
        R.append(rec("tcs_index", "tcs", "TCS index", i, tcs_id=f"TCS-{n}"))
    for i, (t, a, b) in enumerate([("TCS-1", 116670, 134000), ("TCS-3", 134000, 150500),
                                    ("TCS-5", 150500, 172740), ("TCS-12", 172740, 172900)], 1):
        R.append(rec("tcs_reference", "schedule", "TCS application", i, tcs_id=t, design_from_m=a, design_to_m=b))

    # Land use. O-09: 2.76 km along a wildlife sanctuary; only Forest Clearance mentioned.
    lu = [("agricultural", 116670, 140000), ("forest", 140000, 145500), ("wildlife_sanctuary", 145500, 146900),
          ("built_up", 146900, 148200), ("wildlife_sanctuary", 148200, 149560), ("agricultural", 149560, 172900)]
    for i, (c, a, b) in enumerate(lu, 1):
        R.append(rec("land_use", "env", "Land use along the alignment", i, category=c, from_m=a, to_m=b,
                     stated_length_m=b - a))
    R.append(rec("stated_total", "env", "Land use along the alignment", 7, subject="land_use.stated_length_m",
                 value=56230, scope="Land use along the alignment", label="land-use lengths (m)"))
    R.append(rec("land_use", "env", raw="The alignment runs for 2.76 km along the boundary of the wildlife sanctuary.",
                 method="text", category="wildlife_sanctuary", stated_length_m=2760.0, source="text"))
    R.append(rec("clearance", "env", raw="Forest Clearance", method="text", name="Forest Clearance", source="text"))
    return R


if __name__ == "__main__":
    out = Path(__file__).with_name("nh753b_reconstructed.json")
    out.write_text(json.dumps({"notice": __doc__.strip().splitlines()[2:8], "records": build()}, indent=1))
    print(f"wrote {out} ({len(build())} records)")
