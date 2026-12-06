# Officer-in-the-Loop Review & Audit Log

Record officer review decisions (`accepted`, `rejected`, `commented`, `pending_review`) on observations and verify audit log persistence.

## Sub-features
- Set reviewing officer identity in the header input (`aria-label="Reviewing officer name"`).
- Rejecting without remarks is blocked with an inline validation error (`A rejection must carry the officer's remarks.`).
- Submitting `Accept`, `Reject`, `Comment`, or `Reset Pending` updates the observation status badge, KPI reviewed counter, and **Review Audit Log**.
- Decisions persist in SQLite across page reloads and subsequent validation runs (keyed by observation `fingerprint`).

## How to get to it
1. On **Appraisal Workbench**, select an observation (e.g. `O-01`) from the left pane.
2. Scroll to **Officer Review Decision** in the right pane.

## Driving it with Antigravity
- Set `aria-label="Reviewing officer name"` to `EE NHAI Test`.
- Click **Reject** with an empty remarks textarea; verify the error `A rejection must carry the officer's remarks.` appears and no review is recorded.
- Enter remarks (`Verified against Schedule B`), click **Accept**, and verify:
  - Status badge updates to `Accepted`.
  - **Review Audit Log** shows the new entry with `EE NHAI Test` and the remarks.
  - `GET http://127.0.0.1:18000/projects/{pid}/observations/{fingerprint}/history` returns the persisted entry.

## Gotchas
- Rejections strictly require non-empty remarks (both client-side in `validateReviewDecision` and server-side with HTTP 422).
