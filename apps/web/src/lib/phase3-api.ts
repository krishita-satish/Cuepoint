/**
 * Cuepoint Phase 3 Intelligence API client (Classifications, Demand History,
 * Competitor Gaps, Ask Cuepoint RAG, Forecast Ledger, Integrated Opportunities & PDF Reports).
 */
import { ApiError, buildApiHeaders, getApiBaseUrl } from "./signal-api";

function headers(tenantId: string, userId?: string): Record<string, string> {
  return buildApiHeaders(tenantId, userId);
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `API request failed (HTTP ${res.status})`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (data.detail) detail = data.detail;
    } catch {
      // keep default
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

export interface SystemHealth {
  database: {
    provider: string;
    status: string;
    pgvector_available: boolean;
    is_production_postgres: boolean;
    details: string;
  };
  llm: {
    provider: string;
    model: string;
    status: string;
    external_llm_enabled: boolean;
    message: string;
  };
  embeddings: {
    provider: string;
    model_name: string;
    model_version: string;
    dimensions: number;
  };
  rate_limiter?: {
    backend: string;
    redis_required: boolean;
  };
}

export interface AuditLogRecord {
  id: string;
  tenant_id: string;
  actor_id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface ProblemClassificationRecord {
  id: string;
  tenant_id: string;
  cluster_id: string | null;
  classification_label: string;
  industry_category: string;
  product_category: string;
  consumer_problem: string;
  consumer_need: string;
  severity: "low" | "moderate" | "high" | "critical";
  frequency_count: number;
  recurrence_summary: string;
  emotional_intensity: "low" | "moderate" | "high";
  existing_workaround: string;
  unmet_need: string;
  explicit_purchase_intent: boolean;
  purchase_intent_evidence: string | null;
  customer_segment: string;
  geography: string;
  commercial_relevance: number;
  explanation: string;
  supporting_observation_ids: string[];
  evidence_excerpts: Array<{
    observation_id: string;
    source_name: string;
    source_type: string;
    published_at: string;
    excerpt: string;
    original_url?: string | null;
    record_status: string;
  }>;
  confidence_score: number;
  confidence_label: "low" | "medium" | "high" | "unsupported";
  model_provider: string;
  model_name: string;
  model_version: string;
  limitations: string;
  review_status: string;
  record_status: string;
  review_history?: Array<{
    id: string;
    reviewer_id: string;
    action: string;
    notes: string | null;
    created_at: string;
  }>;
  processed_at: string;
}

export interface DemandStageHistoryRecord {
  id: string;
  subject_id: string;
  subject_title: string;
  product_category: string | null;
  current_stage: "EMERGING" | "ACCELERATING" | "MAINSTREAM" | "SATURATING" | "DECLINING" | "INSUFFICIENT_DATA";
  previous_stage: string | null;
  transitioned_at: string | null;
  observation_volume: number;
  normalized_growth_rate: number | null;
  acceleration: number | null;
  persistence_score: number;
  source_diversity_score: number;
  independent_source_count: number;
  window_buckets: Array<{ period: string; count: number; tenant_total: number; normalized_share: number }>;
  explanation: string;
  confidence_label: "low" | "medium" | "high";
  limitations: string;
  recorded_at: string;
}

export interface CompetitorOfferingRecord {
  id: string;
  brand_name: string;
  product_name: string;
  product_category: string;
  product_description: string;
  target_segment: string | null;
  claimed_features: string[];
  price_info: string | null;
  geography: string;
  source_url: string | null;
  last_observed_at: string;
  linked_problem_ids: string[];
}

export interface MarketGapRecord {
  id: string;
  problem_classification_id: string;
  problem_title: string;
  consumer_problem: string;
  product_category: string;
  gap_label: "POTENTIAL_GAP" | "PARTIALLY_ADDRESSED" | "APPARENTLY_ADDRESSED" | "INSUFFICIENT_COMPETITOR_EVIDENCE";
  composite_gap_score: number;
  dimension_scores: Record<string, number>;
  dimension_weights: Record<string, number>;
  adequately_served_needs: string[];
  partially_served_needs: string[];
  underserved_needs: string[];
  underserved_segments: string[];
  compared_competitor_ids: string[];
  explanation: string;
  limitations: string;
  confidence_label: "low" | "medium" | "high";
  assessed_at: string;
}

export interface ResearchConversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ResearchCitation {
  id: string;
  reference_type: string;
  reference_id: string;
  source_name: string;
  source_type: string;
  source_date: string | null;
  excerpt: string;
  original_url: string | null;
  evidence_status: string;
}

export interface ResearchMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  research_mode: string | null;
  content: string;
  structured_answer: {
    direct_answer: string;
    what_evidence_shows: string;
    why_it_matters: string;
    confidence: "low" | "medium" | "high";
    confidence_explanation: string;
    limitations: string;
    recommended_next_action: string;
  } | null;
  confidence_label: string | null;
  limitations: string | null;
  model_provider: string | null;
  model_name: string | null;
  citations: ResearchCitation[];
  created_at: string;
}

export interface ForecastRecord {
  id: string;
  target_type: string;
  subject_id: string;
  subject_title: string;
  product_category: string | null;
  baseline_value: number;
  horizon_days: number;
  prediction_date: string;
  target_date: string;
  predicted_value: number;
  predicted_lower: number | null;
  predicted_upper: number | null;
  predicted_direction: "up" | "flat" | "down";
  historical_window: Array<{ period: string; value: number }>;
  model_name: string;
  model_version: string;
  baseline_model_name: string;
  baseline_predicted_value: number;
  confidence_explanation: string;
  assumptions: string[];
  evidence_references: string[];
  limitations: string;
  evaluation_status: "NOT_EVALUATED" | "PENDING_OUTCOME" | "EVALUATED" | "INSUFFICIENT_OUTCOME_DATA";
  snapshot_hash: string | null;
  evaluations: Array<{
    id: string;
    actual_value: number | null;
    mae: number | null;
    rmse: number | null;
    mase: number | null;
    directional_correct: boolean | null;
    within_interval: boolean | null;
    coverage_limitation_note: string | null;
    evaluation_status: string;
    evaluated_at: string;
  }>;
  created_at: string;
}

export interface ForecastPerformanceSummary {
  total_forecasts: number;
  pending_outcome: number;
  evaluated_count: number;
  insufficient_outcome_data: number;
  mean_mae: number | null;
  mean_rmse: number | null;
  mean_mase: number | null;
  directional_accuracy_pct: number | null;
  interval_coverage_pct: number | null;
  calibration_status: string;
  calibration_note: string;
}

export interface IntegratedOpportunityRecord {
  id: string;
  classification_id: string;
  title: string;
  product_category: string;
  industry_category: string;
  record_status: string;
  is_demo: boolean;
  observed: {
    summary: string;
    supporting_observation_ids: string[];
    frequency_count: number;
    explicit_purchase_intent: boolean;
  };
  interpretation: {
    consumer_problem: string;
    unmet_need: string;
    existing_workaround: string;
    target_customer_segment: string;
    demand_stage: string;
    demand_explanation: string;
    competitor_gap_label: string;
    competitor_gap_explanation: string;
    forecast_context: {
      forecast_id: string;
      predicted_value: number;
      predicted_direction: string;
      evaluation_status: string;
    } | null;
  };
  hypothesis: {
    proposed_concept: string;
    assumptions: string[];
    risks: string[];
  };
  next_step: {
    recommended_investigation: string;
    validation_questions: string[];
    validation_lab_handoff: string;
  };
  confidence_label: string;
  score: {
    total_score: number;
    dimensions: Record<string, number>;
    weights: Record<string, number>;
  };
}

export interface ResearchReportRecord {
  id: string;
  report_type: string;
  title: string;
  executive_summary: string;
  content: {
    data_coverage?: {
      observations: number;
      distinct_sources: string[];
      classifications: number;
      competitors: number;
      forecasts: number;
    };
    sections?: Array<{ key: string; title: string; items?: Array<Record<string, unknown>> }>;
    evidence_appendix?: Array<{
      id: string;
      source_name: string;
      date: string;
      status: string;
      url?: string | null;
      excerpt: string;
    }>;
    methodology?: string;
  };
  evidence_count: number;
  limitations_note: string;
  is_demo: boolean;
  status: string;
  snapshot_hash: string | null;
  generated_at: string;
}

export async function fetchSystemHealth(): Promise<SystemHealth> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/system/health`);
  return parseJson<SystemHealth>(res);
}

// Classifications
export async function runClassifications(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/classifications/run`, {
    method: "POST",
    headers: headers(tenantId, userId),
  });
  return parseJson<{ job_id: string; classifications_created: number; items: ProblemClassificationRecord[] }>(res);
}

