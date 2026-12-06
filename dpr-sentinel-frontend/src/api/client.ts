import type {
  DocumentItem,
  DocumentUploadResult,
  HealthResponse,
  Observation,
  PageContent,
  PassedCheck,
  ProjectDetail,
  ProjectSummary,
  RecordItem,
  ReviewHistoryEntry,
  ReviewResponse,
  ReviewStatus,
  RulesResponse,
  RunListItem,
  RunResult,
  ValidationModule,
} from "../types/api";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getApiBaseUrl(): string {
  const envUrl = import.meta.env.VITE_API_BASE_URL;
  if (typeof envUrl === "string" && envUrl.trim().length > 0) {
    return envUrl.replace(/\/+$/, "");
  }
  return "/api";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  const res = await fetch(url, init);
  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`;
    try {
      const data: unknown = await res.json();
      if (
        typeof data === "object" &&
        data !== null &&
        "detail" in data &&
        typeof data.detail === "string"
      ) {
        detail = data.detail;
      }
    } catch {
      const text = await res.text().catch(() => "");
      if (text) {detail = text;}
    }
    throw new ApiError(res.status, detail);
  }
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- Response.json() returns Promise<any> at the FastAPI client boundary
  return (await res.json()) as T;
}

export const api = {
  health(): Promise<HealthResponse> {
    return request<HealthResponse>("/health");
  },

  listProjects(): Promise<Array<ProjectSummary>> {
    return request<Array<ProjectSummary>>("/projects");
  },

  createProject(name: string, meta: Record<string, unknown> = {}): Promise<ProjectDetail> {
    return request<ProjectDetail>("/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, meta }),
    });
  },

  getProject(pid: string): Promise<ProjectDetail> {
    return request<ProjectDetail>(`/projects/${encodeURIComponent(pid)}`);
  },

  listDocuments(pid: string): Promise<Array<DocumentItem>> {
    return request<Array<DocumentItem>>(`/projects/${encodeURIComponent(pid)}/documents`);
  },

  uploadDocument(
    pid: string,
    file: File,
    options?: { docClass?: string; useLlm?: boolean }
  ): Promise<DocumentUploadResult> {
    const form = new FormData();
    form.append("file", file);
    if (options?.docClass) {
      form.append("doc_class", options.docClass);
    }
    if (options?.useLlm !== undefined) {
      form.append("use_llm", String(options.useLlm));
    }
    return request<DocumentUploadResult>(`/projects/${encodeURIComponent(pid)}/documents`, {
      method: "POST",
      body: form,
    });
  },

  reextractDocument(
    pid: string,
    did: string,
    docClass?: string
  ): Promise<{ document_id: string; doc_class: string; extraction: Record<string, unknown> }> {
    const qs = docClass ? `?doc_class=${encodeURIComponent(docClass)}` : "";
    return request(`/projects/${encodeURIComponent(pid)}/documents/${encodeURIComponent(did)}/reextract${qs}`, {
      method: "POST",
    });
  },

  documentFileUrl(did: string): string {
    return `${getApiBaseUrl()}/documents/${encodeURIComponent(did)}/file`;
  },

  getDocumentPage(did: string, page: number): Promise<PageContent> {
    return request<PageContent>(`/documents/${encodeURIComponent(did)}/pages/${page}`);
  },

  listRecords(pid: string, kind?: string): Promise<Array<RecordItem>> {
    const qs = kind ? `?kind=${encodeURIComponent(kind)}` : "";
    return request<Array<RecordItem>>(`/projects/${encodeURIComponent(pid)}/records${qs}`);
  },

  importRecords(
    pid: string,
    records: Array<RecordItem>,
    replace = false
  ): Promise<{ imported: number }> {
    return request<{ imported: number }>(`/projects/${encodeURIComponent(pid)}/records/import`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ records, replace }),
    });
  },

  listRuns(pid: string): Promise<Array<RunListItem>> {
    return request<Array<RunListItem>>(`/projects/${encodeURIComponent(pid)}/runs`);
  },

  createRun(pid: string, modules?: Array<ValidationModule>): Promise<RunResult> {
    return request<RunResult>(`/projects/${encodeURIComponent(pid)}/runs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(modules ? { modules } : {}),
    });
  },

  getLatestRun(pid: string): Promise<RunResult> {
    return request<RunResult>(`/projects/${encodeURIComponent(pid)}/runs/latest`);
  },

  getRun(pid: string, runId: string): Promise<RunResult> {
    return request<RunResult>(`/projects/${encodeURIComponent(pid)}/runs/${encodeURIComponent(runId)}`);
  },

  listObservations(
    pid: string,
    runId: string,
    filters?: {
      severity?: Array<string>;
      document?: string;
      category?: string;
      status?: string;
    }
  ): Promise<Array<Observation>> {
    const params = new URLSearchParams();
    filters?.severity?.forEach((s) => params.append("severity", s));
    if (filters?.document) {params.set("document", filters.document);}
    if (filters?.category) {params.set("category", filters.category);}
    if (filters?.status) {params.set("status", filters.status);}
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<Array<Observation>>(
      `/projects/${encodeURIComponent(pid)}/runs/${encodeURIComponent(runId)}/observations${qs}`
    );
  },

  listPassedChecks(pid: string, runId: string): Promise<Array<PassedCheck>> {
    return request<Array<PassedCheck>>(
      `/projects/${encodeURIComponent(pid)}/runs/${encodeURIComponent(runId)}/passed`
    );
  },

  submitReview(
    pid: string,
    fingerprint: string,
    payload: {
      status: ReviewStatus;
      remarks?: string;
      officer?: string;
    }
  ): Promise<ReviewResponse> {
    return request<ReviewResponse>(
      `/projects/${encodeURIComponent(pid)}/observations/${encodeURIComponent(fingerprint)}/review`,
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    );
  },

  getReviewHistory(pid: string, fingerprint: string): Promise<Array<ReviewHistoryEntry>> {
    return request<Array<ReviewHistoryEntry>>(
      `/projects/${encodeURIComponent(pid)}/observations/${encodeURIComponent(fingerprint)}/history`
    );
  },

  exportUrl(
    pid: string,
    runId: string,
    format: "xlsx" | "pdf" | "json",
    statuses?: Array<ReviewStatus>
  ): string {
    const params = new URLSearchParams({ format });
    statuses?.forEach((s) => params.append("status", s));
    return `${getApiBaseUrl()}/projects/${encodeURIComponent(pid)}/runs/${encodeURIComponent(runId)}/export?${params.toString()}`;
  },

  listRules(): Promise<RulesResponse> {
    return request<RulesResponse>("/rules");
  },
};
