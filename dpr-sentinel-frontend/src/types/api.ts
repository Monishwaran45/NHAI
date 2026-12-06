export type Severity = "Critical" | "Major" | "Minor" | "Advisory";

export type Category =
  | "cross-document"
  | "arithmetic"
  | "rule-based"
  | "completeness";

export type ReviewStatus =
  | "pending_review"
  | "accepted"
  | "rejected"
  | "commented";

export type ValidationModule =
  | "reconciliation"
  | "arithmetic"
  | "completeness"
  | "rules";

export type DocClass =
  | "schedule"
  | "design_chapter"
  | "traffic_report"
  | "tcs"
  | "drawing"
  | "boq"
  | "environment"
  | "spreadsheet"
  | "other";

export type RecordKind =
  | "project"
  | "section"
  | "chainage_control"
  | "structure"
  | "structure_summary"
  | "design_speed_section"
  | "horizontal_curve"
  | "stated_total"
  | "traffic_count"
  | "traffic_survey"
  | "named_place"
  | "tcs_index"
  | "tcs_reference"
  | "district_split"
  | "land_use"
  | "clearance"
  | "lane_statement"
  | "facility"
  | "facility_summary";

export interface Provenance {
  document_id?: string | null;
  document_name?: string | null;
  page?: number | null;
  table?: string | null;
  row?: number | null;
  column?: string | null;
  bbox?: Array<number> | null;
  raw_text?: string | null;
  char_span?: Array<number> | null;
  method: string;
  confidence: number;
}

export interface Evidence {
  label: string;
  value: unknown;
  record_id?: string | null;
  document?: string | null;
  document_id?: string | null;
  page?: number | null;
  table?: string | null;
  row?: number | null;
  bbox?: Array<number> | null;
  raw_text?: string | null;
  confidence: number;
}

export interface Observation {
  id: string;
  fingerprint: string;
  check_id: string;
  severity: Severity;
  category: Category;
  statement: string;
  evidence: Array<Evidence>;
  requirement?: string | null;
  suggested_action: string;
  confidence: number;
  status: ReviewStatus;
  officer_remarks?: string | null;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  expert_confirmation: boolean;
  severity_basis?: string | null;
  notes: Array<string>;
  machine_generated_notice: string;
}

export interface PassedCheck {
  check_id: string;
  category: Category;
  statement: string;
  evidence: Array<Evidence>;
}

export interface RunSummary {
  total_observations?: number;
  by_severity?: Record<string, number>;
  by_category?: Record<string, number>;
  passed?: number;
  [key: string]: unknown;
}

export interface RunResult {
  run_id: string;
  project_id: string;
  created_at: string;
  input_hash: string;
  rules_version: string;
  observations: Array<Observation>;
  passed_checks: Array<PassedCheck>;
  summary: RunSummary;
  notice: string;
}

export interface RunListItem {
  id: string;
  input_hash: string;
  rules_version: string;
  created_at: string;
}

export interface ProjectSummary {
  id: string;
  name: string;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  doc_class: string;
  pages: number;
  created_at: string;
}

export interface ProjectDetail extends ProjectSummary {
  meta: Record<string, unknown>;
  documents: Array<DocumentItem>;
  runs: Array<RunListItem>;
}

export interface DocumentUploadResult {
  document_id: string;
  filename: string;
  doc_class: string;
  ingestion: Record<string, unknown>;
  extraction: {
    records?: number;
    [key: string]: unknown;
  };
}

export interface WordBox {
  text: string;
  x0: number;
  top: number;
  x1: number;
  bottom: number;
}

export interface PageContent {
  document_id: string;
  page: number;
  text: string;
  has_text_layer: number | boolean;
  ocr: number | boolean;
  words: Array<WordBox>;
}

export interface RecordItem {
  id?: string | null;
  project_id?: string | null;
  kind: RecordKind;
  data: Record<string, unknown>;
  provenance: Provenance;
  field_provenance: Record<string, Provenance>;
  confidence: number;
}

export interface ReviewResponse {
  fingerprint: string;
  status: ReviewStatus;
  remarks?: string | null;
  officer?: string | null;
  updated_at: string;
}

export interface ReviewHistoryEntry {
  id: number;
  project_id: string;
  fingerprint: string;
  status: ReviewStatus;
  remarks?: string | null;
  officer?: string | null;
  at: string;
}

export interface RuleItem {
  id: string;
  title: string;
  applies_to: string;
  severity: Severity;
  requirement?: string | null;
  status?: string | null;
  enabled: boolean;
  file?: string | null;
  assert: string;
  when?: string | null;
  params: Record<string, unknown>;
}

export interface RulesResponse {
  version: string;
  rules: Array<RuleItem>;
}

export interface HealthResponse {
  status: string;
  notice: string;
}
