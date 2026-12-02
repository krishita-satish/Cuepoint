/**
 * Cuepoint Signal Intelligence API client.
 * Communicates with the FastAPI backend (apps/api) using explicit tenant & user headers.
 * IMPORTANT: Never silently replaces failed live API requests with demonstration data.
 */

export type RecordStatus = "DEMO" | "IMPORTED" | "OBSERVED" | "ANALYZED" | "VALIDATED";

export type ConnectorHealthStatus =
  | "CONNECTED"
  | "NOT_CONFIGURED"
  | "AUTH_ERROR"
  | "RATE_LIMITED"
  | "ERROR"
  | "READY";

export interface CanonicalObservation {
  id: string;
  tenant_id: string;
  dataset_id: string | null;
  source_type: string;
  source_name: string;
  source_record_id: string | null;
  original_url: string | null;
  canonical_url: string | null;
  content: string;
  normalized_content: string;
  content_hash: string;
  language: string;
  author_reference: string | null;
  published_at: string | null;
  collected_at: string;
  imported_at: string | null;
  product_category: string | null;
  brand_reference: string | null;
  product_reference: string | null;
  geography: string | null;
  rating: number | null;
  metadata: Record<string, unknown>;
  provenance: Record<string, unknown>;
  record_status: RecordStatus;
  ingestion_status: string;
  cluster_id: string | null;
  cluster_title: string | null;
  duplicate_candidate_count: number;
  is_demo: boolean;
  created_at: string;
}

export interface CsvRowError {
  row_number: number;
  error_code: string;
  error_message: string;
  raw_row: Record<string, string>;
}

export interface CsvPreviewResponse {
  filename: string;
  file_size_bytes: number;
  encoding_used: string;
  total_rows: number;
  headers: string[];
  detected_mapping: Record<string, string | null>;
  preview_rows: Array<Record<string, string>>;
  valid_row_count: number;
  invalid_row_count: number;
  exact_duplicate_count: number;
  near_duplicate_candidate_count: number;
  errors: CsvRowError[];
}

export interface CsvImportSummary {
  dataset_id: string;
  job_id: string;
  filename: string;
  status: string;
  total_rows: number;
  imported_count: number;
  exact_duplicate_count: number;
  near_duplicate_candidates: number;
  rejected_count: number;
  errors: CsvRowError[];
  created_at: string;
}

export interface DatasetSummary {
  id: string;
  tenant_id: string;
  filename: string;
  file_size_bytes: number;
  total_rows: number;
  imported_rows: number;
  duplicate_rows_skipped: number;
  rejected_rows: number;
  column_mapping: Record<string, string | null>;
  status: string;
  created_at: string;
}

export interface DuplicateRelationship {
  id: string;
  tenant_id: string;
  source_observation_id: string;
  candidate_observation_id: string;
  source_excerpt: string;
  candidate_excerpt: string;
  match_type: "exact_hash" | "near_lexical" | "semantic";
  similarity_score: number;
  threshold_used: number;
  review_status: "pending" | "confirmed_duplicate" | "distinct_experience";
  reviewed_at: string | null;
  created_at: string;
}

export interface ClusterSummary {
  id: string;
  tenant_id: string;
  title: string;
  description: string;
  product_category: string | null;
  observation_count: number;
  distinct_source_count: number;
  first_observed_at: string | null;
  last_observed_at: string | null;
  confidence: "low" | "medium" | "high";
  processing_version: string;
  is_generated_summary: boolean;
  evidence_disclaimer: string;
  representative_observations: CanonicalObservation[];
  created_at: string;
}

export interface ConnectorDescriptor {
  connector_type: "rss_feed" | "reddit_api" | "youtube_api" | "google_trends" | "csv_upload";
  display_name: string;
  access_policy: string;
  status: ConnectorHealthStatus;
  configured: boolean;
  required_env_vars: string[];
  last_tested_at: string | null;
  last_synced_at: string | null;
  last_attempted_at: string | null;
  last_error: string | null;
  quota_info: Record<string, unknown>;
  description: string;
}

export interface ConnectorTestResult {
  connector_type: string;
  status: ConnectorHealthStatus;
  ok: boolean;
  message: string;
  checked_at: string;
  details: Record<string, unknown>;
}

