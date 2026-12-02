/**
 * Cuepoint Phase 4 Validation Lab API client.
 * Uses shared tenant/session headers and ApiError status classification (401/403/503).
 */
import { ApiError, buildApiHeaders, getApiBaseUrl } from "./signal-api";
import type { ResearchReportRecord } from "./phase3-api";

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

export type ValidationStatus =
  | "UNVALIDATED"
  | "VALIDATING"
  | "WEAK_EVIDENCE"
  | "PROMISING"
  | "VALIDATED"
  | "REJECTED"
  | "NEEDS_MORE_EVIDENCE";

export interface ValidationProject {
  id: string;
  tenant_id: string;
  opportunity_id: string;
  classification_id: string | null;
  title: string;
  consumer_problem: string;
  target_segment: string;
  proposed_solution: string;
  product_category: string | null;
  industry_category: string | null;
  opportunity_score: number | null;
  demand_stage: string | null;
  validation_status: ValidationStatus;
  problem_validation: Record<string, unknown>;
  demand_validation: Record<string, unknown>;
  competitive_validation: Record<string, unknown>;
  feasibility_validation: Record<string, unknown>;
  validation_thresholds: Record<string, unknown>;
  is_demo: boolean;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ValidationHypothesis {
  id: string;
  project_id: string;
  concept_name: string;
  proposed_solution: string;
  core_value_proposition: string;
  differentiation: string;
  target_customer: string;
  expected_outcome: string;
  main_assumptions: string[];
  rejection_reasons: string[];
  evidence_type: string;
  status: string;
  created_at: string;
}

export interface ValidationExperimentResult {
  id: string;
  experiment_id: string;
  sample_size_actual: number;
  positive_signals: number;
  negative_signals: number;
  neutral_signals: number;
  outcome_summary: string;
  metrics: Record<string, unknown>;
  passed_success_criteria: boolean | null;
  interpretation: string | null;
  recorded_by: string;
  recorded_at: string;
}

export interface ValidationExperiment {
  id: string;
  project_id: string;
  hypothesis_id: string | null;
  name: string;
  experiment_type: string;
  objective: string;
  hypothesis: string;
  target_segment: string;
  method: string;
  sample_size_target: number;
  success_criteria: string;
  failure_criteria: string;
  start_date: string | null;
  end_date: string | null;
  status: "DRAFT" | "PLANNED" | "ACTIVE" | "COMPLETED" | "CANCELLED";
  interpretation: string | null;
  next_steps: string | null;
  results: ValidationExperimentResult[];
  created_at: string;
}

export interface CustomerInterview {
  id: string;
  participant_id: string;
  participant_code: string;
  participant_alias: string;
  participant_segment: string;
  participant_geography: string;
  is_repeat_participant: boolean;
  interview_date: string;
  objective: string;
  notes: string;
  pain_points: string[];
  existing_solutions: string[];
  unmet_needs: string[];
  purchase_behaviour: string | null;
  explicit_wtp_statement: string | null;
  wtp_amount: number | null;
  wtp_currency: string;
  contradicts_hypothesis: boolean;
  follow_up_required: boolean;
  evidence_type: string;
  responses: Array<{
    id: string;
    question_text: string;
    response_text: string;
    is_leading_flagged: boolean;
  }>;
}

export interface ValidationSurvey {
  id: string;
  public_slug: string;
  title: string;
  description: string;
  target_segment: string;
  status: "DRAFT" | "PUBLISHED" | "CLOSED";
  target_responses: number;
  response_count: number;
  questions: Array<{
    id: string;
    position: number;
    question_type: string;
    prompt: string;
    options: string[];
    required: boolean;
  }>;
  created_at: string;
}

export interface SurveyAnalytics {
  survey_id: string;
  title: string;
  status: string;
  total_responses: number;
  unique_respondents: number;
  target_responses: number;
  completion_rate_pct: number;
  segment_breakdown: Record<string, number>;
  price_sensitivity_summary: {
    sample_size: number;
    median_selected_price: number;
    min_price: number;
    max_price: number;
    note: string;
  } | null;
  contradictory_text_signals: number;
  question_analytics: Array<{
    question_id: string;
    prompt: string;
    question_type: string;
    response_count: number;
    distribution: Record<string, number>;
    mean?: number;
    median?: number;
    sample_excerpts?: string[];
  }>;
  limitations: string[];
}

export interface LandingPageExperiment {
  id: string;
  public_slug: string;
  product_concept: string;
  headline: string;
  value_proposition: string;
  target_audience: string;
  primary_cta: string;
  price_display: string | null;
  duration_days: number;
  success_criteria: string;
  status: string;
  is_demo: boolean;
  stats: {
    page_visits: number;
    unique_visitors: number;
    cta_clicks: number;
    waitlist_registrations: number;
    conversion_rate_pct: number;
    traffic_sources: Record<string, number>;
    demo_visits: number;
    demo_waitlist_registrations: number;
  };
}

export interface PricingExperiment {
  id: string;
  name: string;
  method: string;
  proposed_price: number;
  currency: string;
  pricing_model: string;
  target_segment: string;
  test_price_points: number[];
  status: string;
}

export interface PricingAnalytics {
  pricing_experiment_id: string;
  method: string;
  proposed_price: number;
  currency: string;
  total_responses: number;
  evidence_breakdown: {
    hypothetical_stated_count: number;
    landing_page_price_clicks: number;
    deposits_or_preorders: number;
    verified_purchases: number;
    verified_revenue_recorded: number;
  };
  stated_would_buy_rate_pct: number | null;
  van_westendorp: {
    sample_size: number;
    point_of_marginal_cheapness: number;
    point_of_marginal_expensiveness: number;
    optimal_price_point: number;
    indifference_price_point: number;
    acceptable_price_range: [number, number];
    proposed_price_within_range: boolean;
    warning: string;
  } | null;
  gabor_granger_curve: Array<{
    price: number;
    sample_size: number;
    would_buy_count: number;
    demand_pct: number;
    expected_revenue_index: number;
  }>;
  has_actual_purchase_behaviour: boolean;
  limitations: string[];
}

export interface ValidationEvidenceLink {
  id: string;
  source_kind: string;
  source_label: string;
  collection_method: string;
  collection_date: string;
  excerpt: string;
  stance: "supporting" | "contradicting" | "alternative_explanation" | "neutral";
  evidence_type: string;
  is_independent: boolean;
  is_critical_contradiction: boolean;
  resolved: boolean;
  resolution_note: string | null;
}

export interface ValidationDimension {
  score: number | null;
  status: "SCORED" | "INSUFFICIENT_DATA";
  weight: number;
  evidence_used: string[];
  missing_information: string[];
  confidence: string;
  explanation: string;
}

export interface ValidationAssessment {
  id?: string;
  total_score: number | null;
  confidence_label: string;
  recommended_status: string;
  dimensions: Record<string, ValidationDimension>;
  score_delta: number | null;
  change_explanation: string;
  evidence_counts: Record<string, number>;
  assessed_at?: string;
}

export interface ContradictionsSummary {
  total_warnings: number;
  critical_contradiction_count: number;
  contradicting_evidence_count: number;
  alternative_explanation_count: number;
  warnings: Array<{
    code: string;
    severity: string;
    title: string;
    explanation: string;
    evidence_ids: string[];
  }>;
  what_could_prove_wrong: string[];
  suggested_follow_up_experiments: string[];
}

export interface PromotionGates {
  eligible_for_validated: boolean;
  failed_gates: string[];
  checks: Array<{
    gate: string;
    passed: boolean;
    actual: unknown;
    required: unknown;
  }>;
}

export interface ValidationDecision {
  id: string;
  project_id: string;
  project_title?: string;
  opportunity_id?: string;
  previous_status: string;
  new_status: string;
  actor_id: string;
  actor_type: string;
  reason: string;
  decided_at: string;
}

export interface ValidationWorkspace {
  project: ValidationProject;
  hypotheses: ValidationHypothesis[];
  experiments: ValidationExperiment[];
  interviews: CustomerInterview[];
  participants: Array<{ id: string; participant_code: string; display_alias: string; segment: string; is_repeat_participant: boolean }>;
  interview_templates: Array<{ template_id: string; title: string; description: string; questions: string[] }>;
  surveys: ValidationSurvey[];
  surveys_analytics: SurveyAnalytics[];
  landing_pages: LandingPageExperiment[];
  pricing_experiments: PricingExperiment[];
  pricing_analyses: PricingAnalytics[];
  evidence_links: ValidationEvidenceLink[];
  competitor_landscape: Array<{ id: string; brand_name: string; product_name: string; price_info: string | null; product_description: string }>;
  contradictions: ContradictionsSummary;
  current_assessment: ValidationAssessment;
  assessment_history: ValidationAssessment[];
  promotion_gates: PromotionGates;
  decisions: ValidationDecision[];
}

export interface ValidationOverview {
  counts: {
    total_projects: number;
    active_experiments: number;
    completed_experiments: number;
    promising_opportunities: number;
    validated_opportunities: number;
    needs_more_evidence: number;
    rejected_opportunities: number;
  };
  projects: ValidationProject[];
  recent_decisions: ValidationDecision[];
}

export async function fetchValidationOverview(tenantId: string, userId?: string): Promise<ValidationOverview> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/overview`, {
    headers: buildApiHeaders(tenantId, userId),
  });
  return parseJson<ValidationOverview>(res);
}

export async function bootstrapValidationProject(
  tenantId: string,
  payload: { opportunity_id: string; title?: string; consumer_problem?: string; target_segment?: string; proposed_solution?: string },
  userId?: string
): Promise<ValidationProject> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/from-opportunity`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ValidationProject>(res);
}

