# NHAI DPR Sentinel — Appraisal Workbench

AI-assisted cross-document validation backend and NHAI Government Portal frontend for Detailed Project Report (DPR) appraisal (NHAI Innovation Hackathon 8.0).

> Every output is **machine-generated, pending officer review**. The tool assists Principal and Domain Experts and Appraisal Committees; it does not replace them.

---

## Repository Structure

```text
NHAI/
├── dpr-sentinel-backend/                   # FastAPI service, deterministic validation engine, YAML rules, CLI, and tests
│   ├── dpr_sentinel/                       # Ingestion, extraction, normalization, validation, observations, export
│   ├── tests/                              # 54 automated tests + reconstructed NH-753B fixture
│   ├── eval/                               # Seeded-error evaluation suite (15/15 precision & recall)
│   ├── pyproject.toml                      # uv / setuptools project configuration
│   └── uv.lock                             # Locked Python dependency graph
├── dpr-sentinel-frontend/                  # React + TypeScript + Tailwind v4 NHAI Government Portal UI
│   ├── src/pages/                          # Appraisal Workbench, Documents & Records, Rules Registry
│   ├── src/components/                     # Portal header, Observation Dossier, Evidence modal, Badges
│   └── src/hooks/                          # Appraisal state management & API integration
├── sample_report_nh753b_reconstructed.pdf  # 2-page PDF appraisal report (NH-753B demo fixture)
└── sample_report_nh753b_reconstructed.xlsx # Excel appraisal workbook (Observations, Passed checks, Summary)
```

For deep-dive backend module, YAML expression, and API details, see [`dpr-sentinel-backend/README.md`](dpr-sentinel-backend/README.md).

---

## Quick Start

### 1. Backend (`uv`)

```bash
cd dpr-sentinel-backend
uv sync
```

Run the backend test suite:

```bash
uv run pytest -v
```

*(53 passed, 1 skipped — `test_scanned_page_goes_through_ocr` runs automatically once `tesseract-ocr` is installed on PATH or in `C:\Program Files\Tesseract-OCR\tesseract.exe`; `test_scanned_page_goes_through_ocr_mocked` covers the full OCR pipeline.)*

Run the NH-753B demo pipeline or start the API server:

```bash
uv run dpr-sentinel demo
uv run uvicorn dpr_sentinel.api.app:app --reload
```

### 2. Frontend (`React + Vite`)

```bash
cd dpr-sentinel-frontend
npm install
npm run dev       # http://127.0.0.1:5173 (proxies /api -> http://127.0.0.1:8000)
```

Build and run frontend unit tests:

```bash
npm run build
npm test -- --run # 7 passed (client + appraisal domain tests)
```

---

## Key Capabilities

- **Deterministic Validation:** Cross-document reconciliation (`RECON.*`), arithmetic & tolerance checks (`ARITH.*`), completeness checks (`COMPL.*`), and a whitelisted YAML rule engine (`R-GEO-01`, `R-STR-01`, `R-TRF-01`, `R-TRF-02`, `R-TCS-01`, `R-ENV-01`) with finalized IRC references (`IRC:73`, `IRC:SP:84`, `IRC:5`, `IRC:SP:13`, `IRC:64`, `IRC:9`).
- **Field-Level Provenance:** Every extracted record and observation tracks document, page, table, row, bounding box, raw text span, and confidence.
- **Officer-in-the-Loop & Audit Trail:** Reviews (`accepted`, `rejected` with mandatory remarks, `commented`, `pending_review`) are keyed by stable observation fingerprints and logged across re-runs.
- **Optional Auth & RBAC:** Set `DPR_API_TOKEN` to require `Authorization: Bearer <token>` or `X-API-Token` on mutating endpoints; send `X-Officer-Role: viewer` for read-only enforcement (`403` on mutations).
- **Appraisal Exports:** Export reviewed runs as **XLSX** (3 sheets: `Observations`, `Passed checks`, `Summary`), **PDF** (compact 2-page landscape report), or **JSON**.

---

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `DPR_DATA_DIR` | Uploads & exports directory | `./data` |
| `DPR_DB_PATH` | SQLite database path | `./data/dpr_sentinel.sqlite3` |
| `DPR_API_TOKEN` | Optional Bearer / `X-API-Token` secret | *(disabled)* |
| `DPR_OCR_ENGINE` | `tesseract` \| `paddle` \| `none` | `tesseract` |
| `DPR_LLM_ENABLED` | Enable localhost Ollama fallback (`1`) | `0` |
| `DPR_LLM_ENDPOINT` | Local Ollama endpoint | `http://127.0.0.1:11434/api/generate` |
