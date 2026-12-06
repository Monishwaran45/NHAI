import { useState } from "react";
import { HeaderBar } from "./components/HeaderBar";
import type { AppTab } from "./components/HeaderBar";
import { useAppraisalState } from "./hooks/useAppraisalState";
import { DocumentsPage } from "./pages/DocumentsPage";
import { RulesPage } from "./pages/RulesPage";
import { WorkbenchPage } from "./pages/WorkbenchPage";

const OFFICER_STORAGE_KEY = "dpr_sentinel_officer";

export function App() {
  const state = useAppraisalState();
  const [activeTab, setActiveTab] = useState<AppTab>("workbench");
  const [officer, setOfficer] = useState<string>(() => {
    return localStorage.getItem(OFFICER_STORAGE_KEY) || "Appraisal Officer";
  });

  function handleOfficerChange(name: string) {
    setOfficer(name);
    localStorage.setItem(OFFICER_STORAGE_KEY, name);
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <HeaderBar
        projects={state.projects}
        selectedProjectId={state.selectedProjectId}
        onSelectProject={state.selectProject}
        onCreateProject={state.createProject}
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        officer={officer}
        onChangeOfficer={handleOfficerChange}
        apiHealthy={state.apiHealthy}
        noticeText={state.noticeText}
      />

      <main className="mx-auto max-w-[1440px] px-4 py-5 sm:px-6">
        {activeTab === "workbench" && (
          <WorkbenchPage
            project={state.projectDetail}
            selectedRunId={state.selectedRunId}
            runResult={state.runResult}
            loadingRun={state.loadingRun}
            runningValidation={state.runningValidation}
            runError={state.runError}
            officer={officer}
            onSelectRun={state.selectRun}
            onRunValidation={state.executeRun}
            onSubmitReview={state.recordReview}
          />
        )}
        {activeTab === "documents" && (
          <DocumentsPage
            project={state.projectDetail}
            records={state.records}
            loadingRecords={state.loadingRecords}
            onUploadDocument={state.uploadDocument}
            onReextractDocument={state.reextractDocument}
            onImportRecords={state.importRecordsFromJson}
          />
        )}
        {activeTab === "rules" && <RulesPage />}
      </main>
    </div>
  );
}

export default App;