export async function fetchValidationWorkspace(
  tenantId: string,
  projectIdOrOppId: string,
  userId?: string
): Promise<ValidationWorkspace> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectIdOrOppId}`, {
    headers: buildApiHeaders(tenantId, userId),
  });
  return parseJson<ValidationWorkspace>(res);
}

export async function updateValidationProject(
  tenantId: string,
  projectId: string,
  updates: Record<string, unknown>,
  userId?: string
): Promise<ValidationProject> {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}`, {
    method: "PATCH",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(updates),
  });
  return parseJson<ValidationProject>(res);
}

export async function createValidationHypothesis(
  tenantId: string,
  projectId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/hypotheses`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ValidationHypothesis>(res);
}

export async function createValidationExperiment(
  tenantId: string,
  projectId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/experiments`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ValidationExperiment>(res);
}

export async function updateValidationExperiment(
  tenantId: string,
  experimentId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/experiments/${experimentId}`, {
    method: "PATCH",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ValidationExperiment>(res);
}

export async function duplicateValidationExperiment(tenantId: string, experimentId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/experiments/${experimentId}/duplicate`, {
    method: "POST",
    headers: buildApiHeaders(tenantId, userId),
  });
  return parseJson<ValidationExperiment>(res);
}

export async function archiveValidationExperiment(tenantId: string, experimentId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/experiments/${experimentId}`, {
    method: "DELETE",
    headers: buildApiHeaders(tenantId, userId),
  });
  return parseJson<{ archived: boolean }>(res);
}

export async function recordExperimentResultApi(
  tenantId: string,
  experimentId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/experiments/${experimentId}/results`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ValidationExperimentResult>(res);
}

