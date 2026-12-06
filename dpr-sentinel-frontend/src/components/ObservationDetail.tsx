import { useEffect, useState } from "react";
import {
  AlertCircle,
  Check,
  Clock,
  Eye,
  MessageSquare,
  RotateCcw,
  XCircle,
} from "lucide-react";
import { api } from "../api/client";
import type {
  Evidence,
  Observation,
  ReviewHistoryEntry,
  ReviewStatus,
} from "../types/api";
import {
  CategoryBadge,
  ConfidencePill,
  ReviewStatusBadge,
  SeverityBadge,
} from "./Badges";

interface ObservationDetailProps {
  projectId: string;
  observation: Observation | null;
  officer: string;
  onReviewSubmitted: (updatedFingerprint: string, status: ReviewStatus, remarks: string | null) => void;
  onInspectEvidence: (ev: Evidence) => void;
}

export function ObservationDetail({
  projectId,
  observation,
  officer,
  onReviewSubmitted,
  onInspectEvidence,
}: ObservationDetailProps) {
  const [remarks, setRemarks] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<ReviewHistoryEntry[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  useEffect(() => {
    setError(null);
    setRemarks(observation?.officer_remarks ?? "");
    if (!observation) {
      setHistory([]);
      return;
    }
    let cancelled = false;
    setLoadingHistory(true);
    api
      .getReviewHistory(projectId, observation.fingerprint)
      .then((rows) => {
        if (!cancelled) setHistory(rows);
      })
      .catch(() => {
        if (!cancelled) setHistory([]);
      })
      .finally(() => {
        if (!cancelled) setLoadingHistory(false);
      });
    return () => {
      cancelled = true;
    };
  }, [projectId, observation]);

  if (!observation) {
    return (
      <div className="flex h-full min-h-[420px] items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <div>
          <p className="text-sm font-medium text-slate-700">Select an observation</p>
          <p className="mt-1 text-xs text-slate-500">
            Click any observation on the left to inspect its evidence provenance and record an officer review.
          </p>
        </div>
      </div>
    );
  }

  async function handleReview(status: ReviewStatus) {
    if (!observation) return;
    const trimmedRemarks = remarks.trim();
    if (status === "rejected" && !trimmedRemarks) {
      setError("A rejection must carry the officer's remarks.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await api.submitReview(projectId, observation.fingerprint, {
        status,
        remarks: trimmedRemarks || undefined,
        officer: officer.trim() || "Appraisal Officer",
      });
      const updatedHistory = await api.getReviewHistory(projectId, observation.fingerprint);
      setHistory(updatedHistory);
      onReviewSubmitted(observation.fingerprint, status, trimmedRemarks || null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit review");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-bold text-slate-900">{observation.id}</span>
            <SeverityBadge severity={observation.severity} />
            <CategoryBadge category={observation.category} />
            <ReviewStatusBadge status={observation.status} />
            <ConfidencePill confidence={observation.confidence} />
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500 font-mono">
            <span>check: {observation.check_id}</span>
            <span>•</span>
            <span>fp: {observation.fingerprint}</span>
          </div>
        </div>
      </div>

      {/* Draft / expert confirmation banner */}
      {observation.expert_confirmation && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <span className="font-semibold">Draft Rule — Expert Confirmation Required:</span>{" "}
            Thresholds or clauses for this rule are marked draft and should be confirmed by a highway engineer.
          </div>
        </div>
      )}

      {/* Statement */}
      <div>
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Observation</h3>
        <p className="mt-1 text-sm leading-relaxed text-slate-900">{observation.statement}</p>
      </div>

      {/* Requirement & Suggested Action */}
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Requirement / Reference
          </div>
          <p className="mt-1 text-xs text-slate-800">
            {observation.requirement || "Internal consistency / cross-document check"}
          </p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Suggested Action
          </div>
          <p className="mt-1 text-xs text-slate-800">{observation.suggested_action}</p>
        </div>
      </div>

      {/* Severity basis & notes */}
      {(observation.severity_basis || observation.notes.length > 0) && (
        <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs text-slate-700 space-y-1">
          {observation.severity_basis && (
            <div>
              <span className="font-semibold text-slate-800">Severity basis:</span>{" "}
              {observation.severity_basis}
            </div>
          )}
          {observation.notes.map((n, i) => (
            <div key={i} className="text-slate-600">
              • {n}
            </div>
          ))}
        </div>
      )}

      {/* Evidence Provenance */}
      <div>
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Evidence Provenance ({observation.evidence.length})
          </h3>
          <span className="text-[11px] text-slate-400">{observation.machine_generated_notice}</span>
        </div>
        <div className="mt-2 space-y-2">
          {observation.evidence.map((ev, idx) => (
            <div
              key={idx}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white p-3"
            >
              <div className="min-w-0 flex-1 space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-semibold text-slate-800">{ev.label}:</span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs font-medium text-slate-900">
                    {typeof ev.value === "object" ? JSON.stringify(ev.value) : String(ev.value ?? "—")}
                  </span>
                  <ConfidencePill confidence={ev.confidence} />
                </div>
                <div className="text-[11px] text-slate-500">
                  {ev.document ?? "Canonical record"}
                  {ev.page ? ` • p.${ev.page}` : ""}
                  {ev.table ? ` • table ${ev.table}` : ""}
                  {ev.row !== null && ev.row !== undefined ? ` • row ${ev.row}` : ""}
                </div>
                {ev.raw_text && (
                  <div className="truncate font-mono text-[11px] text-slate-600" title={ev.raw_text}>
                    “{ev.raw_text}”
                  </div>
                )}
              </div>
              {ev.document_id && ev.page && (
                <button
                  type="button"
                  onClick={() => onInspectEvidence(ev)}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 cursor-pointer"
                >
                  <Eye className="h-3.5 w-3.5" />
                  View Page
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Officer Review Panel */}
      <div className="border-t border-slate-200 pt-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
            Officer Review Decision
          </h3>
          {observation.reviewed_by && (
            <span className="text-[11px] text-slate-500">
              Last reviewed by <strong>{observation.reviewed_by}</strong>
              {observation.reviewed_at ? ` at ${new Date(observation.reviewed_at).toLocaleString()}` : ""}
            </span>
          )}
        </div>

        <textarea
          rows={2}
          value={remarks}
          onChange={(e) => setRemarks(e.target.value)}
          placeholder="Officer remarks (required when rejecting an observation)..."
          className="w-full rounded-lg border border-slate-300 p-2.5 text-xs text-slate-900 placeholder-slate-400 focus:border-slate-900 focus:outline-none"
        />

        {error && (
          <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleReview("accepted")}
            className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50 cursor-pointer"
          >
            <Check className="h-3.5 w-3.5" />
            Accept
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleReview("rejected")}
            className="inline-flex items-center gap-1.5 rounded-md bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-50 cursor-pointer"
          >
            <XCircle className="h-3.5 w-3.5" />
            Reject
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleReview("commented")}
            className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50 cursor-pointer"
          >
            <MessageSquare className="h-3.5 w-3.5" />
            Comment
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleReview("pending_review")}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Pending
          </button>
        </div>

        {/* Audit History */}
        <div className="pt-2">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            <Clock className="h-3.5 w-3.5" />
            Review Audit Log
          </div>
          {loadingHistory ? (
            <p className="mt-1 text-xs text-slate-400">Loading history...</p>
          ) : history.length === 0 ? (
            <p className="mt-1 text-xs text-slate-400">No review actions recorded yet.</p>
          ) : (
            <ul className="mt-1.5 space-y-1.5">
              {history.map((entry) => (
                <li
                  key={entry.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-100 bg-slate-50 px-2.5 py-1.5 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <ReviewStatusBadge status={entry.status} />
                    <span className="font-medium text-slate-800">{entry.officer || "Officer"}</span>
                    {entry.remarks && <span className="text-slate-600">— “{entry.remarks}”</span>}
                  </div>
                  <span className="text-[11px] text-slate-400 tabular-nums">
                    {new Date(entry.at).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
