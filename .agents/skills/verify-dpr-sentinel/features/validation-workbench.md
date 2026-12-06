# Validation Run & Observation Workbench

Execute deterministic validation modules against a project's canonical records and inspect `O-01..O-nn` observations, passed checks, and evidence provenance.

## Sub-features
- Run all or selected validation modules (`reconciliation`, `arithmetic`, `rules`, `completeness`).
- Filter observations by severity KPI cards (`Critical`, `Major`, `Minor`, `Advisory`), category, review status, and search query.
- Toggle between **Observations** and **Passed** tabs.
- Open **View Page** evidence modal for document-backed evidence items.

## How to get to it
1. Ensure the active project has canonical records or uploaded documents.
2. Open the **Appraisal Workbench** tab (default landing view).

## Driving it with Antigravity
- Click **Run Validation** in the run control bar.
- Verify the KPI strip renders severity counts and **Passed Checks** (on the reconstructed NH-753B fixture: 9 observations `O-01`..`O-09` with 3 Major, 3 Minor, 3 Advisory, and 18 passed checks).
- Click a severity KPI card (e.g. `Major`) to filter the list, then click **Clear filters**.
- Click **Passed (18)** to verify passed checks render, then switch back to **Observations**.
- Verify `GET http://127.0.0.1:18000/projects/{pid}/runs/latest` matches the displayed `run_id` and `rules_version`.

## Gotchas
- **View Page** button only renders on evidence items that have both `document_id` and `page` (imported JSON fixtures without ingested PDFs/spreadsheets have `document_id: null`).
- Switching projects resets `selectedRunId` to the new project's latest run.
