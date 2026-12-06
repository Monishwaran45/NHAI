import { useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  FileText,
  FolderPlus,
  LayoutDashboard,
  ShieldCheck,
  User,
} from "lucide-react";
import type { ProjectSummary } from "../types/api";

export type AppTab = "workbench" | "documents" | "rules";

interface HeaderBarProps {
  projects: ProjectSummary[];
  selectedProjectId: string | null;
  onSelectProject: (id: string) => void;
  onCreateProject: (name: string) => Promise<void>;
  activeTab: AppTab;
  onSelectTab: (tab: AppTab) => void;
  officer: string;
  onChangeOfficer: (name: string) => void;
  apiHealthy: boolean | null;
  noticeText: string;
}

export function HeaderBar({
  projects,
  selectedProjectId,
  onSelectProject,
  onCreateProject,
  activeTab,
  onSelectTab,
  officer,
  onChangeOfficer,
  apiHealthy,
  noticeText,
}: HeaderBarProps) {
  const [showNewModal, setShowNewModal] = useState(false);
  const [newProjectName, setNewProjectName] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = newProjectName.trim();
    if (!trimmed) return;
    setCreating(true);
    setCreateError(null);
    try {
      await onCreateProject(trimmed);
      setNewProjectName("");
      setShowNewModal(false);
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : "Failed to create project");
    } finally {
      setCreating(false);
    }
  }

  return (
    <>
      <header className="border-b border-slate-200 bg-slate-900 text-white">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-amber-500 text-slate-950 shadow-sm">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-bold tracking-wide uppercase">NHAI DPR Sentinel</h1>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-amber-300 border border-slate-700">
                  Appraisal Workbench
                </span>
              </div>
              <p className="text-[11px] text-slate-300 flex items-center gap-1.5">
                {apiHealthy === true && (
                  <span className="inline-flex items-center gap-1 text-emerald-400">
                    <CheckCircle2 className="h-3 w-3" /> API Connected
                  </span>
                )}
                {apiHealthy === false && (
                  <span className="inline-flex items-center gap-1 text-rose-400">
                    <AlertTriangle className="h-3 w-3" /> API Unreachable
                  </span>
                )}
                <span className="text-slate-500">•</span>
                <span>{noticeText}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Project switcher */}
            <div className="flex items-center gap-1.5">
              <label htmlFor="project-select" className="text-xs text-slate-300">
                Project:
              </label>
              <select
                id="project-select"
                value={selectedProjectId ?? ""}
                onChange={(e) => onSelectProject(e.target.value)}
                className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-white focus:border-amber-400 focus:outline-none max-w-[240px]"
              >
                {projects.length === 0 && <option value="">No projects yet</option>}
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => setShowNewModal(true)}
                className="inline-flex items-center gap-1 rounded-md bg-amber-500 px-2.5 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400 transition-colors cursor-pointer"
                title="Create new DPR project"
              >
                <FolderPlus className="h-3.5 w-3.5" />
                New
              </button>
            </div>

            {/* Officer attribution */}
            <div className="flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-2 py-1">
              <User className="h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={officer}
                onChange={(e) => onChangeOfficer(e.target.value)}
                placeholder="Officer name"
                aria-label="Reviewing officer name"
                className="w-32 bg-transparent text-xs text-white placeholder-slate-400 focus:outline-none"
              />
            </div>
          </div>
        </div>

        {/* Navigation tabs */}
        <div className="mx-auto flex max-w-[1440px] gap-1 px-4 sm:px-6 border-t border-slate-800">
          <button
            type="button"
            onClick={() => onSelectTab("workbench")}
            className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-medium transition-colors cursor-pointer ${
              activeTab === "workbench"
                ? "border-amber-400 text-amber-300"
                : "border-transparent text-slate-400 hover:text-white"
            }`}
          >
            <LayoutDashboard className="h-3.5 w-3.5" />
            Appraisal Workbench
          </button>
          <button
            type="button"
            onClick={() => onSelectTab("documents")}
            className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-medium transition-colors cursor-pointer ${
              activeTab === "documents"
                ? "border-amber-400 text-amber-300"
                : "border-transparent text-slate-400 hover:text-white"
            }`}
          >
            <FileText className="h-3.5 w-3.5" />
            Documents & Records
          </button>
          <button
            type="button"
            onClick={() => onSelectTab("rules")}
            className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-medium transition-colors cursor-pointer ${
              activeTab === "rules"
                ? "border-amber-400 text-amber-300"
                : "border-transparent text-slate-400 hover:text-white"
            }`}
          >
            <BookOpen className="h-3.5 w-3.5" />
            Rules Registry
          </button>
        </div>
      </header>

      {showNewModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-5 shadow-xl">
            <h2 className="text-base font-semibold text-slate-900">Create New DPR Project</h2>
            <p className="mt-1 text-xs text-slate-500">
              Enter the highway stretch or package name (e.g., NH-753B Sagbara-Dediapada-Netrang).
            </p>
            <form onSubmit={handleCreate} className="mt-4 space-y-3">
              <div>
                <label htmlFor="new-project-name" className="block text-xs font-medium text-slate-700">
                  Project Name
                </label>
                <input
                  id="new-project-name"
                  type="text"
                  required
                  autoFocus
                  value={newProjectName}
                  onChange={(e) => setNewProjectName(e.target.value)}
                  placeholder="NH-753B Sagbara-Dediapada-Netrang"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
                />
              </div>
              {createError && (
                <p className="rounded bg-rose-50 px-3 py-2 text-xs text-rose-700 border border-rose-200">
                  {createError}
                </p>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowNewModal(false)}
                  className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
                >
                  {creating ? "Creating..." : "Create Project"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
