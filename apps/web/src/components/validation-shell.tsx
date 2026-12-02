"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  ClipboardList,
  DollarSign,
  FileBarChart2,
  FlaskConical,
  LayoutGrid,
  MessageSquare,
  Scale,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { DemoDataBadge } from "@/components/cuepoint";
import type { ValidationWorkspace } from "@/lib/validation-api";

const STATUS_TONE: Record<string, string> = {
  VALIDATED: "border-signal/40 bg-signal/10 text-signal",
  PROMISING: "border-primary/40 bg-primary/10 text-primary",
  VALIDATING: "border-border bg-elevated text-foreground",
  WEAK_EVIDENCE: "border-warning/40 bg-warning/10 text-warning",
  NEEDS_MORE_EVIDENCE: "border-warning/40 bg-warning/10 text-warning",
  REJECTED: "border-destructive/40 bg-destructive/10 text-destructive",
  UNVALIDATED: "border-border bg-elevated text-muted-foreground",
};

export function ValidationWorkspaceShell({
  opportunityId,
  workspace,
  children,
}: {
  opportunityId: string;
  workspace: ValidationWorkspace | null;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const base = `/validation/${encodeURIComponent(opportunityId)}`;
  const tabs = [
    { href: base, label: "Overview & Decision", icon: LayoutGrid },
    { href: `${base}/experiments`, label: "Experiments & Waitlist", icon: FlaskConical },
    { href: `${base}/interviews`, label: "Interviews", icon: MessageSquare },
    { href: `${base}/surveys`, label: "Surveys", icon: ClipboardList },
    { href: `${base}/pricing`, label: "Pricing & WTP", icon: DollarSign },
    { href: `${base}/evidence`, label: "Evidence & Biases", icon: Scale },
    { href: `${base}/reports`, label: "Validation Reports", icon: FileBarChart2 },
  ];

  const proj = workspace?.project;
  const score = workspace?.current_assessment?.total_score;
  const warnings = workspace?.contradictions?.total_warnings ?? 0;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/validation"
            className="inline-flex items-center gap-1.5 font-mono text-xs text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            All Validation Workspaces
          </Link>
          {proj && (
            <div className="flex flex-wrap items-center gap-2">
              {proj.is_demo && <DemoDataBadge label="DEMO OPPORTUNITY" />}
              <span
                className={`rounded border px-2.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                  STATUS_TONE[proj.validation_status] || STATUS_TONE.UNVALIDATED
                }`}
              >
                {proj.validation_status.replace(/_/g, " ")}
              </span>
              <span className="rounded border border-primary/25 bg-primary/5 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-primary tabular-nums">
                Validation Score: {score !== null && score !== undefined ? `${score.toFixed(1)}/100` : "INSUFFICIENT DATA"}
              </span>
              {warnings > 0 && (
                <span className="inline-flex items-center gap-1 rounded border border-warning/40 bg-warning/10 px-2 py-0.5 font-mono text-[10px] text-warning">
                  <AlertTriangle className="h-3 w-3" />
                  {warnings} warning(s)
                </span>
              )}
            </div>
          )}
        </div>

        {proj && (
          <div className="border-b border-border pb-4">
            <span className="font-mono text-[10px] uppercase tracking-widest text-evidence">
              {proj.industry_category || "Consumer Intelligence"} · {proj.product_category || "Validation Lab"}
            </span>
            <h1 className="mt-1 font-display text-2xl font-semibold tracking-tight sm:text-3xl">
              {proj.title}
            </h1>
            <p className="mt-1 max-w-3xl text-xs text-muted-foreground">
              <strong className="text-foreground">Problem:</strong> {proj.consumer_problem} ·{" "}
              <strong className="text-foreground">Segment:</strong> {proj.target_segment}
            </p>
          </div>
        )}

        {/* Sub-Navigation */}
        <nav aria-label="Validation workspace sections" className="flex flex-wrap gap-1.5 border-b border-border pb-3">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = pathname === tab.href;
            return (
              <Link
                key={tab.href}
                href={tab.href}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "bg-primary text-primary-foreground"
                    : "border border-border bg-card text-muted-foreground hover:bg-elevated hover:text-foreground"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </Link>
            );
          })}
        </nav>

        {children}
      </div>
    </AppShell>
  );
}
