import { describe, expect, it, vi } from "vitest";
import { ApiError, api } from "./client";

describe("DPR Sentinel API client", () => {
  it("builds export and document file URLs cleanly", () => {
    expect(api.documentFileUrl("doc123")).toBe("/api/documents/doc123/file");
    expect(api.exportUrl("p1", "r1", "xlsx")).toBe(
      "/api/projects/p1/runs/r1/export?format=xlsx"
    );
    expect(api.exportUrl("p1", "r1", "pdf", ["accepted", "commented"])).toBe(
      "/api/projects/p1/runs/r1/export?format=pdf&status=accepted&status=commented"
    );
  });

  it("surfaces FastAPI detail message on error responses", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({ detail: "A rejection must carry the officer's remarks" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      api.submitReview("p1", "fp1", { status: "rejected" })
    ).rejects.toThrowError(ApiError);

    await expect(
      api.submitReview("p1", "fp1", { status: "rejected" })
    ).rejects.toThrow("A rejection must carry the officer's remarks");

    vi.unstubAllGlobals();
  });
});
