import { useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  FileText,
  FolderPlus,
  Landmark,
  LayoutDashboard,
  ShieldCheck,
  User,
} from "lucide-react";
import type { ProjectSummary } from "../types/api";

export type AppTab = "workbench" | "documents" | "rules";

interface HeaderBarProps {
  projects: Array<ProjectSummary>;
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
    if (!trimmed) {return;}
    setCreating(true);
    setCreateError(null);
    try {
      await onCreateProject(trimmed);
      setNewProjectName("");
      setShowNewModal(false);
    } catch (error) {
      setCreateError(error instanceof Error ? error.message : "Failed to create project");
    } finally {
      setCreating(false);
    }
  }

  return (
    <>
      <header className="sticky top-0 z-30 shadow-xs">
        {/* Official Tricolor Top Accent */}
        <div className="grid h-1 w-full grid-cols-3">
          <div className="bg-[#FF9933]" />
          <div className="bg-white" />
          <div className="bg-[#138808]" />
        </div>

        {/* Ministry / Authority Strip */}
        <div className="border-b border-slate-200 bg-slate-100 text-slate-700">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 px-4 py-1 text-[11px] sm:px-6 lg:px-8">
            <span className="inline-flex items-center gap-1.5 font-medium">
              <Landmark className="h-3 w-3 text-[#0b2447]" />
              National Highways Authority of India • Ministry of Road Transport & Highways, Govt. of India
            </span>
            <div className="flex items-center gap-2">
              {apiHealthy === true && (
                <span className="inline-flex items-center gap-1 font-semibold text-[#138808]">
                  <CheckCircle2 className="h-3 w-3" /> API Connected
                </span>
              )}
              {apiHealthy === false && (
                <span className="inline-flex items-center gap-1 font-semibold text-rose-700">
                  <AlertTriangle className="h-3 w-3" /> API Unreachable
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Official Navy Portal Header */}
        <div className="bg-[#0b2447] text-white">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-amber-400/50 bg-amber-500/15 text-amber-300">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-base font-bold tracking-wide text-white">
                    NHAI DPR Sentinel
                  </h1>
                  <span className="rounded border border-white/20 bg-white/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-200">
                    Appraisal Portal
                  </span>
                </div>
                <p className="mt-0.5 text-[11px] text-slate-300">
                  {noticeText}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex items-center gap-1.5 rounded-lg border border-white/15 bg-[#143666] p-1">
                <label htmlFor="project-select" className="pl-2 text-[11px] font-medium text-slate-200">
                  Project:
                </label>
                <select
                  id="project-select"
                  value={selectedProjectId ?? ""}
                  onChange={(e) => onSelectProject(e.target.value)}
                  className="rounded-md bg-[#0b2447] px-2.5 py-1.5 text-xs font-semibold text-white focus:outline-none focus:ring-1 focus:ring-amber-400 max-w-[240px] cursor-pointer"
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
                  className="inline-flex items-center gap-1 rounded-md bg-[#FF9933] px-3 py-1.5 text-xs font-bold text-slate-950 hover:bg-amber-400 active:scale-[0.97] transition-[background-color,transform] duration-150 cursor-pointer"
                  title="Create new DPR project"
                >
                  <FolderPlus className="h-3.5 w-3.5" />
                  New
                </button>
              </div>

              <div className="flex items-center gap-2 rounded-lg border border-white/15 bg-[#143666] px-3 py-1.5 focus-within:border-amber-400 transition-colors">
                <User className="h-3.5 w-3.5 text-amber-300" />
                <input
                  type="text"
                  value={officer}
                  onChange={(e) => onChangeOfficer(e.target.value)}
                  placeholder="Officer name"
                  aria-label="Reviewing officer name"
                  className="w-32 bg-transparent text-xs font-medium text-white placeholder-slate-300 focus:outline-none"
                />
              </div>
            </div>
          </div>
        </div>

        {/* Clean White Portal Navigation Bar */}
        <nav className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-[1440px] gap-1 px-4 sm:px-6 lg:px-8">
            <button
              type="button"
              onClick={() => onSelectTab("workbench")}
              className={`inline-flex items-center gap-1.5 border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors cursor-pointer ${
                activeTab === "workbench"
                  ? "border-[#0b2447] bg-slate-50 text-[#0b2447]"
                  : "border-transparent text-slate-600 hover:bg-slate-50 hover:text-[#0b2447]"
              }`}
            >
              <LayoutDashboard className="h-3.5 w-3.5" />
              Appraisal Workbench
            </button>
            <button
              type="button"
              onClick={() => onSelectTab("documents")}
              className={`inline-flex items-center gap-1.5 border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors cursor-pointer ${
                activeTab === "documents"
                  ? "border-[#0b2447] bg-slate-50 text-[#0b2447]"
                  : "border-transparent text-slate-600 hover:bg-slate-50 hover:text-[#0b2447]"
              }`}
            >
              <FileText className="h-3.5 w-3.5" />
              Documents & Records
            </button>
            <button
              type="button"
              onClick={() => onSelectTab("rules")}
              className={`inline-flex items-center gap-1.5 border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors cursor-pointer ${
                activeTab === "rules"
                  ? "border-[#0b2447] bg-slate-50 text-[#0b2447]"
                  : "border-transparent text-slate-600 hover:bg-slate-50 hover:text-[#0b2447]"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" />
              Rules Registry
            </button>
          </div>
        </nav>
      </header>

      {showNewModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0b2447]/60 backdrop-blur-xs p-4 overscroll-contain">
          <div className="surface-elevated w-full max-w-md rounded-xl p-6">
            <h2 className="text-base font-bold text-[#0b2447]">Create New DPR Project</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Enter the highway stretch or package name (e.g., NH-753B Sagbara-Dediapada-Netrang).
            </p>
            <form onSubmit={handleCreate} className="mt-4 space-y-4">
              <div>
                <label htmlFor="new-project-name" className="block text-xs font-semibold text-slate-700">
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
                  className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#0b2447] focus:outline-none focus:ring-2 focus:ring-[#0b2447]/15"
                />
              </div>
              {createError && (
                <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700 border border-rose-200">
                  {createError}
                </p>
              )}
              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setShowNewModal(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="rounded-lg bg-[#0b2447] px-4 py-2 text-xs font-semibold text-white hover:bg-[#143666] active:scale-[0.98] disabled:opacity-50 cursor-pointer transition-[background-color,transform] duration-150"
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
