import React from "react";
import { ArrowDownRight, ArrowUpRight, Minus, ShieldAlert } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ConnectorHealthStatus, RecordStatus } from "@/lib/signal-api";
import type { Confidence, TrendStage } from "@/lib/types";

export function DemoDataBadge({ label = "DEMONSTRATION DATA", className }: { label?: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border border-warning/40 bg-warning/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-warning",
        className
      )}
    >
      <ShieldAlert className="h-3 w-3" />
      {label}
    </span>
  );
}

export function RecordStatusBadge({ status, className }: { status: RecordStatus; className?: string }) {
  const styles: Record<RecordStatus, string> = {
    DEMO: "border-warning/40 bg-warning/10 text-warning",
    IMPORTED: "border-primary/35 bg-primary/10 text-primary",
    OBSERVED: "border-signal/40 bg-signal/10 text-signal",
    ANALYZED: "border-foreground/20 bg-elevated text-foreground",
    VALIDATED: "border-signal/50 bg-signal/15 text-signal font-semibold",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded border px-2 py-0.5 font-mono text-[10px] font-medium uppercase tracking-wider",
        styles[status],
        className
      )}
    >
      {status}
    </span>
  );
}

export function MomentumBadge({
  momentumPct,
  stage,
  className,
}: {
  momentumPct: number;
  stage?: TrendStage;
  className?: string;
}) {
  const isPositive = momentumPct > 5;
  const isNegative = momentumPct < -5 || stage === "potentially_oversaturated" || stage === "declining";
  const isWarning = stage === "potentially_oversaturated" || stage === "seasonal";

  const tone = isWarning
    ? "border-warning/40 bg-warning/10 text-warning"
    : isNegative
      ? "border-destructive/40 bg-destructive/10 text-destructive"
      : isPositive
        ? "border-signal/40 bg-signal/10 text-signal"
        : "border-border bg-elevated text-muted-foreground";

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums",
        tone,
        className
      )}
    >
      {isPositive ? (
        <ArrowUpRight className="h-3 w-3" />
      ) : isNegative ? (
        <ArrowDownRight className="h-3 w-3" />
      ) : (
        <Minus className="h-3 w-3" />
      )}
      {momentumPct > 0 ? `+${momentumPct.toFixed(1)}%` : `${momentumPct.toFixed(1)}%`}
      {stage ? ` · ${stage.replace(/_/g, " ")}` : ""}
    </span>
  );
}

export function ConfidencePill({
  confidence,
  className,
}: {
  confidence: Confidence;
  className?: string;
}) {
  const tone =
    confidence === "high"
      ? "border-signal/35 bg-signal/10 text-signal"
      : confidence === "medium"
        ? "border-border bg-elevated text-foreground"
        : "border-warning/35 bg-warning/10 text-warning";
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-wider",
        tone,
        className
      )}
    >
      Confidence: {confidence}
    </span>
  );
}

export function SourceStatus({
  status,
  className,
}: {
  status: ConnectorHealthStatus;
  className?: string;
}) {
  const config: Record<ConnectorHealthStatus, { label: string; tone: string; dot: string }> = {
    CONNECTED: {
      label: "CONNECTED",
      tone: "border-signal/40 bg-signal/10 text-signal",
      dot: "bg-signal",
    },
    READY: {
      label: "READY",
      tone: "border-primary/35 bg-primary/10 text-primary",
      dot: "bg-primary",
    },
    NOT_CONFIGURED: {
      label: "NOT CONFIGURED",
      tone: "border-border bg-elevated text-evidence",
      dot: "bg-evidence",
    },
    RATE_LIMITED: {
      label: "RATE LIMITED",
      tone: "border-warning/40 bg-warning/10 text-warning",
      dot: "bg-warning",
    },
    AUTH_ERROR: {
      label: "AUTH ERROR",
      tone: "border-destructive/40 bg-destructive/10 text-destructive",
      dot: "bg-destructive",
    },
    ERROR: {
      label: "ERROR",
      tone: "border-destructive/40 bg-destructive/10 text-destructive",
      dot: "bg-destructive",
    },
  };
  const cfg = config[status] || config.NOT_CONFIGURED;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider",
        cfg.tone,
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", cfg.dot)} />
      {cfg.label}
    </span>
  );
}

export function CitationChip({
  label,
  href,
  external,
}: {
  label: string;
  href?: string | null;
  external?: boolean;
}) {
  const cls =
    "inline-flex items-center gap-1 rounded border border-border bg-elevated px-2 py-0.5 font-mono text-[11px] text-evidence transition-colors duration-150 hover:border-primary/40 hover:text-primary";
  if (!href) {
    return <span className={cls}>{label}</span>;
  }
  return (
    <a
      href={href}
      target={external ? "_blank" : undefined}
      rel={external ? "noopener noreferrer" : undefined}
      className={cls}
    >
      {label}
      {external ? " ↗" : " →"}
    </a>
  );
}
