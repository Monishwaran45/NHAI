import { ExternalLink, FileText, X } from "lucide-react";
import { api } from "../api/client";
import { splitHighlightedSpan } from "../domain/appraisal";
import { useAsyncResource } from "../hooks/useAsyncResource";
import type { Evidence } from "../types/api";

interface PageEvidenceModalProps {
  evidence: Evidence | null;
  onClose: () => void;
}

export function PageEvidenceModal({ evidence, onClose }: PageEvidenceModalProps) {
  const docId = evidence?.document_id ?? null;
  const pageNum = evidence?.page ?? null;

  const { data: pageData, loading, error } = useAsyncResource(
    () => api.getDocumentPage(docId ?? "", pageNum ?? 1),
    [docId, pageNum],
    Boolean(docId && pageNum)
  );

  if (!evidence) {
    return null;
  }

  const segments = pageData
    ? splitHighlightedSpan(pageData.text || "(Empty page text)", evidence.raw_text)
    : [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div className="flex max-h-[88vh] w-full max-w-3xl flex-col rounded-xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-slate-600" />
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Source Evidence — {evidence.document ?? evidence.document_id ?? "Document"}
              </h3>
              <p className="text-xs text-slate-500">
                {evidence.page ? `Page ${evidence.page}` : "Page N/A"}
                {evidence.table ? ` • Table ${evidence.table}` : ""}
                {evidence.row !== null && evidence.row !== undefined ? ` • Row ${evidence.row}` : ""}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {evidence.document_id && (
              <a
                href={api.documentFileUrl(evidence.document_id)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Open Original File
              </a>
            )}
            <button
              type="button"
              onClick={onClose}
              className="rounded-md p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 cursor-pointer"
              aria-label="Close evidence viewer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="overflow-y-auto p-5 space-y-4">
          {evidence.raw_text && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-amber-800">
                Matched Source Span
              </div>
              <p className="mt-1 font-mono text-xs text-slate-900">{evidence.raw_text}</p>
            </div>
          )}

          {loading && <p className="text-xs text-slate-500">Loading page text...</p>}
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              {error}
            </div>
          )}

          {pageData && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                  {pageData.has_text_layer ? "Native Text Layer" : "No Text Layer"}
                </span>
                {Boolean(pageData.ocr) && (
                  <span className="rounded bg-indigo-100 px-2 py-0.5 font-medium text-indigo-800">
                    OCR Extracted
                  </span>
                )}
                <span className="tabular-nums">{pageData.words?.length ?? 0} word boxes indexed</span>
                {evidence.bbox && (
                  <span className="font-mono text-[11px] text-slate-500">
                    bbox: [{evidence.bbox.map((n) => Math.round(n)).join(", ")}]
                  </span>
                )}
              </div>
              <pre className="max-h-[48vh] overflow-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-800">
                {segments.map((seg, idx) =>
                  seg.highlighted ? (
                    <mark key={idx} className="rounded bg-amber-200 px-0.5 font-semibold text-slate-900">
                      {seg.text}
                    </mark>
                  ) : (
                    <span key={idx}>{seg.text}</span>
                  )
                )}
              </pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
