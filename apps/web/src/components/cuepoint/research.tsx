import React from "react";
import Link from "next/link";
import { Calendar, Compass, FileText, ShieldAlert } from "lucide-react";
import type { Confidence } from "@/lib/types";
import { CitationChip, ConfidencePill, DemoDataBadge } from "./badges";

export function ForecastCard({
  title = "Forecast Ledger",
  statusNote = "Active — Immutable Snapshots & Outcome Evaluation",
}: {
  title?: string;
  statusNote?: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-primary">
          <Compass className="h-3.5 w-3.5 text-primary" />
          {title}
        </div>
        <span className="rounded border border-signal/35 bg-signal/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-signal">
          Phase 3 Active
        </span>
      </div>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
        Record immutable demand forecasts with transparent baselines (exponential smoothing, linear
        trend, moving average) and evaluate them against observed outcomes using MAE, RMSE &amp;
        MASE.
      </p>
      <div className="mt-4 flex items-center justify-between border-t border-border pt-3 text-xs">
        <span className="font-mono text-[11px] text-evidence">{statusNote}</span>
        <Link href="/forecasts" className="font-medium text-primary hover:underline">
          Open ledger →
        </Link>
      </div>
    </div>
  );
}

export function WeeklyBrief({
  title = "Weekly Intelligence Brief",
  period = "Upcoming Edition",
  summary,
  isDemo = true,
}: {
  title?: string;
  period?: string;
  summary?: string;
  isDemo?: boolean;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-evidence">
          <Calendar className="h-3.5 w-3.5 text-primary" />
          {period}
        </div>
        {isDemo && <DemoDataBadge label="DEMO EDITION" />}
      </div>
      <h3 className="mt-2 font-serif text-xl font-medium text-foreground">{title}</h3>
      <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
        {summary ||
          "Structured executive brief covering emerging signals, period-over-period shifts, consumer motivations, recommended experiments, and explicit methodology limitations."}
      </p>
      <div className="mt-4 flex items-center justify-between border-t border-border pt-3 text-xs">
        <span className="flex items-center gap-1.5 text-evidence">
          <FileText className="h-3.5 w-3.5" />
          PDF export pipeline planned for Phase 5
        </span>
        <Link href="/reports" className="font-medium text-primary hover:underline">
          View publication layout →
        </Link>
      </div>
    </div>
  );
}

export function ResearchAnswer({
  answer,
  citations,
  confidence,
  limitations,
  suggestedNextAction,
}: {
  answer: string;
  citations: Array<{ id: string; label: string; href?: string | null; external?: boolean }>;
  confidence: Confidence;
  limitations: string;
  suggestedNextAction: string;
}) {
  return (
    <div className="space-y-4 rounded-lg border border-border bg-card p-5 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
        <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-primary">
          Cuepoint Grounded Brief
        </span>
        <ConfidencePill confidence={confidence} />
      </div>

      <div className="whitespace-pre-line leading-relaxed text-foreground">{answer}</div>

      {citations.length > 0 && (
        <div className="space-y-1.5 border-t border-border pt-3">
          <div className="font-mono text-[10px] uppercase tracking-wider text-evidence">
            Supporting Evidence &amp; Source Links
          </div>
          <div className="flex flex-wrap gap-2">
            {citations.map((c) => (
              <CitationChip key={c.id} label={c.label} href={c.href} external={c.external} />
            ))}
          </div>
        </div>
      )}

      <div className="grid gap-3 border-t border-border pt-3 text-xs sm:grid-cols-2">
        <div className="rounded-md border border-warning/30 bg-warning/5 p-3">
          <div className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase text-warning">
            <ShieldAlert className="h-3.5 w-3.5" />
            Limitations
          </div>
          <p className="mt-1 leading-relaxed text-muted-foreground">{limitations}</p>
        </div>
        <div className="rounded-md border border-border bg-elevated p-3">
          <div className="font-mono text-[10px] font-semibold uppercase text-foreground">
            Suggested Next Action
          </div>
          <p className="mt-1 leading-relaxed text-muted-foreground">{suggestedNextAction}</p>
        </div>
      </div>
    </div>
  );
}
