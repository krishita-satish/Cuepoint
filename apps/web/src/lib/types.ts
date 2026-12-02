export type DataOrigin =
  | "demo_seed"
  | "csv_upload"
  | "api_connector"
  | "rss_feed"
  | "manual_validation";

export type VerificationStatus =
  | "demonstration"
  | "unverified_signal"
  | "corroborated"
  | "validated_commercial";

export type Sentiment = "very_negative" | "negative" | "mixed" | "neutral" | "positive";
export type Severity = "low" | "moderate" | "high" | "critical";
export type Confidence = "low" | "medium" | "high";
export type TrendStage =
  | "newly_appearing"
  | "accelerating"
  | "consistent"
  | "declining"
  | "seasonal"
  | "potentially_oversaturated";

export type DemandTier =
  | "attention"
  | "interest"
  | "purchase_intention"
  | "verified_purchase";

export type OpportunityStatus =
  | "detected"
  | "under_review"
  | "validating"
  | "validated"
  | "deprioritized";

export interface ProvenanceFields {
  isDemo: boolean;
  dataOrigin: DataOrigin;
  verificationStatus: VerificationStatus;
}

export interface EvidenceReference extends ProvenanceFields {
  id: string;
  sourceChannel: string;
  sourceLabel: string;
  sourceUrl?: string | null;
  excerpt: string;
  geography: string;
  observedAt: string;
  sentiment: Sentiment;
  demandTier: DemandTier;
  isDeduplicatedCanonical: boolean;
}

export interface ActivityPoint {
  period: string;
  independentObservations: number;
  rawMentions: number;
}

export interface ConsumerProblem extends ProvenanceFields {
  id: string;
  slug: string;
  title: string;
  explanation: string;
  industrySlug: string;
  industryName: string;
  categorySlug: string;
  categoryName: string;
  independentObservationCount: number;
  rawMentionCount: number;
  sourceChannels: string[];
  geographicContext: string[];
  consumerSegments: string[];
  firstObservedAt: string;
  lastObservedAt: string;
  recentActivity30d: number;
  sentiment: Sentiment;
  recurrence: string;
  severity: Severity;
  confidence: Confidence;
  activitySeries: ActivityPoint[];
  supportingObservations: EvidenceReference[];
  linkedOpportunityIds: string[];
}

export interface OpportunityScoreDimensions {
  problemRecurrence: number;
  evidenceQuality: number;
  demandMomentum: number;
  competitiveWhitespace: number;
  commercialRelevance: number;
  feasibility: number;
  dataCoverage: number;
}

export interface OpportunityScoreResult {
  dimensions: OpportunityScoreDimensions;
  weights: Record<keyof OpportunityScoreDimensions, number>;
  totalScore: number;
  dimensionRationales: Record<keyof OpportunityScoreDimensions, string>;
}

export interface ProductOpportunity extends ProvenanceFields {
  id: string;
  slug: string;
  title: string;
  industrySlug: string;
  industryName: string;
  categorySlug: string;
  categoryName: string;
  primaryProblemId: string;
  consumerProblemSolved: string;
  targetCustomer: string;
  evidenceOfDemand: string;
  supportingComplaints: EvidenceReference[];
  existingCompetingSolutions: string;
  identifiedMarketGap: string;
  proposedProductConcept: string;
  potentialDifferentiators: string[];
  possiblePricePositioning: string;
  commercialRisks: string[];
  recommendedValidationExperiment: string;
  explicitAssumptions: string[];
  sourceReferences: string[];
  geography: string;
  consumerSegment: string;
  status: OpportunityStatus;
  score: OpportunityScoreResult;
}

export interface TrendSignal extends ProvenanceFields {
  id: string;
  title: string;
  summary: string;
  industrySlug: string;
  industryName: string;
  categoryName: string;
  signalCategory: "material" | "ingredient" | "aesthetic" | "feature" | "alternative" | "usage";
  stage: TrendStage;
  highestEvidenceTier: DemandTier;
  geography: string;
  momentumPct: number;
  confidence: Confidence;
  historicalSeries: Array<{
    period: string;
    attention: number;
    interest: number;
    purchaseIntention: number;
  }>;
}

export interface CompetitorProfile extends ProvenanceFields {
  id: string;
  name: string;
  industrySlug: string;
  industryName: string;
  categoryName: string;
  targetGeography: string;
  pricePositioning: string;
  commonFeatures: string[];
  repeatedNegativeFeedback: string[];
  productLimitations: string[];
  missingFeatures: string[];
  differentiationOpportunities: string[];
  sourceReferences: EvidenceReference[];
}

export interface IntelligenceReportSummary extends ProvenanceFields {
  id: string;
  title: string;
  reportType: string;
  industryName: string;
  generatedAt: string;
  evidenceCount: number;
  executiveSummary: string;
  limitationsNote: string;
}

export interface WorkspaceUser {
  id: string;
  email: string;
  fullName: string;
  authMode: "supabase" | "demo_local";
}

export interface OrganizationProfile {
  id: string;
  name: string;
  primaryIndustrySlug: string;
  targetCategories: string[];
  targetGeographies: string[];
  trackedCompetitors: string[];
  onboardingCompleted: boolean;
}

export interface IntelligenceFilters {
  industry: string;
  category: string;
  geography: string;
  source: string;
  timePeriod: string;
  segment: string;
  status: string;
  search: string;
}
