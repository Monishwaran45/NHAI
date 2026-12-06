import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { HeaderBar } from './components/HeaderBar';
import type { AppTab } from './components/HeaderBar';
import { DocumentsPage } from "./pages/DocumentsPage";
import { RulesPage } from "./pages/RulesPage";
import { WorkbenchPage } from "./pages/WorkbenchPage";
import type { ProjectDetail, ProjectSummary } from "./types/api";

const OFFICER_STORAGE_KEY = "dpr_sentinel_officer";

export function App() {
  const [projects, setProjects] = useState<Array<ProjectSummary>>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [projectDetail, setProjectDetail] = useState<ProjectDetail | null>(null);
  const [activeTab, setActiveTab] = useState<AppTab>("workbench");
  const [officer, setOfficer] = useState<string>(() => {
    return localStorage.getItem(OFFICER_STORAGE_KEY) || "Appraisal Officer";
  });
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [noticeText, setNoticeText] = useState<string>(
    "Machine-generated, pending officer review."
  );

  function handleOfficerChange(name: string) {
    setOfficer(name);
    localStorage.setItem(OFFICER_STORAGE_KEY, name);
  }

  const refreshProjects = useCallback(async (preferredId?: string) => {
    const list = await api.listProjects();
    setProjects(list);
    setSelectedProjectId((prev) => {
      if (preferredId && list.some((p) => p.id === preferredId)) {return preferredId;}
      if (prev && list.some((p) => p.id === prev)) {return prev;}
      return list[0]?.id ?? null;
    });
  }, []);

  const refreshSelectedProject = useCallback(async () => {
    if (!selectedProjectId) {
      setProjectDetail(null);
      return;
    }
    try {
      const detail = await api.getProject(selectedProjectId);
      setProjectDetail(detail);
    } catch {
      setProjectDetail(null);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    api
      .health()
      .then((res) => {
        setApiHealthy(res.status === "ok");
        if (res.notice) {setNoticeText(res.notice);}
      })
      .catch(() => {
        setApiHealthy(false);
      });
    refreshProjects().catch(() => {});
  }, [refreshProjects]);

  useEffect(() => {
    void refreshSelectedProject();
  }, [refreshSelectedProject]);

  async function handleCreateProject(name: string) {
    const created = await api.createProject(name);
    await refreshProjects(created.id);
    setProjectDetail(created);
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <HeaderBar
        projects={projects}
        selectedProjectId={selectedProjectId}
        onSelectProject={setSelectedProjectId}
        onCreateProject={handleCreateProject}
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        officer={officer}
        onChangeOfficer={handleOfficerChange}
        apiHealthy={apiHealthy}
        noticeText={noticeText}
      />

      <main className="mx-auto max-w-[1440px] px-4 py-5 sm:px-6">
        {activeTab === "workbench" && (
          <WorkbenchPage
            project={projectDetail}
            officer={officer}
            onProjectRefresh={refreshSelectedProject}
          />
        )}
        {activeTab === "documents" && (
          <DocumentsPage
            project={projectDetail}
            onProjectRefresh={refreshSelectedProject}
          />
        )}
        {activeTab === "rules" && <RulesPage />}
      </main>
    </div>
  );
}

export default App;