export async function createInterviewApi(
  tenantId: string,
  projectId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/interviews`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<CustomerInterview>(res);
}

export async function importInterviewsCsvApi(tenantId: string, projectId: string, file: File, userId?: string) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/interviews/import-csv`, {
    method: "POST",
    headers: buildApiHeaders(tenantId, userId),
    body: form,
  });
  return parseJson<{ imported_count: number; rejected_count: number }>(res);
}

export async function exportInterviewsCsvApi(tenantId: string, projectId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/interviews/export-csv`, {
    headers: buildApiHeaders(tenantId, userId),
  });
  if (!res.ok) throw new ApiError(`CSV export failed (HTTP ${res.status})`, res.status);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `cuepoint-interviews-${projectId}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export async function createSurveyApi(
  tenantId: string,
  projectId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/surveys`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ValidationSurvey>(res);
}

export async function updateSurveyStatusApi(
  tenantId: string,
  surveyId: string,
  status: "DRAFT" | "PUBLISHED" | "CLOSED",
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/surveys/${surveyId}/status?status=${status}`, {
    method: "PATCH",
    headers: buildApiHeaders(tenantId, userId),
  });
  return parseJson<ValidationSurvey>(res);
}

export async function exportSurveyCsvApi(tenantId: string, surveyId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/surveys/${surveyId}/export-csv`, {
    headers: buildApiHeaders(tenantId, userId),
  });
  if (!res.ok) throw new ApiError(`Survey CSV export failed (HTTP ${res.status})`, res.status);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `cuepoint-survey-${surveyId}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export async function updateLandingPageStatusApi(
  tenantId: string,
  landingPageId: string,
  status: "DRAFT" | "PUBLISHED" | "CLOSED",
  userId?: string
) {
  const res = await fetch(
    `${getApiBaseUrl()}/api/v1/validation/landing-pages/${landingPageId}/status?status=${status}`,
    {
      method: "PATCH",
      headers: buildApiHeaders(tenantId, userId),
    }
  );
  return parseJson<LandingPageExperiment>(res);
}

export async function createLandingPageApi(
  tenantId: string,
  projectId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/landing-pages`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<LandingPageExperiment>(res);
}

export async function importCampaignCsvApi(tenantId: string, landingPageId: string, file: File, userId?: string) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/landing-pages/${landingPageId}/import-campaign-csv`, {
    method: "POST",
    headers: buildApiHeaders(tenantId, userId),
    body: form,
  });
  return parseJson<{ imported_visits: number; imported_clicks: number; imported_signups: number }>(res);
}

