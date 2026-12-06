# DPR Sentinel — Backend

Backend for **DPR Sentinel**, an AI-assisted cross-document validation tool for NHAI Detailed Project Report
appraisal (NHAI Innovation Hackathon 8.0). It reads DPR documents, extracts the facts that must agree with each
other, checks them for consistency, completeness and compliance, and returns evidence-linked observations for
officer review.

> Every output is **machine-generated, pending officer review**. The tool assists Principal and Domain Experts and
> Appraisal Committees; it does not replace them.

## Design principles (from the concept note)

| Principle | How the code enforces it |
|---|---|
| Deterministic decisions | Models only *read*. Discrepancies are decided by Python checks and YAML rules evaluated by a whitelisted expression evaluator. Records are ordered by source position, never by ID, so the same input always gives the same observations in the same order. Each run stores an `input_hash` and `rules_version`. |
| Evidence for every observation | Provenance is kept **per field**: document, page, table, row, column, cell bbox, raw text, char span, extraction method, confidence. Observations carry these as `evidence`. |
| Officer in the loop | Every observation starts as `pending_review`. Reviews are keyed by a stable fingerprint, so they carry over to re-runs. Rejections require remarks. Every review is logged. |
| Confined to the sources | Observation text comes from templates filled with the structured finding. Values proposed by the LLM are dropped unless found verbatim in the source span. The LLM endpoint must be localhost. |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # plus: apt install tesseract-ocr  (for scanned pages)

pytest -q                                 # 51 tests (the 2 API tests need fastapi + httpx)
python -m dpr_sentinel.cli demo           # runs the reconstructed NH-753B fixture, writes XLSX/PDF/JSON to ./data/exports
python eval/seeded_errors.py              # seeded-error accuracy test -> eval/results/
uvicorn dpr_sentinel.api.app:app --reload # API on http://127.0.0.1:8000, docs at /docs
```

Configuration is by environment variable (`dpr_sentinel/config.py`): `DPR_DATA_DIR`, `DPR_DB_PATH`, `DPR_RULES_DIR`,
`DPR_OCR_ENGINE` (`tesseract` | `paddle` | `none`), `DPR_LLM_ENABLED=1`, `DPR_LLM_ENDPOINT`, `DPR_LLM_MODEL`,
`DPR_LOW_CONFIDENCE`.

## Architecture

```
upload ─► 1 Ingestion ─► 2 Extraction ─► 3 Canonical store ─► 4 Normalization ─► 5 Validation ─► 6 Observations ─► 7 API / export
          classify       table schemas     SQLite (typed       chainage map       A reconciliation  severity policy    FastAPI
          text layer?    text patterns     records +           entity resolution  B arithmetic      templates          XLSX / PDF / JSON
          OCR if not     local LLM +       provenance)                            C YAML rules      review overlay
                         span check                                               D completeness
