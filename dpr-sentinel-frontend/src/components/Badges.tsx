import type { Category, ReviewStatus, Severity } from "../types/api";

const SEVERITY_STYLES: Record<Severity, { pill: string; dot: string }> = {
  Critical: {
    pill: "bg-red-50 text-red-800 border-red-200/80",
    dot: "bg-red-500",
  },
  Major: {
    pill: "bg-orange-50 text-orange-800 border-orange-200/80",
    dot: "bg-orange-500",
  },
  Minor: {
    pill: "bg-amber-50 text-amber-800 border-amber-200/80",
    dot: "bg-amber-500",
  },
  Advisory: {
    pill: "bg-sky-50 text-sky-800 border-sky-200/80",
    dot: "bg-sky-500",
  },
};

const STATUS_STYLES: Record<ReviewStatus, string> = {
  pending_review: "bg-slate-100/80 text-slate-700 border-slate-200",
  accepted: "bg-emerald-50 text-emerald-800 border-emerald-200",
  rejected: "bg-rose-50 text-rose-800 border-rose-200",
  commented: "bg-indigo-50 text-indigo-800 border-indigo-200",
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
  const style = SEVERITY_STYLES[severity];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-semibold tracking-tight ${style.pill}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      {severity}
    </span>
  );
}

export function ReviewStatusBadge({ status }: { status: ReviewStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${STATUS_STYLES[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  );
}

export function CategoryBadge({ category }: { category: Category }) {
  return (
    <span className="inline-flex items-center rounded-md border border-slate-200/80 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600">
      {CATEGORY_LABELS[category] ?? category}
    </span>
  );
}

export function ConfidencePill({ confidence }: { confidence: number }) {
  const pct = Math.round(confidence * 100);
  const color =
    pct >= 85
      ? "text-emerald-700 bg-emerald-50/80 border-emerald-200/80"
      : pct >= 70
      ? "text-amber-700 bg-amber-50/80 border-amber-200/80"
      : "text-rose-700 bg-rose-50/80 border-rose-200/80";
  return (
    <span
      className={`inline-flex items-center rounded-md border px-1.5 py-0.5 text-[11px] font-medium tabular-nums ${color}`}
      title="Extraction / finding confidence"
    >
      {pct}% conf
    </span>
  );
}
