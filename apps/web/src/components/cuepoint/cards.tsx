import React from "react";
import Link from "next/link";
import { ArrowRight, ExternalLink, Info, Quote } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ConsumerProblem, ProductOpportunity, TrendSignal } from "@/lib/types";
import type { RecordStatus } from "@/lib/signal-api";
import {
  ConfidencePill,
  DemoDataBadge,
  MomentumBadge,
  RecordStatusBadge,
} from "./badges";

export function SourceAttribution({
  sourceName,
  sourceType,
  timestamp,
  geography,
  originalUrl,
  recordStatus,
}: {
  sourceName: string;
  sourceType?: string;
  timestamp?: string | null;
  geography?: string | null;
  originalUrl?: string | null;
  recordStatus?: RecordStatus;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 font-mono text-[11px] text-evidence">
      {recordStatus && <RecordStatusBadge status={recordStatus} />}
      <span className="font-medium text-foreground">{sourceName}</span>
      {sourceType && <span>· {sourceType.replace(/_/g, " ")}</span>}
      {geography && <span>· {geography}</span>}
      {timestamp && <span>· {timestamp.slice(0, 10)}</span>}
      {originalUrl && (
        <a
          href={originalUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 text-primary hover:underline"
        >
          Source <ExternalLink className="h-3 w-3" />
        </a>
      )}
    </div>
  );
}

export function EvidenceSnippet({
  excerpt,
  sourceName,
  sourceType,
  timestamp,
  geography,
  originalUrl,
  recordStatus = "DEMO",
  className,
}: {
  excerpt: string;
  sourceName: string;
  sourceType?: string;
  timestamp?: string | null;
  geography?: string | null;
  originalUrl?: string | null;
  recordStatus?: RecordStatus;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-lg border border-border bg-card p-4 transition-colors duration-150 hover:border-primary/30",
        className
      )}
    >
      <SourceAttribution
        sourceName={sourceName}
        sourceType={sourceType}
        timestamp={timestamp}
        geography={geography}
        originalUrl={originalUrl}
        recordStatus={recordStatus}
      />
      <blockquote className="mt-2.5 flex items-start gap-2.5 text-[14px] leading-relaxed text-foreground">
        <Quote className="mt-1 h-3.5 w-3.5 shrink-0 text-evidence" />
        <span>&ldquo;{excerpt}&rdquo;</span>
      </blockquote>
    </div>
  );
}

export function TrendScoreBreakdown({
  metrics,
}: {
  metrics: Array<{ label: string; value: number; note?: string; tone?: "default" | "signal" | "warning" }>;
}) {
  return (
    <div className="space-y-3">
      {metrics.map((m) => (
        <div key={m.label} className="space-y-1">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-foreground">{m.label}</span>
            <span className="font-mono font-semibold tabular-nums text-foreground">{m.value}/100</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-elevated">
            <div
              className={cn(
                "h-full rounded-full transition-all duration-200",
                m.tone === "signal"
                  ? "bg-signal"
                  : m.tone === "warning"
                    ? "bg-warning"
                    : "bg-primary"
              )}
              style={{ width: `${Math.min(100, Math.max(0, m.value))}%` }}
            />
          </div>
          {m.note && <p className="text-[11px] text-muted-foreground">{m.note}</p>}
        </div>
      ))}
    </div>
  );
}

export function TrendCard({ trend, href }: { trend: TrendSignal; href?: string }) {
  const target = href || `/demand/${trend.id}`;
  return (
    <Link
      href={target}
      className="group block rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-primary/40"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="font-mono text-[11px] uppercase tracking-wider text-evidence">
            {trend.categoryName}
          </span>
          {trend.isDemo && <DemoDataBadge label="DEMO" />}
        </div>
        <MomentumBadge momentumPct={trend.momentumPct} stage={trend.stage} />
      </div>
      <h3 className="mt-2.5 font-display text-lg font-semibold leading-snug tracking-tight text-foreground group-hover:text-primary">
        {trend.title}
      </h3>
      <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{trend.summary}</p>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <ConfidencePill confidence={trend.confidence} />
          <span className="font-mono text-[11px] text-evidence">
            Tier: {trend.highestEvidenceTier.replace(/_/g, " ")}
          </span>
        </div>
        <span className="inline-flex items-center gap-1 font-medium text-primary">
          Trend dossier <ArrowRight className="h-3.5 w-3.5" />
        </span>
      </div>
    </Link>
  );
}

export function ConsumerInsightCard({ problem }: { problem: ConsumerProblem }) {
  return (
    <Link
      href={`/problems/${problem.id}`}
      className="group block rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-primary/40"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="rounded border border-border bg-elevated px-2 py-0.5 text-[11px] font-medium">
            {problem.categoryName}
          </span>
          {problem.isDemo && <DemoDataBadge label="DEMO" />}
        </div>
        <span className="font-mono text-[11px] text-evidence tabular-nums">
          {problem.sourceChannels.length} channels · {problem.independentObservationCount} independent obs
        </span>
      </div>
      <h3 className="mt-2.5 font-display text-lg font-semibold leading-snug tracking-tight group-hover:text-primary">
        {problem.title}
      </h3>
      <p className="mt-1.5 line-clamp-2 text-sm leading-relaxed text-muted-foreground">
        {problem.explanation}
      </p>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs text-muted-foreground">
        <div className="flex items-center gap-2">
          <ConfidencePill confidence={problem.confidence} />
          <span>{problem.geographicContext.join(", ")}</span>
        </div>
        <span className="font-mono text-[11px] text-evidence">
          Source count ≠ independent customer count
        </span>
      </div>
    </Link>
  );
}

export function OpportunityCard({ opportunity }: { opportunity: ProductOpportunity }) {
  return (
    <Link
      href={`/opportunities/${opportunity.id}`}
      className="group block rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-primary/40"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded border border-primary/25 bg-primary/5 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-primary">
              Recommended Concept (Not Observed Fact)
            </span>
            {opportunity.isDemo && <DemoDataBadge label="DEMO" />}
          </div>
          <h3 className="font-display text-lg font-semibold leading-snug tracking-tight group-hover:text-primary">
            {opportunity.title}
          </h3>
        </div>
        <div className="shrink-0 rounded-md border border-border bg-elevated px-3 py-1.5 text-right font-mono">
          <div className="text-xl font-semibold tabular-nums text-primary">
            {opportunity.score.totalScore.toFixed(1)}
          </div>
          <div className="text-[9px] uppercase tracking-wider text-evidence">Score / 100</div>
        </div>
      </div>

      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
        <strong className="text-foreground">Gap:</strong> {opportunity.identifiedMarketGap}
      </p>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs text-muted-foreground">
        <span>
          Segment: <strong className="text-foreground">{opportunity.consumerSegment}</strong>
        </span>
        <span className="inline-flex items-center gap-1 font-medium text-primary">
          Evidence &amp; assumptions <ArrowRight className="h-3.5 w-3.5" />
        </span>
      </div>
    </Link>
  );
}

export function DataCoverageNotice({
  title = "Data Coverage & Methodology Notice",
  message,
  isDemo = true,
}: {
  title?: string;
  message: string;
  isDemo?: boolean;
}) {
  return (
    <div className="rounded-lg border border-border bg-elevated/80 p-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-foreground">
          <Info className="h-3.5 w-3.5 text-primary" />
          {title}
        </div>
        {isDemo && <DemoDataBadge />}
      </div>
      <p className="mt-1.5 leading-relaxed text-muted-foreground">{message}</p>
    </div>
  );
}
