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

export interface SentinelGateway {
  health(): Promise<HealthResponse>;
  listProjects(): Promise<Array<ProjectSummary>>;
  createProject(name: string, meta?: Record<string, unknown>): Promise<ProjectDetail>;
  getProject(pid: string): Promise<ProjectDetail>;
  listDocuments(pid: string): Promise<Array<DocumentItem>>;
  uploadDocument(
    pid: string,
    file: File,
    options?: { docClass?: string; useLlm?: boolean }
  ): Promise<DocumentUploadResult>;
  reextractDocument(
    pid: string,
    did: string,
    docClass?: string
  ): Promise<{ document_id: string; doc_class: string; extraction: Record<string, unknown> }>;
  documentFileUrl(did: string): string;
  getDocumentPage(did: string, page: number): Promise<PageContent>;
  listRecords(pid: string, kind?: string): Promise<Array<RecordItem>>;
  importRecords(
    pid: string,
    records: Array<RecordItem>,
    replace?: boolean
  ): Promise<{ imported: number }>;
  listRuns(pid: string): Promise<Array<RunListItem>>;
  createRun(pid: string, modules?: Array<ValidationModule>): Promise<RunResult>;
  getLatestRun(pid: string): Promise<RunResult>;
  getRun(pid: string, runId: string): Promise<RunResult>;
  listObservations(
    pid: string,
    runId: string,
    filters?: {
      severity?: Array<string>;
      document?: string;
      category?: string;
      status?: string;
    }
  ): Promise<Array<Observation>>;
  listPassedChecks(pid: string, runId: string): Promise<Array<PassedCheck>>;
  submitReview(
    pid: string,
    fingerprint: string,
    payload: {
      status: ReviewStatus;
      remarks?: string;
      officer?: string;
    }
  ): Promise<ReviewResponse>;
  getReviewHistory(pid: string, fingerprint: string): Promise<Array<ReviewHistoryEntry>>;
  exportUrl(
    pid: string,
    runId: string,
    format: "xlsx" | "pdf" | "json",
    statuses?: Array<ReviewStatus>
  ): string;
  listRules(): Promise<RulesResponse>;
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

export function createHttpGateway(): SentinelGateway {
  return {
    health() {
      return request<HealthResponse>("/health");
    },

    listProjects() {
      return request<Array<ProjectSummary>>("/projects");
    },

    createProject(name, meta = {}) {
      return request<ProjectDetail>("/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, meta }),
      });
    },

    getProject(pid) {
      return request<ProjectDetail>(`/projects/${encodeURIComponent(pid)}`);
    },

    listDocuments(pid) {
      return request<Array<DocumentItem>>(`/projects/${encodeURIComponent(pid)}/documents`);
    },

    uploadDocument(pid, file, options) {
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

    reextractDocument(pid, did, docClass) {
      const qs = docClass ? `?doc_class=${encodeURIComponent(docClass)}` : "";
      return request(`/projects/${encodeURIComponent(pid)}/documents/${encodeURIComponent(did)}/reextract${qs}`, {
        method: "POST",
      });
    },

    documentFileUrl(did) {
      return `${getApiBaseUrl()}/documents/${encodeURIComponent(did)}/file`;
    },

    getDocumentPage(did, page) {
      return request<PageContent>(`/documents/${encodeURIComponent(did)}/pages/${page}`);
    },

    listRecords(pid, kind) {
      const qs = kind ? `?kind=${encodeURIComponent(kind)}` : "";
      return request<Array<RecordItem>>(`/projects/${encodeURIComponent(pid)}/records${qs}`);
    },

    importRecords(pid, records, replace = false) {
      return request<{ imported: number }>(`/projects/${encodeURIComponent(pid)}/records/import`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ records, replace }),
      });
    },

    listRuns(pid) {
      return request<Array<RunListItem>>(`/projects/${encodeURIComponent(pid)}/runs`);
    },

    createRun(pid, modules) {
      return request<RunResult>(`/projects/${encodeURIComponent(pid)}/runs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(modules ? { modules } : {}),
      });
    },

    getLatestRun(pid) {
      return request<RunResult>(`/projects/${encodeURIComponent(pid)}/runs/latest`);
    },

    getRun(pid, runId) {
      return request<RunResult>(`/projects/${encodeURIComponent(pid)}/runs/${encodeURIComponent(runId)}`);
    },

    listObservations(pid, runId, filters) {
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

    listPassedChecks(pid, runId) {
      return request<Array<PassedCheck>>(
        `/projects/${encodeURIComponent(pid)}/runs/${encodeURIComponent(runId)}/passed`
      );
    },

    submitReview(pid, fingerprint, payload) {
      return request<ReviewResponse>(
        `/projects/${encodeURIComponent(pid)}/observations/${encodeURIComponent(fingerprint)}/review`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      );
    },

    getReviewHistory(pid, fingerprint) {
      return request<Array<ReviewHistoryEntry>>(
        `/projects/${encodeURIComponent(pid)}/observations/${encodeURIComponent(fingerprint)}/history`
      );
    },

    exportUrl(pid, runId, format, statuses) {
      const params = new URLSearchParams({ format });
      statuses?.forEach((s) => params.append("status", s));
      return `${getApiBaseUrl()}/projects/${encodeURIComponent(pid)}/runs/${encodeURIComponent(runId)}/export?${params.toString()}`;
    },

    listRules() {
      return request<RulesResponse>("/rules");
    },
  };
}

export interface MemoryGatewaySeed {
  projects?: Array<ProjectDetail>;
  runs?: Record<string, RunResult>;
  records?: Record<string, Array<RecordItem>>;
  rules?: RulesResponse;
}

export function createMemoryGateway(seed: MemoryGatewaySeed = {}): SentinelGateway {
  const projects = new Map<string, ProjectDetail>(
    (seed.projects ?? []).map((p) => [p.id, structuredClone(p)])
  );
  const runs = new Map<string, RunResult>(
    Object.entries(seed.runs ?? {}).map(([k, v]) => [k, structuredClone(v)])
  );
  const records = new Map<string, Array<RecordItem>>(
    Object.entries(seed.records ?? {}).map(([k, v]) => [k, structuredClone(v)])
  );
  const reviewLog = new Map<string, Array<ReviewHistoryEntry>>();

  return {
    async health() {
      return { status: "ok", notice: "Machine-generated, pending officer review." };
    },
    async listProjects() {
      return [...projects.values()].map(({ id, name, created_at }) => ({ id, name, created_at }));
    },
    async createProject(name, meta = {}) {
      const id = `proj-${projects.size + 1}`;
      const detail: ProjectDetail = {
        id,
        name,
        meta,
        created_at: new Date().toISOString(),
        documents: [],
        runs: [],
      };
      projects.set(id, detail);
      return structuredClone(detail);
    },
    async getProject(pid) {
      const p = projects.get(pid);
      if (!p) {throw new ApiError(404, `project ${pid} not found`);}
      return structuredClone(p);
    },
    async listDocuments(pid) {
      return structuredClone(projects.get(pid)?.documents ?? []);
    },
    async uploadDocument(pid, file, options) {
      const p = projects.get(pid);
      if (!p) {throw new ApiError(404, `project ${pid} not found`);}
      const docId = `doc-${p.documents.length + 1}`;
      const docClass = options?.docClass ?? "other";
      p.documents.push({
        id: docId,
        filename: file.name,
        doc_class: docClass,
        pages: 1,
        created_at: new Date().toISOString(),
      });
      return {
        document_id: docId,
        filename: file.name,
        doc_class: docClass,
        ingestion: { pages: 1 },
        extraction: { records: 0 },
      };
    },
    async reextractDocument(pid, did, docClass = "other") {
      const p = projects.get(pid);
      const doc = p?.documents.find((d) => d.id === did);
      if (!doc) {throw new ApiError(404, `document ${did} not found`);}
      doc.doc_class = docClass;
      return { document_id: did, doc_class: docClass, extraction: { records: 0 } };
    },
    documentFileUrl(did) {
      return `/memory/documents/${did}/file`;
    },
    async getDocumentPage(did, page) {
      return { document_id: did, page, text: "", has_text_layer: true, ocr: false, words: [] };
    },
    async listRecords(pid, kind) {
      const list = records.get(pid) ?? [];
      return structuredClone(kind ? list.filter((r) => r.kind === kind) : list);
    },
    async importRecords(pid, items, replace = false) {
      const existing = replace ? [] : (records.get(pid) ?? []);
      records.set(pid, [...existing, ...structuredClone(items)]);
      return { imported: items.length };
    },
    async listRuns(pid) {
      return structuredClone(projects.get(pid)?.runs ?? []);
    },
    async createRun(pid) {
      const p = projects.get(pid);
      if (!p) {throw new ApiError(404, `project ${pid} not found`);}
      const runId = `run-${p.runs.length + 1}`;
      const result: RunResult = {
        run_id: runId,
        project_id: pid,
        created_at: new Date().toISOString(),
        input_hash: "mem-hash",
        rules_version: "mem-rules",
        observations: [],
        passed_checks: [],
        summary: {},
        notice: "Machine-generated, pending officer review.",
      };
      runs.set(runId, result);
      p.runs.unshift({
        id: runId,
        input_hash: result.input_hash,
        rules_version: result.rules_version,
        created_at: result.created_at,
      });
      return structuredClone(result);
    },
    async getLatestRun(pid) {
      const first = projects.get(pid)?.runs[0];
      if (!first) {throw new ApiError(404, "no runs yet");}
      return this.getRun(pid, first.id);
    },
    async getRun(pid, runId) {
      const r = runs.get(runId);
      if (!r || r.project_id !== pid) {throw new ApiError(404, `run ${runId} not found`);}
      return structuredClone(r);
    },
    async listObservations(pid, runId) {
      return (await this.getRun(pid, runId)).observations;
    },
    async listPassedChecks(pid, runId) {
      return (await this.getRun(pid, runId)).passed_checks;
    },
    async submitReview(pid, fingerprint, payload) {
      if (payload.status === "rejected" && !payload.remarks) {
        throw new ApiError(422, "A rejection must carry the officer's remarks");
      }
      const updatedAt = new Date().toISOString();
      const key = `${pid}:${fingerprint}`;
      const entries = reviewLog.get(key) ?? [];
      entries.push({
        id: entries.length + 1,
        project_id: pid,
        fingerprint,
        status: payload.status,
        remarks: payload.remarks ?? null,
        officer: payload.officer ?? null,
        at: updatedAt,
      });
      reviewLog.set(key, entries);
      return {
        fingerprint,
        status: payload.status,
        remarks: payload.remarks ?? null,
        officer: payload.officer ?? null,
        updated_at: updatedAt,
      };
    },
    async getReviewHistory(pid, fingerprint) {
      return structuredClone(reviewLog.get(`${pid}:${fingerprint}`) ?? []);
    },
    exportUrl(_pid, runId, format) {
      return `/memory/runs/${runId}/export.${format}`;
    },
    async listRules() {
      return seed.rules ?? { version: "mem", rules: [] };
    },
  };
}

export const api = createHttpGateway();