export async function createPricingExperimentApi(
  tenantId: string,
  projectId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/pricing`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<PricingExperiment>(res);
}

export async function recordPricingResponseApi(
  tenantId: string,
  pricingExperimentId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/pricing/${pricingExperimentId}/responses`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<{ response: Record<string, unknown>; analytics: PricingAnalytics }>(res);
}

export async function addValidationEvidenceApi(
  tenantId: string,
  projectId: string,
  payload: Record<string, unknown>,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/evidence`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<ValidationEvidenceLink>(res);
}

export async function resolveContradictionApi(
  tenantId: string,
  linkId: string,
  resolutionNote: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/evidence/${linkId}/resolve`, {
    method: "PATCH",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify({ resolution_note: resolutionNote }),
  });
  return parseJson<ValidationEvidenceLink>(res);
}

export async function runValidationAssessmentApi(tenantId: string, projectId: string, userId?: string) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/assess`, {
    method: "POST",
    headers: buildApiHeaders(tenantId, userId),
  });
  return parseJson<{ assessment: ValidationAssessment; contradictions: ContradictionsSummary; promotion_gates: PromotionGates }>(res);
}

export async function recordValidationDecisionApi(
  tenantId: string,
  projectId: string,
  newStatus: ValidationStatus,
  reason: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/decisions`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify({ new_status: newStatus, reason }),
  });
  return parseJson<ValidationDecision>(res);
}

export async function askValidationAssistantApi(
  tenantId: string,
  projectId: string,
  question: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/assistant`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  return parseJson<{
    refused: boolean;
    reason?: string;
    mode?: string;
    labeled_sections: Record<string, string>;
    citations: Array<{ reference_type: string; reference_id: string; source_label: string; evidence_type: string; stance: string; excerpt: string }>;
    limitations?: string;
  }>(res);
}

export async function generateValidationReportApi(
  tenantId: string,
  projectId: string,
  reportType: string,
  customTitle?: string,
  userId?: string
) {
  const res = await fetch(`${getApiBaseUrl()}/api/v1/validation/projects/${projectId}/reports/generate`, {
    method: "POST",
    headers: { ...buildApiHeaders(tenantId, userId), "Content-Type": "application/json" },
    body: JSON.stringify({ report_type: reportType, custom_title: customTitle || null }),
  });
  return parseJson<ResearchReportRecord>(res);
}
