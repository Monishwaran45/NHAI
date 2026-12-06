import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { SentinelGateway } from "../api/client";
import { parseRecordsPayload } from "../domain/appraisal";
import type {
  DocumentUploadResult,
  ProjectDetail,
  ProjectSummary,
  RecordItem,
  ReviewStatus,
  RunResult,
  ValidationModule,
} from "../types/api";

export interface AppraisalState {
  projects: Array<ProjectSummary>;
  selectedProjectId: string | null;
  projectDetail: ProjectDetail | null;
  records: Array<RecordItem>;
  loadingRecords: boolean;
  selectedRunId: string | null;
  runResult: RunResult | null;
  loadingRun: boolean;
  runningValidation: boolean;
  runError: string | null;
  apiHealthy: boolean | null;
  noticeText: string;
  selectProject: (id: string) => void;
  createProject: (name: string) => Promise<void>;
  selectRun: (runId: string) => void;
  executeRun: (modules?: Array<ValidationModule>) => Promise<void>;
  recordReview: (
    fingerprint: string,
    status: ReviewStatus,
    remarks: string | null,
    officer: string
  ) => Promise<void>;
  uploadDocument: (
    file: File,
    options?: { docClass?: string; useLlm?: boolean }
  ) => Promise<DocumentUploadResult>;
  reextractDocument: (did: string, docClass: string) => Promise<void>;
  importRecordsFromJson: (rawJson: string, replace: boolean) => Promise<number>;
}

