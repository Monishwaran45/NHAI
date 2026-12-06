import { useMemo, useState } from "react";
import {
  CheckCircle2,
  Download,
  Filter,
  Play,
  RefreshCw,
  Search,
} from "lucide-react";
import { api } from "../api/client";
import {
  CategoryBadge,
  ReviewStatusBadge,
  SeverityBadge,
} from "../components/Badges";
import { ObservationDetail } from "../components/ObservationDetail";
import { PageEvidenceModal } from "../components/PageEvidenceModal";
import {
  countReviewed,
  filterObservations,
  summarizeSeverities,
} from "../domain/appraisal";
import type {
  Evidence,
  ProjectDetail,
  ReviewStatus,
  RunResult,
  Severity,
  ValidationModule,
} from "../types/api";

interface WorkbenchPageProps {
  project: ProjectDetail | null;
  selectedRunId: string | null;
  runResult: RunResult | null;
  loadingRun: boolean;
  runningValidation: boolean;
  runError: string | null;
  officer: string;
  onSelectRun: (runId: string) => void;
  onRunValidation: (modules?: Array<ValidationModule>) => Promise<void>;
  onSubmitReview: (
    fingerprint: string,
    status: ReviewStatus,
    remarks: string | null,
    officer: string
  ) => Promise<void>;
}

const ALL_MODULES: Array<{ id: ValidationModule; label: string }> = [
  { id: "reconciliation", label: "Reconciliation" },
  { id: "arithmetic", label: "Arithmetic" },
  { id: "rules", label: "YAML Rules" },
  { id: "completeness", label: "Completeness" },
];

const SEVERITIES: Array<Severity> = ["Critical", "Major", "Minor", "Advisory"];

