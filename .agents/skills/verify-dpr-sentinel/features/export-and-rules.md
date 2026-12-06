# Report Export & Rules Registry

Export appraisal run reports (`XLSX`, `PDF`, `JSON`) and inspect loaded YAML compliance rules.

## Sub-features
- Export links (`XLSX`, `PDF`, `JSON`) in the Workbench run control bar.
- Searchable **Rules Registry** tab displaying rule ID, severity, `applies_to`, `requirement`, `when`, `assert`, and `draft` status.

## How to get to it
- **Exports**: On **Appraisal Workbench** with a completed run, use the `XLSX`, `PDF`, or `JSON` buttons on the right side of the run control bar.
- **Rules**: Click the **Rules Registry** tab in the header navigation.

## Driving it with Antigravity
- On **Rules Registry**, verify rules load (including `R-GEO-01`, `R-TRF-01`, `R-STR-01`, etc.) and filter by typing `R-GEO-01` into the search box.
- On **Appraisal Workbench**, verify `GET http://127.0.0.1:18000/projects/{pid}/runs/{run_id}/export?format=json` and `?format=xlsx` return HTTP 200 with non-empty payloads.

## Gotchas
- Exporting `format=pdf` requires `reportlab` in the backend Python environment (`pip install -r requirements.txt`); if `reportlab` is missing, `format=pdf` returns HTTP 500 while `json` and `xlsx` (if `openpyxl` is installed) succeed.
