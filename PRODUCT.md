# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
NHAI highway appraisal officers and engineering reviewers evaluating Detailed Project Reports (DPRs) for highway packages (e.g., NH-753B).

## Product Purpose
Provide an AI-assisted, deterministic cross-document validation workbench for NHAI DPR appraisal that surfaces evidence-linked observations (`O-01..O-nn`), lets officers accept/reject/comment with an immutable audit trail, and exports appraisal reports (`XLSX`, `PDF`, `JSON`).

## Positioning
Deterministic Python checks and whitelisted YAML compliance rules with per-field document/page/table/row/bbox provenance and mandatory officer-in-the-loop review (rejections require remarks; reviews carry across re-runs by stable fingerprint).

## Operating Context
- Desktop web workbench (`dpr-sentinel-frontend` on React + Vite + Tailwind CSS) paired with a local FastAPI + SQLite backend (`dpr-sentinel-backend`).
- High information density with tabular monospace figures for chainages (`Ch. 12+400`), lengths, speeds, and confidence scores.
- Prominent machine-generated disclaimer (`Machine-generated, pending officer review.`).

## Capabilities and Constraints
- Multi-format DPR ingestion (`.pdf`, `.xlsx`, `.xlsm`, `.csv`, `.txt`) with optional local Ollama LLM fallback and `doc_class` re-extraction.
- Four validation modules: `reconciliation`, `arithmetic`, `rules` (YAML), and `completeness`.
- Officer review persistence (`accepted`, `rejected`, `commented`, `pending_review`) with required remarks on rejections.
- Read-only YAML compliance rules registry (`/rules`).

## Evidence on Hand
- Reconstructed NH-753B canonical fixture (`dpr-sentinel-backend/tests/fixtures/nh753b_reconstructed.json`) producing 9 candidate observations (3 Major, 3 Minor, 3 Advisory) and 18 passed checks.
- Sample exported reports (`sample_report_nh753b_reconstructed.pdf`, `sample_report_nh753b_reconstructed.xlsx`).

## Product Principles
- **Deterministic decisions over black-box scoring**: Every observation traces to a Python check or YAML rule expression.
- **Evidence-first inspection**: Every finding links to exact document, page, table, row, and raw text span.
- **Officer-in-the-loop accountability**: Machine output is advisory until reviewed and logged by an officer.
- **Clarity under density**: Engineering data (chainages, clauses, confidence) stays scannable without visual clutter.
