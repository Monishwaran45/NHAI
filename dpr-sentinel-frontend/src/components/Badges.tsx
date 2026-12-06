import type { Category, ReviewStatus, Severity } from "../types/api";

const SEVERITY_STYLES: Record<Severity, string> = {
  Critical: "bg-red-100 text-red-800 border-red-300",
  Major: "bg-orange-100 text-orange-800 border-orange-300",
  Minor: "bg-amber-100 text-amber-800 border-amber-300",
  Advisory: "bg-sky-100 text-sky-800 border-sky-300",
};

const STATUS_STYLES: Record<ReviewStatus, string> = {
  pending_review: "bg-slate-100 text-slate-700 border-slate-300",
  accepted: "bg-emerald-100 text-emerald-800 border-emerald-300",
  rejected: "bg-rose-100 text-rose-800 border-rose-300",
  commented: "bg-indigo-100 text-indigo-800 border-indigo-300",
};

const STATUS_LABELS: Record<ReviewStatus, string> = {
  pending_review: "Pending Review",
  accepted: "Accepted",
  rejected: "Rejected",
  commented: "Commented",
};

const CATEGORY_LABELS: Record<Category, string> = {
  "cross-document": "Cross-Document",
  arithmetic: "Arithmetic",
  "rule-based": "Rule-Based",
  completeness: "Completeness",
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-semibold ${SEVERITY_STYLES[severity]}`}
    >
      {severity}
    </span>
  );
}

export function ReviewStatusBadge({ status }: { status: ReviewStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  );
}

export function CategoryBadge({ category }: { category: Category }) {
  return (
    <span className="inline-flex items-center rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
      {CATEGORY_LABELS[category] ?? category}
    </span>
  );
}

export function ConfidencePill({ confidence }: { confidence: number }) {
  const pct = Math.round(confidence * 100);
  const color =
    pct >= 85
      ? "text-emerald-700 bg-emerald-50 border-emerald-200"
      : pct >= 70
      ? "text-amber-700 bg-amber-50 border-amber-200"
      : "text-rose-700 bg-rose-50 border-rose-200";
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium tabular-nums ${color}`}
      title="Extraction / finding confidence"
    >
      {pct}% conf
    </span>
  );
}