export async function fetchClassifications(tenantId: string, reviewStatus?: string, userId?: string) {
  const qs = reviewStatus && reviewStatus !== "all" ? `?review_status=${reviewStatus}` : "";
  const res = await fetch(`${getApiBaseUrl()}/api/v1/classifications${qs}`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<ProblemClassificationRecord[]>(res);
}

export async function reviewClassification(
  tenantId: string,
  classificationId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/classifications/${classificationId}/review`, {
    method: "PATCH",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ProblemClassificationRecord>(res);
}

// Demand Stage History
export async function runDemandAnalysis(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/demand/analyze`, {
    method: "POST",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  return parseJson<DemandStageHistoryRecord[]>(res);
}

export async function fetchDemandHistory(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/demand/history`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<DemandStageHistoryRecord[]>(res);
}

// Competitor Offerings & Market Gaps
export async function fetchCompetitorOfferings(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/competitors/offerings`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<CompetitorOfferingRecord[]>(res);
}

export async function createCompetitorOffering(
  tenantId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/competitors/offerings`, {
    method: "POST",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<CompetitorOfferingRecord>(res);
}

export async function importCompetitorsCsv(tenantId: string, file: File, userId?: string) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${getApiBaseUrl()}/api/v1/competitors/import-csv`, {
    method: "POST",
    headers: headers(tenantId, userId),
    body: form,
  });
  return parseJson<{ imported_count: number; rejected_count: number }>(res);
}

export async function runMarketGapAnalysis(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/market-gaps/analyze`, {
    method: "POST",
    headers: headers(tenantId, userId),
  });
  return parseJson<MarketGapRecord[]>(res);
}

export async function fetchMarketGaps(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/market-gaps`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<MarketGapRecord[]>(res);
}

// Ask Cuepoint Conversations
export async function fetchResearchConversations(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/research/conversations`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<ResearchConversation[]>(res);
}

export async function renameResearchConversation(
  tenantId: string,
  conversationId: string,
  title: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/research/conversations/${conversationId}`, {
    method: "PATCH",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
  return parseJson<ResearchConversation>(res);
}

export async function deleteResearchConversation(
  tenantId: string,
  conversationId: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/research/conversations/${conversationId}`, {
    method: "DELETE",
    headers: headers(tenantId, userId),
  });
  return parseJson<{ deleted: boolean }>(res);
}

export async function fetchConversationMessages(
  tenantId: string,
  conversationId: string,
  userId?: string
) {
  const res = await fetch(
    `${getApiBaseUrl()}/api/v1/research/conversations/${conversationId}/messages`,
    { headers: headers(tenantId, userId) }
  );
  return parseJson<ResearchMessage[]>(res);
}

export async function askCuepointApi(
  tenantId: string,
  payload: { question: string; conversation_id?: string | null; category?: string; brand?: string },
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/research/ask`, {
    method: "POST",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<{
    conversation: ResearchConversation;
    message: ResearchMessage;
    injection_sanitized: boolean;
    rejected_citations: string[];
  }>(res);
}

// Forecast Ledger
export async function fetchForecasts(tenantId: string, status?: string, userId?: string) {
  const qs = status && status !== "all" ? `?status=${status}` : "";
  const res = await fetch(`${getApiBaseUrl()}/api/v1/forecasts${qs}`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<ForecastRecord[]>(res);
}

export async function fetchForecastDetail(tenantId: string, forecastId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/forecasts/${forecastId}`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<ForecastRecord>(res);
}

export async function fetchForecastPerformance(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/forecasts/performance`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<ForecastPerformanceSummary>(res);
}

export async function createForecastApi(
  tenantId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/forecasts`, {
    method: "POST",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ForecastRecord>(res);
}

export async function evaluateForecastApi(
  tenantId: string,
  forecastId: string,
  payload: { actual_value: number | null; coverage_changed_materially: boolean; coverage_limitation_note?: string },
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/forecasts/${forecastId}/evaluate`, {
    method: "POST",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ForecastRecord>(res);
}

// Integrated Opportunities
export async function fetchIntegratedOpportunities(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/opportunities/integrated`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<IntegratedOpportunityRecord[]>(res);
}

// Reports & PDF Download
export async function generateReportApi(
  tenantId: string,
  reportType: string,
  customTitle?: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/reports/generate`, {
    method: "POST",
    headers: { ...headers(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify({ report_type: reportType, custom_title: customTitle || null }),
  });
  return parseJson<ResearchReportRecord>(res);
}

export async function fetchReportsApi(tenantId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/reports`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<ResearchReportRecord[]>(res);
}

export async function archiveClassification(
  tenantId: string,
  classificationId: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/classifications/${classificationId}`, {
    method: "DELETE",
    headers: headers(tenantId, userId),
  });
  return parseJson<{ archived: boolean; id: string }>(res);
}

export async function archiveCompetitorOffering(
  tenantId: string,
  offeringId: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/competitors/offerings/${offeringId}`, {
    method: "DELETE",
    headers: headers(tenantId, userId),
  });
  return parseJson<{ archived: boolean; id: string }>(res);
}

export async function fetchAuditLogs(tenantId: string, limit = 25, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/audit-logs?limit=${limit}`, {
    headers: headers(tenantId, userId),
  });
  return parseJson<AuditLogRecord[]>(res);
}

export async function downloadReportPdf(tenantId: string, reportId: string, filename: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/reports/${reportId}/pdf`, {
    headers: headers(tenantId, userId),
  });
  if (!res.ok) {
    if (res.status === 401 || res.status === 403) {
      throw new ApiError(`Permission denied (HTTP ${res.status}): cannot export report PDF.`, res.status);
    }
    throw new ApiError(`PDF download failed (HTTP ${res.status})`, res.status);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
