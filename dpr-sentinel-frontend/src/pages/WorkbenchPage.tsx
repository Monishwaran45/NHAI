import { useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  Download,
  Filter,
  Play,
  RefreshCw,
  Search,
} from "lucide-react";
import { api } from "../api/client";
import type {
  Evidence,
  ProjectDetail,
  ReviewStatus,
  RunResult,
  Severity,
  ValidationModule,
} from "../types/api";
import {
  CategoryBadge,
  ReviewStatusBadge,
  SeverityBadge,
} from "../components/Badges";
import { ObservationDetail } from "../components/ObservationDetail";
import { PageEvidenceModal } from "../components/PageEvidenceModal";

interface WorkbenchPageProps {
  project: ProjectDetail | null;
  officer: string;
  onProjectRefresh: () => Promise<void>;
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
  officer,
  onProjectRefresh,
}: WorkbenchPageProps) {
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<RunResult | null>(null);
  const [loadingRun, setLoadingRun] = useState(false);
  const [runningValidation, setRunningValidation] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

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

  const loadedRunKeyRef = useRef<string | null>(null);

  useEffect(() => {
    if (!project) {
      setRunResult(null);
      setSelectedRunId(null);
      setSelectedFingerprint(null);
      loadedRunKeyRef.current = null;
      return;
    }
    setSelectedRunId((prev) =>
      prev && project.runs.some((r) => r.id === prev) ? prev : project.runs[0]?.id ?? null
    );
  }, [project]);

  const projectId = project?.id ?? null;

  useEffect(() => {
    if (!projectId || !selectedRunId) {
      setRunResult(null);
      return;
    }
    const runKey = `${projectId}:${selectedRunId}`;
    if (loadedRunKeyRef.current === runKey) {
      return;
    }
    let cancelled = false;
    setLoadingRun(true);
    setRunError(null);
    api
      .getRun(projectId, selectedRunId)
      .then((res) => {
        if (!cancelled) {
          loadedRunKeyRef.current = runKey;
          setRunResult(res);
          setSelectedFingerprint((prev) => {
            if (prev && res.observations.some((o) => o.fingerprint === prev)) {
              return prev;
            }
            return res.observations[0]?.fingerprint ?? null;
          });
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setRunError(error instanceof Error ? error.message : "Failed to load run");
        }
      })
      .finally(() => {
        if (!cancelled) {setLoadingRun(false);}
      });
    return () => {
      cancelled = true;
    };
  }, [projectId, selectedRunId]);

  const filteredObservations = useMemo(() => {
    if (!runResult) {return [];}
    const q = searchQuery.trim().toLowerCase();
    return runResult.observations.filter((o) => {
      if (severityFilter && o.severity !== severityFilter) {return false;}
      if (categoryFilter && o.category !== categoryFilter) {return false;}
      if (statusFilter && o.status !== statusFilter) {return false;}
      if (q) {
        const hay = `${o.id} ${o.check_id} ${o.statement} ${o.requirement ?? ""}`.toLowerCase();
        if (!hay.includes(q)) {return false;}
      }
      return true;
    });
  }, [runResult, severityFilter, categoryFilter, statusFilter, searchQuery]);

  const selectedObservation = useMemo(() => {
    if (!runResult || !selectedFingerprint) {return null;}
    return runResult.observations.find((o) => o.fingerprint === selectedFingerprint) ?? null;
  }, [runResult, selectedFingerprint]);

  const severityCounts = useMemo(() => {
    const counts: Record<Severity, number> = {
      Critical: 0,
      Major: 0,
      Minor: 0,
      Advisory: 0,
    };
    for (const o of runResult?.observations ?? []) {
      counts[o.severity] = (counts[o.severity] ?? 0) + 1;
    }
    return counts;
  }, [runResult]);

  const reviewedCount = useMemo(() => {
    if (!runResult) {return 0;}
    return runResult.observations.filter((o) => o.status !== "pending_review").length;
  }, [runResult]);

  async function handleRunValidation() {
    if (!project) {return;}
    setRunningValidation(true);
    setRunError(null);
    try {
      const modules =
        selectedModules.length === ALL_MODULES.length ? undefined : selectedModules;
      const created = await api.createRun(project.id, modules);
      loadedRunKeyRef.current = `${created.project_id}:${created.run_id}`;
      setRunResult(created);
      setSelectedRunId(created.run_id);
      setSelectedFingerprint(created.observations[0]?.fingerprint ?? null);
      await onProjectRefresh();
    } catch (error) {
      setRunError(error instanceof Error ? error.message : "Validation run failed");
    } finally {
      setRunningValidation(false);
    }
  }

  function handleReviewUpdated(
    fingerprint: string,
    status: ReviewStatus,
    remarks: string | null
  ) {
    setRunResult((prev) => {
      if (!prev) {return prev;}
      return {
        ...prev,
        observations: prev.observations.map((o) =>
          o.fingerprint === fingerprint
            ? {
                ...o,
                status,
                officer_remarks: remarks,
                reviewed_by: officer.trim() || "Appraisal Officer",
                reviewed_at: new Date().toISOString(),
              }
            : o
        ),
      };
    });
  }

  function toggleModule(mod: ValidationModule) {
    setSelectedModules((prev) =>
      prev.includes(mod) ? prev.filter((m) => m !== mod) : [...prev, mod]
    );
  }

  if (!project) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
        <h2 className="text-base font-semibold text-slate-900">No Project Selected</h2>
        <p className="mt-1 text-xs text-slate-500">
          Create a new DPR project using the <strong>New</strong> button in the header, then upload DPR documents or import canonical records.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={runningValidation || selectedModules.length === 0}
            onClick={handleRunValidation}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
          >
            {runningValidation ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            {runningValidation ? "Running Checks..." : "Run Validation"}
          </button>

          <div className="flex flex-wrap items-center gap-2 border-l border-slate-200 pl-3">
            {ALL_MODULES.map((m) => (
              <label
                key={m.id}
                className="inline-flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer"
              >
                <input
                  type="checkbox"
                  checked={selectedModules.includes(m.id)}
                  onChange={() => toggleModule(m.id)}
                  className="rounded border-slate-300 text-slate-900 focus:ring-slate-900"
                />
                {m.label}
              </label>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {project.runs.length > 0 && (
            <select
              value={selectedRunId ?? ""}
              onChange={(e) => setSelectedRunId(e.target.value)}
              aria-label="Select validation run"
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800"
            >
              {project.runs.map((r) => (
                <option key={r.id} value={r.id}>
                  Run {r.id.slice(0, 8)} ({new Date(r.created_at).toLocaleString()})
                </option>
              ))}
            </select>
          )}

          {runResult && (
            <div className="flex items-center gap-1">
              {(["xlsx", "pdf", "json"] as const).map((fmt) => (
                <a
                  key={fmt}
                  href={api.exportUrl(project.id, runResult.run_id, fmt)}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-medium uppercase text-slate-700 hover:bg-slate-100"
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
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {runError}
        </div>
      )}

      {runResult && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {SEVERITIES.map((sev) => (
            <button
              key={sev}
              type="button"
              onClick={() =>
                setSeverityFilter((prev) => (prev === sev ? "" : sev))
              }
              className={`rounded-xl border p-3 text-left transition-colors cursor-pointer ${
                severityFilter === sev
                  ? "border-slate-900 bg-slate-50 ring-1 ring-slate-900"
                  : "border-slate-200 bg-white hover:border-slate-300"
              }`}
            >
              <div className="flex items-center justify-between">
                <SeverityBadge severity={sev} />
                <span className="text-lg font-bold tabular-nums text-slate-900">
                  {severityCounts[sev]}
                </span>
              </div>
              <div className="mt-1 text-[11px] text-slate-500">Click to filter</div>
            </button>
          ))}

          <div className="rounded-xl border border-slate-200 bg-white p-3">
            <div className="text-[11px] font-medium text-slate-500">Officer Review</div>
            <div className="mt-1 text-lg font-bold tabular-nums text-slate-900">
              {reviewedCount} / {runResult.observations.length}
            </div>
            <div className="text-[11px] text-slate-500">reviewed</div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-3">
            <div className="text-[11px] font-medium text-slate-500">Passed Checks</div>
            <div className="mt-1 text-lg font-bold tabular-nums text-emerald-700">
              {runResult.passed_checks.length}
            </div>
            <div className="truncate font-mono text-[10px] text-slate-400" title={`input: ${runResult.input_hash}`}>
              rules {runResult.rules_version.slice(0, 8)}
            </div>
          </div>
        </div>
      )}

      {loadingRun ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
          Loading validation run...
        </div>
      ) : !runResult ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-sm font-medium text-slate-800">No validation runs yet for {project.name}</p>
          <p className="mt-1 text-xs text-slate-500">
            Upload DPR documents or import canonical records in <strong>Documents & Records</strong>, then click <strong>Run Validation</strong>.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <div className="flex flex-col gap-3 lg:col-span-5">
            <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="inline-flex rounded-lg bg-slate-100 p-0.5">
                  <button
                    type="button"
                    onClick={() => setListMode("observations")}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer ${
                      listMode === "observations"
                        ? "bg-white text-slate-900 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    Observations ({filteredObservations.length})
                  </button>
                  <button
                    type="button"
                    onClick={() => setListMode("passed")}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer ${
                      listMode === "passed"
                        ? "bg-white text-slate-900 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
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
                    className="text-[11px] font-medium text-slate-600 hover:text-slate-900 cursor-pointer"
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
                      className="w-full rounded-md border border-slate-300 py-1.5 pl-8 pr-3 text-xs focus:border-slate-900 focus:outline-none"
                    />
                  </div>
                  <select
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                    aria-label="Filter by category"
                    className="rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-700"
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
                    className="rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-700"
                  >
                    <option value="">All Statuses</option>
                    <option value="pending_review">Pending Review</option>
                    <option value="accepted">Accepted</option>
                    <option value="rejected">Rejected</option>
                    <option value="commented">Commented</option>
                  </select>
                  <div className="flex items-center gap-1 text-[11px] text-slate-500 px-1">
                    <Filter className="h-3 w-3" />
                    {filteredObservations.length} shown
                  </div>
                </div>
              )}
            </div>

            <div className="max-h-[68vh] space-y-2 overflow-y-auto pr-0.5">
              {listMode === "observations" ? (
                filteredObservations.length === 0 ? (
                  <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-500">
                    No observations match the current filters.
                  </div>
                ) : (
                  filteredObservations.map((obs) => {
                    const active = obs.fingerprint === selectedFingerprint;
                    return (
                      <button
                        key={obs.fingerprint}
                        type="button"
                        onClick={() => setSelectedFingerprint(obs.fingerprint)}
                        className={`w-full rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                          active
                            ? "border-slate-900 bg-slate-50 ring-1 ring-slate-900"
                            : "border-slate-200 bg-white hover:border-slate-300"
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono text-xs font-bold text-slate-900">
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
                    className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-3.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-emerald-800">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {chk.check_id}
                      </span>
                      <CategoryBadge category={chk.category} />
                    </div>
                    <p className="mt-1.5 text-xs text-slate-800">{chk.statement}</p>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="lg:col-span-7">
            <ObservationDetail
              projectId={project.id}
              observation={selectedObservation}
              officer={officer}
              onReviewSubmitted={handleReviewUpdated}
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
