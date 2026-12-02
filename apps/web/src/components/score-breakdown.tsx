import React from "react";
import { SCORE_DIMENSION_LABELS } from "@/lib/scoring";
import type { OpportunityScoreDimensions, OpportunityScoreResult } from "@/lib/types";

export function ScoreBreakdown({ score }: { score: OpportunityScoreResult }) {
  const keys = Object.keys(SCORE_DIMENSION_LABELS) as Array<keyof OpportunityScoreDimensions>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border pb-3">
        <div>
          <div className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
            Explainable Composite Score
          </div>
          <div className="text-xs text-muted-foreground">
            Deterministic weighted average across 7 auditable dimensions (0–100 scale)
          </div>
        </div>
        <div className="flex items-baseline gap-1 font-mono">
          <span className="text-3xl font-semibold tabular-nums text-foreground">
            {score.totalScore.toFixed(1)}
          </span>
          <span className="text-xs text-muted-foreground">/ 100</span>
        </div>
      </div>

      <div className="space-y-3">
        {keys.map((key) => {
          const meta = SCORE_DIMENSION_LABELS[key];
          const value = score.dimensions[key];
          const weightPct = Math.round(score.weights[key] * 100);
          const rationale = score.dimensionRationales[key];

          return (
            <div key={key} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-foreground">{meta.label}</span>
                  <span className="rounded bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                    w={weightPct}%
                  </span>
                </div>
                <span className="font-mono font-semibold tabular-nums text-foreground">
                  {value}/100
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-secondary">
                <div
                  className="h-full rounded-full bg-primary transition-all"
                  style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
                />
              </div>
              {rationale && (
                <p className="text-[11px] leading-relaxed text-muted-foreground">{rationale}</p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
