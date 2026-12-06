# Project Creation & Canonical Import

Create a new DPR project in the header and populate it with canonical records (`nh753b_reconstructed.json`) or uploaded DPR documents.

## Sub-features
- Create project via **New** button modal (`#new-project-name`).
- Switch active project via `#project-select`.
- Import canonical JSON records via **Import Canonical JSON** modal on **Documents & Records**.
- Upload `.pdf`, `.xlsx`, `.xlsm`, `.csv`, `.txt` files with optional `doc_class` override and re-extract.

## How to get to it
1. Open `http://127.0.0.1:15173`.
2. Click **New** in the top header bar, enter a project name (e.g. `NH-753B Verification`), and submit **Create Project**.
3. Click the **Documents & Records** tab in the header navigation.

## Driving it with Antigravity
- Use the `browser` subagent to click `button:has-text("New")`, fill `#new-project-name`, and click `Create Project`.
- Verify `#project-select` updates to the new project.
- Navigate to **Documents & Records**, click **Import Canonical JSON**, paste the contents of `c:\projects\NHAI\dpr-sentinel-backend\tests\fixtures\nh753b_reconstructed.json` (wrapped or array), and click **Import Records**.
- Verify the **Canonical Extracted Records** table populates and `GET http://127.0.0.1:18000/projects/{pid}/records` returns the imported count.

## Gotchas
- **Backend `POST /projects` removed (`43d7405`)**: `dpr_sentinel/api/app.py` currently only exposes `GET /projects`, so clicking **Create Project** in the UI returns HTTP `405 Method Not Allowed` (`detail: "Method Not Allowed"`). Creating a project requires either restoring `@app.post("/projects")` on the backend or seeding SQLite via `DPRService.create_project()` / `python -m dpr_sentinel.cli demo` before launching.
- `nh753b_reconstructed.json` is an object `{ "records": [...] }` or array; `parseRecordsPayload` accepts both.
- Uploading scanned PDFs without `tesseract-ocr` installed on PATH falls back to empty text unless `DPR_OCR_ENGINE=none`.