export function useAppraisalState(gateway: SentinelGateway = api): AppraisalState {
  const [projects, setProjects] = useState<Array<ProjectSummary>>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [projectDetail, setProjectDetail] = useState<ProjectDetail | null>(null);
  const [records, setRecords] = useState<Array<RecordItem>>([]);
  const [loadingRecords, setLoadingRecords] = useState(false);

  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<RunResult | null>(null);
  const [loadingRun, setLoadingRun] = useState(false);
  const [runningValidation, setRunningValidation] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [noticeText, setNoticeText] = useState("Machine-generated, pending officer review.");

  const loadedRunKeyRef = useRef<string | null>(null);

  const refreshProjects = useCallback(
    async (preferredId?: string) => {
      const list = await gateway.listProjects();
      setProjects(list);
      setSelectedProjectId((prev) => {
        if (preferredId && list.some((p) => p.id === preferredId)) {
          return preferredId;
        }
        if (prev && list.some((p) => p.id === prev)) {
          return prev;
        }
        return list[0]?.id ?? null;
      });
    },
    [gateway]
  );

  const refreshProjectData = useCallback(
    async (pid: string) => {
      setLoadingRecords(true);
      try {
        const [detail, recList] = await Promise.all([
          gateway.getProject(pid),
          gateway.listRecords(pid),
        ]);
        setProjectDetail(detail);
        setRecords(recList);
        setSelectedRunId((prev) =>
          prev && detail.runs.some((r) => r.id === prev) ? prev : detail.runs[0]?.id ?? null
        );
      } catch {
        setProjectDetail(null);
        setRecords([]);
      } finally {
        setLoadingRecords(false);
      }
    },
    [gateway]
  );

  useEffect(() => {
    gateway
      .health()
      .then((res) => {
        setApiHealthy(res.status === "ok");
        if (res.notice) {
          setNoticeText(res.notice);
        }
      })
      .catch(() => {
        setApiHealthy(false);
      });
    refreshProjects().catch(() => {});
  }, [gateway, refreshProjects]);

  useEffect(() => {
    setSelectedRunId(null);
    setRunResult(null);
    setRunError(null);
    loadedRunKeyRef.current = null;
    if (!selectedProjectId) {
      setProjectDetail(null);
      setRecords([]);
      return;
    }
    void refreshProjectData(selectedProjectId);
  }, [selectedProjectId, refreshProjectData]);

  useEffect(() => {
    if (!selectedProjectId || !selectedRunId) {
      setRunResult(null);
      setRunError(null);
      return;
    }
    const runKey = `${selectedProjectId}:${selectedRunId}`;
    if (loadedRunKeyRef.current === runKey) {
      return;
    }
    let cancelled = false;
    setLoadingRun(true);
    setRunError(null);
    gateway
      .getRun(selectedProjectId, selectedRunId)
      .then((res) => {
        if (!cancelled) {
          loadedRunKeyRef.current = runKey;
          setRunResult(res);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setRunError(error instanceof Error ? error.message : "Failed to load run");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingRun(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [gateway, selectedProjectId, selectedRunId]);

  const createProject = useCallback(
    async (name: string) => {
      const created = await gateway.createProject(name);
      await refreshProjects(created.id);
      setProjectDetail(created);
      setRecords([]);
      setSelectedRunId(null);
      setRunResult(null);
    },
    [gateway, refreshProjects]
  );

  const executeRun = useCallback(
    async (modules?: Array<ValidationModule>) => {
      if (!selectedProjectId) {
        return;
      }
      setRunningValidation(true);
      setRunError(null);
      try {
        const created = await gateway.createRun(selectedProjectId, modules);
        loadedRunKeyRef.current = `${created.project_id}:${created.run_id}`;
        setRunResult(created);
        setSelectedRunId(created.run_id);
        const detail = await gateway.getProject(selectedProjectId);
        setProjectDetail(detail);
      } catch (error) {
        setRunError(error instanceof Error ? error.message : "Validation run failed");
      } finally {
        setRunningValidation(false);
      }
    },
    [gateway, selectedProjectId]
  );

  const recordReview = useCallback(
    async (
      fingerprint: string,
      status: ReviewStatus,
      remarks: string | null,
      officer: string
    ) => {
      if (!selectedProjectId) {
        return;
      }
      const res = await gateway.submitReview(selectedProjectId, fingerprint, {
        status,
        remarks: remarks ?? undefined,
        officer: officer.trim() || "Appraisal Officer",
      });
      setRunResult((prev) => {
        if (!prev) {
          return prev;
        }
        return {
          ...prev,
          observations: prev.observations.map((o) =>
            o.fingerprint === fingerprint
              ? {
                  ...o,
                  status: res.status,
                  officer_remarks: res.remarks ?? null,
                  reviewed_by: res.officer ?? (officer.trim() || "Appraisal Officer"),
                  reviewed_at: res.updated_at,
                }
              : o
          ),
        };
      });
    },
    [gateway, selectedProjectId]
  );

  const uploadDocument = useCallback(
    async (file: File, options?: { docClass?: string; useLlm?: boolean }) => {
      if (!selectedProjectId) {
        throw new Error("No project selected");
      }
      const res = await gateway.uploadDocument(selectedProjectId, file, options);
      await refreshProjectData(selectedProjectId);
      return res;
    },
    [gateway, refreshProjectData, selectedProjectId]
  );

  const reextractDocument = useCallback(
    async (did: string, docClass: string) => {
      if (!selectedProjectId) {
        return;
      }
      await gateway.reextractDocument(selectedProjectId, did, docClass);
      await refreshProjectData(selectedProjectId);
    },
    [gateway, refreshProjectData, selectedProjectId]
  );

  const importRecordsFromJson = useCallback(
    async (rawJson: string, replace: boolean) => {
      if (!selectedProjectId) {
        throw new Error("No project selected");
      }
      const parsed = parseRecordsPayload(rawJson);
      const res = await gateway.importRecords(selectedProjectId, parsed, replace);
      const recList = await gateway.listRecords(selectedProjectId);
      setRecords(recList);
      return res.imported;
    },
    [gateway, selectedProjectId]
  );

  return {
    projects,
    selectedProjectId,
    projectDetail,
    records,
    loadingRecords,
    selectedRunId,
    runResult,
    loadingRun,
    runningValidation,
    runError,
    apiHealthy,
    noticeText,
    selectProject: setSelectedProjectId,
    createProject,
    selectRun: setSelectedRunId,
    executeRun,
    recordReview,
    uploadDocument,
    reextractDocument,
    importRecordsFromJson,
  };
}
