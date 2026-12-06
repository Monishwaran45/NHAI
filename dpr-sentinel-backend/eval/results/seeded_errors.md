# Seeded-error evaluation

Fixture: `nh753b_reconstructed.json`  
Baseline observations (unmodified): 9

**Overall:** recall 100%, precision 100% over 15 seeds

| Category | Seeds | Recall | Precision |
|---|---|---|---|
| arithmetic | 4 | 100% | 100% |
| chainage_swap | 3 | 100% | 100% |
| count_mismatch | 2 | 100% | 100% |
| missing_reference | 3 | 100% | 100% |
| parameter_violation | 3 | 100% | 100% |

| Seed | Category | Error planted | Detected by | Other new observations |
|---|---|---|---|---|
| S01 | count_mismatch | Major bridge count in summary changed 2 -> 3 | RECON.STRUCTURE_COUNT | 0 |
| S02 | count_mismatch | Box culvert summary of 4 with no schedule rows | COMPL.STRUCTURE_TYPE_ROWS, RECON.STRUCTURE_COUNT | 0 |
| S03 | chainage_swap | Design chainages of MNB-5 and MNB-12 swapped | RECON.STRUCTURE_ORDER | 0 |
| S04 | chainage_swap | MNB-18 design chainage mistyped as 180+450 (outside limits) | RECON.CHAINAGE_WITHIN_LIMITS, RECON.STRUCTURE_ORDER | 0 |
| S05 | chainage_swap | Section S2 design end moved 150+500 -> 150+350 (gap) | ARITH.LENGTH_VS_CHAINAGE, ARITH.SECTION_CONTIGUITY | 0 |
| S06 | arithmetic | Bharuch district length 22.400 -> 22.500 km | ARITH.DISTRICT_SPLIT | 0 |
| S07 | arithmetic | Land-use stated total 56,230 -> 56,320 m | ARITH.STATED_TOTAL | 0 |
| S08 | arithmetic | Stated length of section S3 mistyped 22,240 -> 22,420 m | ARITH.LENGTH_VS_CHAINAGE | 0 |
| S09 | arithmetic | Netrang ADT total 13,794 -> 13,594 (outside rounding tolerance) | ARITH.TRAFFIC_ROW_TOTAL | 0 |
| S10 | missing_reference | Schedule applies TCS-14, not in the TCS index | R-TCS-01 | 0 |
| S11 | missing_reference | MNB-8 row deleted from the schedule | COMPL.NUMBERED_SEQUENCE | 0 |
| S12 | missing_reference | National park segment added with no matching clearance | R-ENV-01 | 0 |
| S13 | parameter_violation | Curve HC-2 radius 180 -> 100 m at 60 km/h | R-GEO-01 | 0 |
| S14 | parameter_violation | MNB-3 total length 30 -> 75 m (major bridge by length) | R-STR-01 | 0 |
| S15 | parameter_violation | Netrang ADT PCU 24,310 -> 6,100 (below 0.5 x vehicles) | R-TRF-01 | 0 |

Combined run (all seeds at once): 22 new observations.
