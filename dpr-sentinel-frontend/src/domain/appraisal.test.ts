import { describe, expect, it } from "vitest";
import { createMemoryGateway } from "../api/client";
import type { Observation } from "../types/api";
import {
  countReviewed,
  filterObservations,
  parseRecordsPayload,
  splitHighlightedSpan,
  summarizeSeverities,
  validateReviewDecision,
} from "./appraisal";

const SAMPLE_OBS: Array<Observation> = [
  {
    id: "O-01",
    fingerprint: "fp1",
    check_id: "RECON.STRUCTURE_COUNT",
    severity: "Major",
    category: "cross-document",
    statement: "Minor bridge count mismatch between summary and schedule",
    evidence: [],
    requirement: "Schedule A",
    suggested_action: "Verify count",
    confidence: 0.95,
    status: "pending_review",
    expert_confirmation: false,
    notes: [],
    machine_generated_notice: "Machine-generated, pending officer review.",
  },
  {
    id: "O-02",
    fingerprint: "fp2",
    check_id: "R-GEO-01",
    severity: "Minor",
    category: "rule-based",
    statement: "Curve radius below minimum",
    evidence: [],
    requirement: "IRC:SP:84",
    suggested_action: "Revise radius",
    confidence: 0.9,
    status: "accepted",
    expert_confirmation: true,
    notes: [],
    machine_generated_notice: "Machine-generated, pending officer review.",
  },
];

describe("domain/appraisal", () => {
  it("filters observations and summarizes severities and review counts", () => {
    expect(filterObservations(SAMPLE_OBS, { severity: "Major" })).toHaveLength(1);
    expect(filterObservations(SAMPLE_OBS, { query: "irc:sp:84" })).toHaveLength(1);
    expect(summarizeSeverities(SAMPLE_OBS)).toEqual({
      Critical: 0,
      Major: 1,
      Minor: 1,
      Advisory: 0,
    });
    expect(countReviewed(SAMPLE_OBS)).toBe(1);
  });

  it("validates rejection remarks", () => {
    expect(validateReviewDecision("rejected", "   ")).toBe(
      "A rejection must carry the officer's remarks."
    );
    expect(validateReviewDecision("rejected", "Verified on site")).toBeNull();
    expect(validateReviewDecision("accepted", "")).toBeNull();
  });

  it("parses array or wrapped canonical records JSON", () => {
    const arr = parseRecordsPayload('[{"kind":"structure","data":{"id":"B-1"}}]');
    expect(arr).toHaveLength(1);
    const wrapped = parseRecordsPayload('{"records":[{"kind":"section","data":{"len":10}}]}');
    expect(wrapped).toHaveLength(1);
    expect(() => parseRecordsPayload('{"records":"bad"}')).toThrow();
  });

  it("splits highlighted spans case-insensitively", () => {
    const segments = splitHighlightedSpan("Chainage 12+400 at Sagbara", "sagbara");
    expect(segments).toEqual([
      { text: "Chainage 12+400 at ", highlighted: false },
      { text: "Sagbara", highlighted: true },
    ]);
  });

  it("supports memory gateway adapter for offline project/run/review flows", async () => {
    const gateway = createMemoryGateway();
    const project = await gateway.createProject("NH-753B");
    const run = await gateway.createRun(project.id);
    expect(run.project_id).toBe(project.id);
    await expect(
      gateway.submitReview(project.id, "fp1", { status: "rejected" })
    ).rejects.toThrow("A rejection must carry the officer's remarks");
    const review = await gateway.submitReview(project.id, "fp1", {
      status: "accepted",
      officer: "EE NHAI",
    });
    expect(review.status).toBe("accepted");
  });
});