```

| Layer | Module | Notes |
|---|---|---|
| Ingestion | `ingestion/readers.py`, `classifier.py`, `ocr.py` | pdfplumber for text, word boxes and tables (cell bboxes kept). Pages under `DPR_MIN_TEXT_CHARS` go to Tesseract (or PaddleOCR). XLSX/CSV sheets become one table each, with cell coordinates as provenance. Text inside table areas is kept out of narrative extraction. |
| Extraction | `extraction/tables.py` | Header-synonym schemas map tables to record kinds; two-row headers ("Existing Chainage" over "From/To") are merged; "Total" rows become `stated_total` records. |
| | `extraction/text_facts.py` | Patterns for structure counts, lane statements, survey dates and averaging basis, clearances, protected-area lengths, named places with chainages, TCS index entries. |
| | `extraction/llm.py` | Optional local model (Ollama API). Only proposes table column mappings (values still parsed by our parsers) and narrative facts that must pass `span_verify`. Refuses non-local endpoints. |
| Store | `store.py` | Plain SQL on SQLite; ports to PostgreSQL. Tables: projects, documents, pages, records, runs, reviews, review_log. |
| Normalization | `normalization/chainage.py` | Piecewise-linear existing→design chainage map built from schedule control points; refuses to extrapolate more than 2 km; flags non-monotonic points. |
| | `normalization/entities.py` | Qualifier stripping (Near, Chokdi, Bypass, Jn…), transliteration folding (Dediyapada→Dediapada), fuzzy matching (rapidfuzz, difflib fallback). |
| Validation | `validation/*.py` | See below. |
| Observations | `observations/` | Severity from `rules/severity_policy.yaml`; wording from `templates.py`; deterministic `O-nn` numbering. |
| Service / API | `service.py`, `api/app.py` | All logic lives in the framework-free service; the API is a thin layer. |

## Validation modules

**A. Cross-document reconciliation** (`reconciliation.py`)
- `RECON.STRUCTURE_COUNT` — stated counts (summary tables, text) vs rows in the structure schedule
- `RECON.LANE_CONFIG` — lane configuration in text ("last 0.160 km is already four-lane") vs the section table
- `RECON.CHAINAGE_WITHIN_LIMITS` — structures, curves, count stations, named places inside project limits
- `RECON.SURVEY_LOCATION` — survey location name vs the chainage of the named place it refers to
- `RECON.DUPLICATE_STRUCTURE`, `RECON.STRUCTURE_ORDER` — duplicates and swapped/mistyped chainages

**B. Arithmetic and internal consistency** (`arithmetic.py`)
- `ARITH.LENGTH_VS_CHAINAGE` (sections, design-speed sections, land use, TCS stretches), `ARITH.SECTION_CONTIGUITY`
- `ARITH.STATED_TOTAL` — every "Total" row recomputed from its table
- `ARITH.TRAFFIC_ROW_TOTAL`, `ARITH.DISTRICT_SPLIT`, `ARITH.PROTECTED_SEGMENTS`
- Tolerances reflect how numbers were produced (`rules/tolerances.yaml`): totals of rounded averages may differ by
  ½ unit per addend → reported as **Advisory**; sums of measured lengths must be exact.

**C. Rule engine** (`rule_engine.py`, `rules/*.yaml`)

| Rule | Check | Status |
|---|---|---|
| R-GEO-01 | Horizontal curve radius ≥ minimum for design speed | draft values |
| R-TRF-01 | PCU ≥ 0.5 × vehicles | factor to confirm |
| R-TRF-02 | Survey period matches averaging basis | |
| R-STR-01 | Minor/major bridge classification vs total length | draft thresholds |
| R-TCS-01 | TCS referenced in schedule exists in TCS index | |
| R-ENV-01 | Clearances implied by land use are mentioned | expert to confirm |

Rules marked draft carry a note on every observation until a highway engineer confirms values and clauses.

**D. Completeness** (`completeness.py`) — gaps in numbered series (TCS-9 missing), summary types without schedule
rows, absent source documents.

### Adding a rule (no code change)

Drop a YAML file in `dpr_sentinel/rules/`:

```yaml
rules:
  - id: R-STR-02
    title: Deck width of minor bridges at least 12 m
    applies_to: structure                 # any record kind, or "project"
    when: "type == 'minor_bridge' and deck_width_m is not None"
    assert: "deck_width_m >= params['min_width_m']"
    params: {min_width_m: 12.0}
    severity: Minor
    requirement: "IRC:SP:84 cl. x.x [to be confirmed]"
    subject: "{structure_id}"
    evidence_fields: [structure_id, design_ch_m, deck_width_m]
    message: "Deck width of {structure_id} at Ch. {design_ch} is {deck_width_m} m, below {min_width_m} m."
    suggested_action: "Revise the deck width or record the justification."
```

Expressions may use record fields, `params[...]`, and these helpers: `lookup(table, key, mode='ceil'|'floor'|'exact')`,
`exists(kind, field, value)`, `missing(kind, field, values)`, `count(kind, **filters)`, `values_of(kind, field)`,
`days_inclusive(a, b)`, `matches(text, regex)`, `label`, `join`, `ch`, `abs/min/max/round/len/sum/ceil/floor`.
Attribute access, imports, comprehensions and lambdas are rejected. Missing inputs make a rule *skipped*, never failed.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/projects` | Create project |
| GET | `/projects`, `/projects/{pid}` | List / detail (documents, runs) |
| POST | `/projects/{pid}/documents` | Upload PDF/XLSX/CSV (multipart `file`, optional `doc_class`, `use_llm`) → ingest + extract |
| POST | `/projects/{pid}/documents/{did}/reextract` | Re-extract, e.g. with a corrected `doc_class` |
| GET | `/documents/{did}/file` | Original file (for the PDF viewer) |
| GET | `/documents/{did}/pages/{n}` | Page text and word boxes (for evidence highlighting) |
| POST | `/projects/{pid}/records/import` | Import canonical records (hand-verified values or fixtures) |
| GET | `/projects/{pid}/records?kind=` | Extracted records with provenance |
| POST | `/projects/{pid}/runs` | Run validation (optional `{"modules": [...]}`) |
| GET | `/projects/{pid}/runs`, `/runs/latest`, `/runs/{run_id}` | Runs |
| GET | `/projects/{pid}/runs/{run_id}/observations?severity=&document=&category=&status=` | Filtered observations |
| GET | `/projects/{pid}/runs/{run_id}/passed` | Checks that passed |
| PUT | `/projects/{pid}/observations/{fingerprint}/review` | `{status: accepted|rejected|commented|pending_review, remarks, officer}` |
| GET | `/projects/{pid}/observations/{fingerprint}/history` | Review log |
| GET | `/projects/{pid}/runs/{run_id}/export?format=xlsx|pdf|json&status=` | Report export |
| GET | `/rules` | Loaded rules with clauses and status |

Each response carries an `X-DPR-Notice: Machine-generated, pending officer review.` header.

The observation record follows Appendix A of the concept note: `id, fingerprint, severity, category, statement,
evidence[{label, value, document, page, table, row, bbox, raw_text, confidence}], requirement, suggested_action,
confidence, status, officer_remarks, reviewed_by, reviewed_at, severity_basis, notes`.

## Sample run (reconstructed fixture)

`tests/fixtures/nh753b_reconstructed.json` rebuilds, in canonical form, the figures quoted in the concept note's
preliminary review. **It is not extracted from the DPR.** Values the note does not give are placeholders chosen to be
internally consistent. On it the pipeline reproduces all nine candidate observations with the concept note's
severities (O-01 to O-09: 3 Major, 3 Minor, 3 Advisory) and lists 18 passed checks. Replace it with records ingested
from the real DPR files before submission.

## Accuracy assessment

- `eval/seeded_errors.py` plants 15 known errors in 5 categories (count mismatch, chainage swap, arithmetic,
  missing reference, parameter violation), runs each alone and all together, and reports per-category precision and
  recall (`eval/results/seeded_errors.md`). On the reconstructed fixture all 15 are detected with no extra
  observations. Because the fixture and the seeds were written together, this proves the checks work as designed;
  it is a regression suite, not a claim about accuracy on real DPRs. Re-run it on records ingested from the real DPR.
- Method 2 (manual verification of each finding on the original sample) and extraction accuracy (share of values
  matched to their source span) still have to be done on the real documents.

## Known limitations

- Table schemas and text patterns are tuned to common DPR layouts; real schedules will need synonyms added in
  `extraction/tables.py` (that is the expected first task once the sample DPR is ingested).
- Drawings/GADs and BOQ are not interpreted (future phases).
- Rule values marked draft must be confirmed by a highway engineer; tolerances need calibration with officers.
- The FastAPI layer is covered by `tests/test_api.py`, which runs once `fastapi` and `httpx` are installed.