export interface IngestionJobRecord {
  id: string;
  tenant_id: string;
  dataset_id: string | null;
  job_type: string;
  source_type: string;
  status: string;
  retrieved_count: number;
  imported_count: number;
  duplicate_count: number;
  rejected_count: number;
  retry_count: number;
  max_retries: number;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface OperationsOverview {
  tenant_id: string;
  metrics: {
    total_observations: number;
    processing_backlog: number;
    pending_duplicate_reviews: number;
    active_clusters: number;
    retrieved_records: number;
    imported_records: number;
    duplicate_records: number;
    rejected_records: number;
    failed_jobs: number;
  };
  connectors: ConnectorDescriptor[];
  recent_jobs: IngestionJobRecord[];
  datasets: DatasetSummary[];
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getApiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
}

/**
 * Build tenant-scoped request headers. Optionally forwards a runtime session Bearer
 * token from browser sessionStorage (never embedded in client-side env variables).
 */
export function buildApiHeaders(tenantId: string, userId?: string): Record<string, string> {
  const hdrs: Record<string, string> = {
    "X-Tenant-Id": tenantId || "demo-org-01",
    "X-User-Id": userId || "demo-user-local",
  };
  if (typeof window !== "undefined") {
    try {
      const token = window.sessionStorage.getItem("cuepoint_api_token");
      if (token && token.trim()) {
        hdrs.Authorization = `Bearer ${token.trim()}`;
      }
    } catch {
      // sessionStorage may be unavailable in restricted contexts
    }
  }
  return hdrs;
}

function tenantHeaders(tenantId: string, userId?: string): HeadersInit {
  return buildApiHeaders(tenantId, userId);
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `API request failed with HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // keep default detail
    }
    if (res.status === 401 || res.status === 403) {
      detail = `Permission denied (HTTP ${res.status}): ${detail}`;
    } else if (res.status === 503) {
      detail = `Service unavailable (HTTP 503): ${detail}`;
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export async function previewCsvFile(
  file: File,
  tenantId: string,
  userId?: string,
  columnMapping?: Record<string, string | null>
): Promise<CsvPreviewResponse> {
  const form = new FormData();
  form.append("file", file);
  if (columnMapping) {
    form.append("column_mapping", JSON.stringify(columnMapping));
  }
  const res = await fetch(`${getApiBaseUrl()}/api/v1/ingest/csv/preview`, {
    method: "POST",
    headers: tenantHeaders(tenantId, userId),
    body: form,
  });
  return handleJson<CsvPreviewResponse>(res);
}

export async function importCsvFile(
  file: File,
  tenantId: string,
  userId?: string,
  columnMapping?: Record<string, string | null>
): Promise<CsvImportSummary> {
  const form = new FormData();
  form.append("file", file);
  if (columnMapping) {
    form.append("column_mapping", JSON.stringify(columnMapping));
  }
  const res = await fetch(`${getApiBaseUrl()}/api/v1/ingest/csv/import`, {
    method: "POST",
    headers: tenantHeaders(tenantId, userId),
    body: form,
  });
  return handleJson<CsvImportSummary>(res);
}

export async function fetchDatasets(tenantId: string, userId?: string): Promise<DatasetSummary[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/datasets`, {
    headers: tenantHeaders(tenantId, userId),
  });
  return handleJson<DatasetSummary[]>(res);
}

export async function fetchObservations(
  tenantId: string,
  params: Record<string, string | undefined> = {},
  userId?: string
): Promise<CanonicalObservation[]> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v && v !== "all" && v !== "All") qs.set(k, v);
  });
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const res = await fetch(`${getApiBaseUrl()}/api/v1/observations${suffix}`, {
    headers: tenantHeaders(tenantId, userId),
  });
  return handleJson<CanonicalObservation[]>(res);
}

export async function fetchDuplicates(
  tenantId: string,
  reviewStatus?: string,
  userId?: string
): Promise<DuplicateRelationship[]> {
  const suffix = reviewStatus && reviewStatus !== "all" ? `?review_status=${reviewStatus}` : "";
  const res = await fetch(`${getApiBaseUrl()}/api/v1/duplicates${suffix}`, {
    headers: tenantHeaders(tenantId, userId),
  });
  return handleJson<DuplicateRelationship[]>(res);
}

export async function reviewDuplicateCandidate(
  tenantId: string,
  duplicateId: string,
  reviewStatus: "confirmed_duplicate" | "distinct_experience",
  userId?: string
): Promise<DuplicateRelationship> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/duplicates/${duplicateId}`, {
    method: "PATCH",
    headers: {
      ...tenantHeaders(tenantId, userId),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ review_status: reviewStatus }),
  });
  return handleJson<DuplicateRelationship>(res);
}

export async function runEmbeddingsAndClustering(
  tenantId: string,
  similarityThreshold = 0.35,
  userId?: string
): Promise<{
  job_id: string;
  clusters_created: number;
  clustered_observations: number;
  unclustered_observations: number;
  processing_version: string;
}> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/pipeline/cluster`, {
    method: "POST",
    headers: {
      ...tenantHeaders(tenantId, userId),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ similarity_threshold: similarityThreshold, min_cluster_size: 2 }),
  });
  return handleJson(res);
}

export async function fetchClusters(tenantId: string, userId?: string): Promise<ClusterSummary[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/clusters`, {
    headers: tenantHeaders(tenantId, userId),
  });
  return handleJson<ClusterSummary[]>(res);
}

export async function fetchOperationsOverview(
  tenantId: string,
  userId?: string
): Promise<OperationsOverview> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/operations/overview`, {
    headers: tenantHeaders(tenantId, userId),
  });
  return handleJson<OperationsOverview>(res);
}

export async function testConnector(
  tenantId: string,
  connectorType: string,
  payload: Record<string, unknown> = {},
  userId?: string
): Promise<ConnectorTestResult> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/connectors/${connectorType}/test`, {
    method: "POST",
    headers: {
      ...tenantHeaders(tenantId, userId),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  return handleJson<ConnectorTestResult>(res);
}

export async function syncConnector(
  tenantId: string,
  connectorType: string,
  payload: Record<string, unknown> = {},
  userId?: string
): Promise<{
  job_id: string;
  retrieved_count: number;
  imported_count: number;
  duplicate_count: number;
  near_duplicate_candidates: number;
}> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/connectors/${connectorType}/sync`, {
    method: "POST",
    headers: {
      ...tenantHeaders(tenantId, userId),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function retryIngestionJob(
  tenantId: string,
  jobId: string,
  userId?: string
): Promise<IngestionJobRecord> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/jobs/${jobId}/retry`, {
    method: "POST",
    headers: tenantHeaders(tenantId, userId),
  });
  return handleJson<IngestionJobRecord>(res);
}
