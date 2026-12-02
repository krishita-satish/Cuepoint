import type { OpportunityScoreDimensions, OpportunityScoreResult } from "./types";

export const DEFAULT_SCORE_WEIGHTS: Record<keyof OpportunityScoreDimensions, number> = {
  problemRecurrence: 0.2,
  evidenceQuality: 0.18,
  demandMomentum: 0.16,
  competitiveWhitespace: 0.15,
  commercialRelevance: 0.12,
  feasibility: 0.1,
  dataCoverage: 0.09,
};

export const SCORE_DIMENSION_LABELS: Record<
  keyof OpportunityScoreDimensions,
  { label: string; description: string }
> = {
  problemRecurrence: {
    label: "Problem Recurrence",
    description: "Independent deduplicated occurrences across time windows",
  },
  evidenceQuality: {
    label: "Evidence Quality",
    description: "Source diversity, concrete failure details, and specificity",
  },
  demandMomentum: {
    label: "Demand Momentum",
    description: "Directional slope in recent vs. baseline periods",
  },
  competitiveWhitespace: {
    label: "Competitive Whitespace",
    description: "Unresolved gaps across tracked competitor products",
  },
  commercialRelevance: {
    label: "Commercial Relevance",
    description: "Strategic fit with target vertical, replenishment & margins",
  },
  feasibility: {
    label: "Feasibility",
    description: "Manufacturing, formulation, and regulatory practicality",
  },
  dataCoverage: {
    label: "Data Coverage",
    description: "Geographic and multi-channel sample breadth",
  },
};

export function computeOpportunityScore(
  dimensions: OpportunityScoreDimensions,
  dimensionRationales: Record<keyof OpportunityScoreDimensions, string>,
  weights: Record<keyof OpportunityScoreDimensions, number> = DEFAULT_SCORE_WEIGHTS
): OpportunityScoreResult {
  const keys = Object.keys(DEFAULT_SCORE_WEIGHTS) as Array<keyof OpportunityScoreDimensions>;
  const weightSum = keys.reduce((acc, k) => acc + weights[k], 0);
  if (weightSum <= 0) {
    throw new Error("Scoring weight sum must be positive.");
  }

  const normalizedWeights = {} as Record<keyof OpportunityScoreDimensions, number>;
  let weightedSum = 0;

  for (const key of keys) {
    const val = dimensions[key];
    if (val < 0 || val > 100) {
      throw new Error(`Dimension '${key}' must be between 0 and 100.`);
    }
    const w = weights[key] / weightSum;
    normalizedWeights[key] = Number(w.toFixed(4));
    weightedSum += val * w;
  }

  return {
    dimensions,
    weights: normalizedWeights,
    totalScore: Number(Math.min(100, Math.max(0, weightedSum)).toFixed(1)),
    dimensionRationales,
  };
}