export function WorkbenchPage({
  project,
  selectedRunId,
  runResult,
  loadingRun,
  runningValidation,
  runError,
  officer,
  onSelectRun,
  onRunValidation,
  onSubmitReview,
}: WorkbenchPageProps) {
  const [selectedModules, setSelectedModules] = useState<Array<ValidationModule>>([
    "reconciliation",
    "arithmetic",
    "rules",
    "completeness",
  ]);
  const [listMode, setListMode] = useState<"observations" | "passed">("observations");
  const [selectedFingerprint, setSelectedFingerprint] = useState<string | null>(null);
  const [inspectingEvidence, setInspectingEvidence] = useState<Evidence | null>(null);

  const [severityFilter, setSeverityFilter] = useState<string>("");
  const [categoryFilter, setCategoryFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState("");

  const filteredObservations = useMemo(
    () =>
      filterObservations(runResult?.observations ?? [], {
        severity: severityFilter,
        category: categoryFilter,
        status: statusFilter,
        query: searchQuery,
      }),
    [runResult, severityFilter, categoryFilter, statusFilter, searchQuery]
  );

  const activeFingerprint = useMemo(() => {
    const observations = runResult?.observations ?? [];
    if (selectedFingerprint && observations.some((o) => o.fingerprint === selectedFingerprint)) {
      return selectedFingerprint;
    }
    return observations[0]?.fingerprint ?? null;
  }, [runResult, selectedFingerprint]);

  const selectedObservation = useMemo(() => {
    if (!runResult || !activeFingerprint) {
      return null;
    }
    return runResult.observations.find((o) => o.fingerprint === activeFingerprint) ?? null;
  }, [runResult, activeFingerprint]);

  const severityCounts = useMemo(
    () => summarizeSeverities(runResult?.observations ?? []),
    [runResult]
  );

  const reviewedCount = useMemo(
    () => countReviewed(runResult?.observations ?? []),
    [runResult]
  );

  async function handleRunClick() {
    const modules =
      selectedModules.length === ALL_MODULES.length ? undefined : selectedModules;
    await onRunValidation(modules);
  }

  function toggleModule(mod: ValidationModule) {
    setSelectedModules((prev) =>
      prev.includes(mod) ? prev.filter((m) => m !== mod) : [...prev, mod]
    );
  }

  if (!project) {
    return (
      <div className="surface-card rounded-2xl border-dashed border-slate-300 p-12 text-center">
        <h2 className="text-base font-semibold text-slate-900">No Project Selected</h2>
        <p className="mt-1.5 text-xs text-slate-500">
          Create a new DPR project using the <strong>New</strong> button in the header, then upload DPR documents or import canonical records.
        </p>
      </div>
    );
  }

  const reviewPct =
    runResult && runResult.observations.length > 0
      ? Math.round((reviewedCount / runResult.observations.length) * 100)
      : 0;

  return (
    <div className="space-y-4">
      {/* Official Run Control Bar */}
      <div className="rounded-lg border border-slate-300 border-t-2 border-t-[#0b2447] bg-white px-4 py-3 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={runningValidation || selectedModules.length === 0}
            onClick={handleRunClick}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0b2447] px-4 py-2 text-xs font-semibold text-white hover:bg-[#143666] active:scale-[0.98] transition-[background-color,transform] duration-150 ease-out disabled:opacity-50 cursor-pointer"
          >
            {runningValidation ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            {runningValidation ? "Running Checks..." : "Run Validation"}
          </button>

          <div className="flex flex-wrap items-center gap-1.5 border-l border-slate-200 pl-3">
            {ALL_MODULES.map((m) => {
              const checked = selectedModules.includes(m.id);
              return (
                <label
                  key={m.id}
                  className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium cursor-pointer transition-colors ${
                    checked
                      ? "border-slate-300 bg-slate-100 text-[#0b2447]"
                      : "border-transparent bg-transparent text-slate-500 hover:bg-slate-50"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleModule(m.id)}
                    className="rounded border-slate-300 text-[#0b2447] focus:ring-[#0b2447]"
                  />
                  {m.label}
                </label>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {project.runs.length > 0 && (
            <select
              value={selectedRunId ?? ""}
              onChange={(e) => onSelectRun(e.target.value)}
              aria-label="Select validation run"
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 focus:border-[#0b2447] focus:outline-none"
            >
              {project.runs.map((r) => (
                <option key={r.id} value={r.id}>
                  Run {r.id.slice(0, 8)} ({new Date(r.created_at).toLocaleString()})
                </option>
              ))}
            </select>
          )}

          {runResult && (
            <div className="inline-flex items-center rounded-md border border-slate-300 bg-slate-50 divide-x divide-slate-300 overflow-hidden">
              {(["xlsx", "pdf", "json"] as const).map((fmt) => (
                <a
                  key={fmt}
                  href={api.exportUrl(project.id, runResult.run_id, fmt)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-[11px] font-semibold uppercase text-[#0b2447] hover:bg-white transition-colors"
                >
                  <Download className="h-3 w-3" />
                  {fmt}
                </a>
              ))}
            </div>
          )}
        </div>
      </div>

      {runError && (
        <div className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          {runError}
        </div>
      )}

      {/* Official Appraisal Summary Strip */}
      {runResult && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {SEVERITIES.map((sev) => {
            const topAccent =
              sev === "Critical"
                ? "border-t-red-600"
                : sev === "Major"
                ? "border-t-orange-500"
                : sev === "Minor"
                ? "border-t-amber-500"
                : "border-t-sky-600";
            return (
              <button
                key={sev}
                type="button"
                onClick={() =>
                  setSeverityFilter((prev) => (prev === sev ? "" : sev))
                }
                className={`rounded-lg border border-slate-300 border-t-4 ${topAccent} bg-white p-3 text-left transition-all cursor-pointer ${
                  severityFilter === sev
                    ? "ring-2 ring-[#0b2447] bg-slate-50"
                    : "hover:bg-slate-50/70"
                }`}
              >
                <div className="flex items-center justify-between">
                  <SeverityBadge severity={sev} />
                  <span className="text-xl font-bold tabular-nums text-[#0b2447]">
                    {severityCounts[sev]}
                  </span>
                </div>
                <div className="mt-2 text-[11px] font-medium text-slate-500">
                  {severityFilter === sev ? "Filter active" : "Click to filter"}
                </div>
              </button>
            );
          })}

          <div className="rounded-lg border border-slate-300 border-t-4 border-t-[#0b2447] bg-white p-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wide text-slate-600">
                Officer Review
              </span>
              <span className="text-[11px] font-bold tabular-nums text-[#0b2447]">
                {reviewPct}%
              </span>
            </div>
            <div className="mt-1 text-xl font-bold tabular-nums text-[#0b2447]">
              {reviewedCount} / {runResult.observations.length}
            </div>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
              <div
                className="h-full bg-[#138808] transition-[width] duration-300"
                style={{ width: `${reviewPct}%` }}
              />
            </div>
          </div>

          <div className="rounded-lg border border-slate-300 border-t-4 border-t-[#138808] bg-white p-3">
            <div className="text-[11px] font-bold uppercase tracking-wide text-slate-600">
              Passed Checks
            </div>
            <div className="mt-1 text-xl font-bold tabular-nums text-[#138808]">
              {runResult.passed_checks.length}
            </div>
            <div className="mt-2 truncate font-mono text-[10px] text-slate-500" title={`input: ${runResult.input_hash}`}>
              rules {runResult.rules_version.slice(0, 8)}
            </div>
          </div>
        </div>
      )}

      {loadingRun ? (
        <div className="rounded-lg border border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
          Loading validation run...
        </div>
      ) : !runResult ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-12 text-center">
          <p className="text-sm font-semibold text-slate-800">No validation runs yet for {project.name}</p>
          <p className="mt-1.5 text-xs text-slate-500">
            Upload DPR documents or import canonical records in <strong>Documents & Records</strong>, then click <strong>Run Validation</strong>.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          {/* Left Pane: Observations Register */}
          <div className="lg:col-span-5">
            <div className="rounded-lg border border-slate-300 bg-white overflow-hidden shadow-xs">
              <div className="border-b border-slate-200 bg-slate-50 p-3 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="inline-flex rounded-md border border-slate-300 bg-white p-0.5">
                    <button
                      type="button"
                      onClick={() => setListMode("observations")}
                      className={`rounded px-3 py-1 text-xs font-semibold cursor-pointer transition-colors ${
                        listMode === "observations"
                          ? "bg-[#0b2447] text-white"
                          : "text-slate-600 hover:text-[#0b2447]"
                      }`}
                    >
                      Observations ({filteredObservations.length})
                    </button>
                    <button
                      type="button"
                      onClick={() => setListMode("passed")}
                      className={`rounded px-3 py-1 text-xs font-semibold cursor-pointer transition-colors ${
                        listMode === "passed"
                          ? "bg-[#0b2447] text-white"
                          : "text-slate-600 hover:text-[#0b2447]"
                      }`}
                    >
                      Passed ({runResult.passed_checks.length})
                    </button>
                  </div>

                  {(severityFilter || categoryFilter || statusFilter || searchQuery) && (
                    <button
                      type="button"
                      onClick={() => {
                        setSeverityFilter("");
                        setCategoryFilter("");
                        setStatusFilter("");
                        setSearchQuery("");
                      }}
                      className="text-[11px] font-semibold text-[#0b2447] underline underline-offset-2 hover:text-[#143666] cursor-pointer"
                    >
                      Clear filters
                    </button>
                  )}
                </div>

                {listMode === "observations" && (
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <div className="relative sm:col-span-3">
                      <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
                      <input
                        type="text"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        placeholder="Search O-nn, check ID, or statement..."
                        className="w-full rounded-md border border-slate-300 bg-white py-1.5 pl-8 pr-3 text-xs focus:border-[#0b2447] focus:outline-none"
                      />
                    </div>
                    <select
                      value={categoryFilter}
                      onChange={(e) => setCategoryFilter(e.target.value)}
                      aria-label="Filter by category"
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-700"
                    >
                      <option value="">All Categories</option>
                      <option value="cross-document">Cross-Document</option>
                      <option value="arithmetic">Arithmetic</option>
                      <option value="rule-based">Rule-Based</option>
                      <option value="completeness">Completeness</option>
                    </select>
                    <select
                      value={statusFilter}
                      onChange={(e) => setStatusFilter(e.target.value)}
                      aria-label="Filter by review status"
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-700"
                    >
                      <option value="">All Statuses</option>
                      <option value="pending_review">Pending Review</option>
                      <option value="accepted">Accepted</option>
                      <option value="rejected">Rejected</option>
                      <option value="commented">Commented</option>
                    </select>
                    <div className="flex items-center gap-1 text-[11px] font-medium text-slate-600 px-1">
                      <Filter className="h-3 w-3" />
                      {filteredObservations.length} shown
                    </div>
                  </div>
                )}
              </div>

              <div className="max-h-[66vh] divide-y divide-slate-200 overflow-y-auto overscroll-contain">
                {listMode === "observations" ? (
                  filteredObservations.length === 0 ? (
                    <div className="p-8 text-center text-xs text-slate-500">
                      No observations match the current filters.
                    </div>
                  ) : (
                    filteredObservations.map((obs) => {
                      const active = obs.fingerprint === activeFingerprint;
                      return (
                        <button
                          key={obs.fingerprint}
                          type="button"
                          onClick={() => setSelectedFingerprint(obs.fingerprint)}
                          className={`w-full p-3.5 text-left transition-colors cursor-pointer border-l-4 ${
                            active
                              ? "border-l-[#FF9933] bg-slate-100/90"
                              : "border-l-transparent bg-white hover:bg-slate-50"
                          }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-1.5">
                            <div className="flex items-center gap-1.5">
                              <span className="font-mono text-xs font-bold text-[#0b2447]">
                                {obs.id}
                              </span>
                              <SeverityBadge severity={obs.severity} />
                              <CategoryBadge category={obs.category} />
                            </div>
                            <ReviewStatusBadge status={obs.status} />
                          </div>
                          <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-slate-800">
                            {obs.statement}
                          </p>
                          <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                            <span className="font-mono">{obs.check_id}</span>
                            <span>{obs.evidence.length} evidence item(s)</span>
                          </div>
                        </button>
                      );
                    })
                  )
                ) : (
                  runResult.passed_checks.map((chk, idx) => (
                    <div
                      key={`${chk.check_id}-${idx}`}
                      className="p-3.5 bg-white border-l-4 border-l-[#138808]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-[#138808]">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {chk.check_id}
                        </span>
                        <CategoryBadge category={chk.category} />
                      </div>
                      <p className="mt-1.5 text-xs leading-relaxed text-slate-800">{chk.statement}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Right Pane: Official Observation Dossier */}
          <div className="lg:col-span-7">
            <ObservationDetail
              projectId={project.id}
              observation={selectedObservation}
              officer={officer}
              onSubmitReview={onSubmitReview}
              onInspectEvidence={(ev) => setInspectingEvidence(ev)}
            />
          </div>
        </div>
      )}

      <PageEvidenceModal
        evidence={inspectingEvidence}
        onClose={() => setInspectingEvidence(null)}
      />
    </div>
  );
}
