import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Database,
  Download,
  FileSpreadsheet,
  RefreshCw,
  Upload,
} from "lucide-react";
import { api } from "../api/client";
import type {
  DocClass,
  ProjectDetail,
  RecordItem,
  RecordKind,
} from "../types/api";
import { ConfidencePill } from "../components/Badges";

interface DocumentsPageProps {
  project: ProjectDetail | null;
  onProjectRefresh: () => Promise<void>;
}

const DOC_CLASSES: Array<DocClass> = [
  "schedule",
  "design_chapter",
  "traffic_report",
  "tcs",
  "drawing",
  "boq",
  "environment",
  "spreadsheet",
  "other",
];

const RECORD_KINDS: Array<RecordKind> = [
  "project",
  "section",
  "chainage_control",
  "structure",
  "structure_summary",
  "design_speed_section",
  "horizontal_curve",
  "stated_total",
  "traffic_count",
  "traffic_survey",
  "named_place",
  "tcs_index",
  "tcs_reference",
  "district_split",
  "land_use",
  "clearance",
  "lane_statement",
  "facility",
  "facility_summary",
];

export function DocumentsPage({ project, onProjectRefresh }: DocumentsPageProps) {
  const [docClass, setDocClass] = useState<string>("");
  const [useLlm, setUseLlm] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [reextractingId, setReextractingId] = useState<string | null>(null);

  const [records, setRecords] = useState<Array<RecordItem>>([]);
  const [loadingRecords, setLoadingRecords] = useState(false);
  const [kindFilter, setKindFilter] = useState<string>("");

  const [showImportModal, setShowImportModal] = useState(false);
  const [importJson, setImportJson] = useState("");
  const [replaceRecords, setReplaceRecords] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState<string | null>(null);

  const fetchRecords = useCallback(async () => {
    if (!project) {
      setRecords([]);
      return;
    }
    setLoadingRecords(true);
    try {
      const list = await api.listRecords(project.id);
      setRecords(list);
    } catch {
      setRecords([]);
    } finally {
      setLoadingRecords(false);
    }
  }, [project]);

  useEffect(() => {
    void fetchRecords();
  }, [fetchRecords]);

  const recordCountsByKind = useMemo(() => {
    const map: Record<string, number> = {};
    for (const r of records) {
      map[r.kind] = (map[r.kind] ?? 0) + 1;
    }
    return map;
  }, [records]);

  const filteredRecords = useMemo(() => {
    if (!kindFilter) {return records;}
    return records.filter((r) => r.kind === kindFilter);
  }, [records, kindFilter]);

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !project) {return;}
    setUploading(true);
    setUploadMessage(null);
    setUploadError(null);
    try {
      const res = await api.uploadDocument(project.id, file, {
        docClass: docClass || undefined,
        useLlm,
      });
      setUploadMessage(
        `Uploaded ${res.filename} (${res.doc_class}) — extracted ${
          res.extraction.records ?? "canonical"
        } records.`
      );
      await Promise.all([onProjectRefresh(), fetchRecords()]);
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleReextract(did: string, newClass: string) {
    if (!project) {return;}
    setReextractingId(did);
    setUploadError(null);
    try {
      await api.reextractDocument(project.id, did, newClass);
      await Promise.all([onProjectRefresh(), fetchRecords()]);
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Re-extraction failed");
    } finally {
      setReextractingId(null);
    }
  }

  async function handleImportJson(e: React.FormEvent) {
    e.preventDefault();
    if (!project) {return;}
    setImporting(true);
    setImportError(null);
    try {
      const parsed: unknown = JSON.parse(importJson);
      const list: unknown = Array.isArray(parsed)
        ? parsed
        : typeof parsed === "object" && parsed !== null && "records" in parsed
          ? parsed.records
          : null;
      if (!Array.isArray(list) || !list.every((item): item is RecordItem => typeof item === "object" && item !== null && "kind" in item && "data" in item)) {
        throw new Error("Expected a JSON array of records or { records: [...] }");
      }
      const res = await api.importRecords(project.id, list, replaceRecords);
      setUploadMessage(`Imported ${res.imported} canonical record(s).`);
      setShowImportModal(false);
      setImportJson("");
      await fetchRecords();
    } catch (error) {
      setImportError(error instanceof Error ? error.message : "Failed to import records");
    } finally {
      setImporting(false);
    }
  }

  if (!project) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
        Select or create a project first to upload DPR documents and inspect canonical records.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Upload DPR Document</h2>
            <p className="text-xs text-slate-500">
              Supports PDF, XLSX, XLSM, CSV, and TXT. Tables and text facts are extracted with field-level provenance.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowImportModal(true)}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 cursor-pointer"
          >
            <Database className="h-3.5 w-3.5" />
            Import Canonical JSON
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800">
            <Upload className="h-3.5 w-3.5" />
            {uploading ? "Ingesting & Extracting..." : "Select File to Upload"}
            <input
              type="file"
              accept=".pdf,.xlsx,.xlsm,.csv,.txt"
              disabled={uploading}
              onChange={handleFileUpload}
              className="hidden"
            />
          </label>

          <div className="flex items-center gap-2">
            <label htmlFor="doc-class-select" className="text-xs text-slate-600">
              Class override:
            </label>
            <select
              id="doc-class-select"
              value={docClass}
              onChange={(e) => setDocClass(e.target.value)}
              className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
            >
              <option value="">Auto-detect</option>
              {DOC_CLASSES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <label className="inline-flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={useLlm}
              onChange={(e) => setUseLlm(e.target.checked)}
              className="rounded border-slate-300 text-slate-900"
            />
            Use local LLM fallback (Ollama)
          </label>
        </div>

        {uploadMessage && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            {uploadMessage}
          </div>
        )}
        {uploadError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {uploadError}
          </div>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-slate-900">
            Ingested Documents ({project.documents.length})
          </h2>
        </div>
        {project.documents.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-500">
            No documents uploaded to this project yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Filename</th>
                  <th className="px-4 py-2.5 font-semibold">Document Class</th>
                  <th className="px-4 py-2.5 font-semibold">Pages</th>
                  <th className="px-4 py-2.5 font-semibold">Uploaded</th>
                  <th className="px-4 py-2.5 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {project.documents.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-2.5 font-medium text-slate-900 flex items-center gap-2">
                      <FileSpreadsheet className="h-4 w-4 text-slate-400" />
                      {doc.filename}
                    </td>
                    <td className="px-4 py-2.5">
                      <select
                        value={doc.doc_class}
                        disabled={reextractingId === doc.id}
                        onChange={(e) => handleReextract(doc.id, e.target.value)}
                        aria-label={`Change doc class for ${doc.filename}`}
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800"
                      >
                        {DOC_CLASSES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                      {reextractingId === doc.id && (
                        <RefreshCw className="ml-2 inline h-3.5 w-3.5 animate-spin text-slate-500" />
                      )}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-slate-700">{doc.pages}</td>
                    <td className="px-4 py-2.5 tabular-nums text-slate-500">
                      {new Date(doc.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <a
                        href={api.documentFileUrl(doc.id)}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3 w-3" />
                        File
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3.5">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Canonical Extracted Records ({filteredRecords.length})
            </h2>
            <p className="text-xs text-slate-500">
              Normalized facts stored in SQLite with per-field provenance.
            </p>
          </div>
          <select
            value={kindFilter}
            onChange={(e) => setKindFilter(e.target.value)}
            aria-label="Filter records by kind"
            className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
          >
            <option value="">All Record Kinds ({records.length})</option>
            {RECORD_KINDS.map((k) => (
              <option key={k} value={k}>
                {k} {recordCountsByKind[k] ? `(${recordCountsByKind[k]})` : ""}
              </option>
            ))}
          </select>
        </div>

        {loadingRecords ? (
          <div className="p-6 text-center text-xs text-slate-500">Loading records...</div>
        ) : filteredRecords.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-500">
            No canonical records found for this filter.
          </div>
        ) : (
          <div className="max-h-[460px] overflow-auto">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Kind</th>
                  <th className="px-4 py-2.5 font-semibold">Data</th>
                  <th className="px-4 py-2.5 font-semibold">Source</th>
                  <th className="px-4 py-2.5 font-semibold">Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredRecords.map((rec, idx) => (
                  <tr key={rec.id ?? idx} className="hover:bg-slate-50/60 align-top">
                    <td className="px-4 py-2.5 font-mono text-[11px] font-semibold text-slate-800 whitespace-nowrap">
                      {rec.kind}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-700">
                      <div className="max-w-2xl break-words">
                        {JSON.stringify(rec.data)}
                      </div>
                    </td>
                    <td className="px-4 py-2.5 text-[11px] text-slate-500 whitespace-nowrap">
                      {rec.provenance?.document_name ?? "manual"}
                      {rec.provenance?.page ? ` p.${rec.provenance.page}` : ""}
                      {rec.provenance?.table ? ` (${rec.provenance.table})` : ""}
                    </td>
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      <ConfidencePill confidence={rec.confidence} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {showImportModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-2xl rounded-xl border border-slate-200 bg-white p-5 shadow-xl">
            <h3 className="text-base font-semibold text-slate-900">Import Canonical Records (JSON)</h3>
            <p className="mt-1 text-xs text-slate-500">
              Paste canonical records JSON (such as <code>tests/fixtures/nh753b_reconstructed.json</code>).
            </p>
            <form onSubmit={handleImportJson} className="mt-3 space-y-3">
              <textarea
                rows={10}
                required
                value={importJson}
                onChange={(e) => setImportJson(e.target.value)}
                placeholder='[{"kind": "structure", "data": {...}}]'
                className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
              />
              <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={replaceRecords}
                  onChange={(e) => setReplaceRecords(e.target.checked)}
                  className="rounded border-slate-300"
                />
                Replace existing project records before importing
              </label>
              {importError && (
                <div className="rounded bg-rose-50 px-3 py-2 text-xs text-rose-700 border border-rose-200">
                  {importError}
                </div>
              )}
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowImportModal(false)}
                  className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={importing}
                  className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
                >
                  {importing ? "Importing..." : "Import Records"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
