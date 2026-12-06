import type {
  Observation,
  RecordItem,
  ReviewStatus,
  Severity,
} from "../types/api";

export interface ObservationFilters {
  severity?: string;
  category?: string;
  status?: string;
  query?: string;
}

export interface HighlightSegment {
  text: string;
  highlighted: boolean;
}

export function filterObservations(
  observations: Array<Observation>,
  filters: ObservationFilters
): Array<Observation> {
  const q = (filters.query ?? "").trim().toLowerCase();
  return observations.filter((o) => {
    if (filters.severity && o.severity !== filters.severity) {
      return false;
    }
    if (filters.category && o.category !== filters.category) {
      return false;
    }
    if (filters.status && o.status !== filters.status) {
      return false;
    }
    if (q) {
      const hay = `${o.id} ${o.check_id} ${o.statement} ${o.requirement ?? ""}`.toLowerCase();
      if (!hay.includes(q)) {
        return false;
      }
    }
    return true;
  });
}

export function summarizeSeverities(
  observations: Array<Observation>
): Record<Severity, number> {
  const counts: Record<Severity, number> = {
    Critical: 0,
    Major: 0,
    Minor: 0,
    Advisory: 0,
  };
  for (const o of observations) {
    counts[o.severity] = (counts[o.severity] ?? 0) + 1;
  }
  return counts;
}

export function countReviewed(observations: Array<Observation>): number {
  return observations.filter((o) => o.status !== "pending_review").length;
}

export function validateReviewDecision(
  status: ReviewStatus,
  remarks: string
): string | null {
  if (status === "rejected" && remarks.trim().length === 0) {
    return "A rejection must carry the officer's remarks.";
  }
  return null;
}

function isRecordItem(item: unknown): item is RecordItem {
  return typeof item === "object" && item !== null && "kind" in item && "data" in item;
}

export function parseRecordsPayload(rawJson: string): Array<RecordItem> {
  const parsed: unknown = JSON.parse(rawJson);
  const list: unknown = Array.isArray(parsed)
    ? parsed
    : typeof parsed === "object" && parsed !== null && "records" in parsed
      ? parsed.records
      : null;
  if (!Array.isArray(list) || !list.every(isRecordItem)) {
    throw new Error("Expected a JSON array of records or { records: [...] }");
  }
  return list;
}

export function splitHighlightedSpan(
  text: string,
  needle?: string | null
): Array<HighlightSegment> {
  if (!needle || needle.trim().length < 2) {
    return [{ text, highlighted: false }];
  }
  const escaped = needle.replaceAll(/[.*+?^${}()|[\]\\]/g, String.raw`\$&`);
  const parts = text.split(new RegExp(`(${escaped})`, "gi"));
  const lowerNeedle = needle.toLowerCase();
  return parts
    .filter((part) => part.length > 0)
    .map((part) => ({
      text: part,
      highlighted: part.toLowerCase() === lowerNeedle,
    }));
}
