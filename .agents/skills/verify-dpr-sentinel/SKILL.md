---
name: verify-dpr-sentinel
description: >-
  End-to-end verification for NHAI DPR Sentinel (React/Vite Appraisal Workbench + FastAPI backend).
  Use when verifying UI flows, validation runs, evidence inspection, officer review persistence,
  report exports, or API integration against an isolated local stack.
---

# Verify DPR Sentinel

End-to-end verification skill for **NHAI DPR Sentinel** (`dpr-sentinel-frontend/` + `dpr-sentinel-backend/`).

## Surface & Architecture Summary
- **Primary surface**: Web UI (`http://127.0.0.1:15173` during verification) backed by FastAPI (`http://127.0.0.1:18000`).
- **Secondary surfaces**: FastAPI REST API (`/health`, `/projects`, `/documents`, `/records`, `/runs`, `/observations`, `/review`, `/export`, `/rules`) and CLI (`python -m dpr_sentinel.cli demo`).
- **Isolation**: Two instances can run side by side by overriding `DPR_DATA_DIR`, `DPR_DB_PATH`, backend `--port` (`18000`), and frontend `VITE_API_BASE_URL` + Vite `--port` (`15173`). Never drive the user's default `8000`/`5173` or `./data/` directory.

---

## Launch

Start an isolated backend + built/dev frontend pair on dedicated ports (`18000` / `15173`) with an empty temp `DPR_DATA_DIR` and `DPR_DB_PATH` using the shipped PowerShell helper:

```powershell
powershell -ExecutionPolicy Bypass -File c:\projects\NHAI\.agents\skills\verify-dpr-sentinel\scripts\verify_env.ps1 -Action launch -EvidenceDir "<EVIDENCE_DIR>"
```

- **Ready signal**: The helper waits until `GET http://127.0.0.1:18000/health` returns `{"status":"ok",...}` AND `http://127.0.0.1:15173/` returns HTTP 200, writes `<EVIDENCE_DIR>/pids.json`, prints the metadata JSON, and stays alive as a daemon.
- **Important (Antigravity on Windows)**: Run `launch` with `IsDaemon: true`, `BypassSandbox: true`, and `WaitMsBeforeAsync: 5000` so Windows job-object cleanup does not terminate the child servers between tool calls and the `browser` subagent can reach `127.0.0.1:15173` and `127.0.0.1:18000`.

---

## Doctor

Read-only check verifying that our isolated instance is healthy, owned by our `pids.json`, and serving the expected endpoints (`/health` and `/rules`):

```powershell
powershell -ExecutionPolicy Bypass -File c:\projects\NHAI\.agents\skills\verify-dpr-sentinel\scripts\verify_env.ps1 -Action doctor -EvidenceDir "<EVIDENCE_DIR>"
```

Run `doctor` first whenever anything looks off before blaming the app.

---

## Drive

1. **Web UI (Primary)**: Delegate to Antigravity's `browser` subagent (`invoke_subagent` with `TypeName: "browser"`, `Model: "flash"`), pointing it at `http://127.0.0.1:15173` and following the target feature file in `features/`.
   - Prefer stable handles: ARIA labels (`aria-label="Reviewing officer name"`, `aria-label="Select validation run"`, `aria-label="Filter by category"`, `aria-label="Filter by review status"`), `id` selectors (`#project-select`, `#new-project-name`, `#doc-class-select`), and button text (`New`, `Run Validation`, `Accept`, `Reject`, `Comment`, `Reset Pending`, `Import Canonical JSON`).
2. **Side-Effect & API Verification**: After driving via UI (or for export/DB assertions), verify persisted state directly via `Invoke-RestMethod` against `http://127.0.0.1:18000` (e.g., `/projects`, `/projects/{pid}/runs/latest`, `/projects/{pid}/observations/{fp}/history`) and inspect downloaded files or SQLite state in `DPR_DB_PATH`.

---

## Evidence

Store all proof artifacts in `<EVIDENCE_DIR>` (recommended: `<Artifact Directory Path>/verify-dpr-sentinel/`):
- **UI actions**: Browser subagent screenshots (`BROWSER_HOST_FACTS` verified) showing both the action state and the resulting state.
- **API / Side effects**: JSON transcripts (`run_result.json`, `review_history.json`) or exported `xlsx`/`pdf`/`json` files saved under `<EVIDENCE_DIR>`.
- **Proof standards**:
  - Exercise the real user path (UI buttons/forms -> FastAPI -> SQLite), never internal setters or test-only shortcuts.
  - Capture both the action and the resulting state (e.g., before/after review status + audit log entry).
  - Verify side effects (DB persistence across reload, exported file non-empty) alongside what is visible.

---

## Cleanup

Tear down ONLY the PIDs and temp data directory recorded in `<EVIDENCE_DIR>/pids.json`. Never kill by process name (`python`, `node`), and never delete `<EVIDENCE_DIR>` proof artifacts:

```powershell
powershell -ExecutionPolicy Bypass -File c:\projects\NHAI\.agents\skills\verify-dpr-sentinel\scripts\verify_env.ps1 -Action cleanup -EvidenceDir "<EVIDENCE_DIR>"
```

Run `cleanup` after every run — including failed runs — so ports `18000`/`15173` and temp directories are never stranded.
