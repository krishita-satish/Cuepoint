"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  FlaskConical,
  Plus,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { DemoDataBadge } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_OPPORTUNITIES } from "@/lib/demo-data";
import {
  fetchIntegratedOpportunities,
  type IntegratedOpportunityRecord,
} from "@/lib/phase3-api";
import {
  bootstrapValidationProject,
  fetchValidationOverview,
  type ValidationOverview,
} from "@/lib/validation-api";
import { useWorkspace } from "@/lib/workspace-context";

const STATUS_BADGE: Record<string, string> = {
  VALIDATED: "border-signal/40 bg-signal/10 text-signal",
  PROMISING: "border-primary/40 bg-primary/10 text-primary",
  VALIDATING: "border-border bg-elevated text-foreground",
  WEAK_EVIDENCE: "border-warning/40 bg-warning/10 text-warning",
  NEEDS_MORE_EVIDENCE: "border-warning/40 bg-warning/10 text-warning",
  REJECTED: "border-destructive/40 bg-destructive/10 text-destructive",
  UNVALIDATED: "border-border bg-elevated text-muted-foreground",
};

function ValidationLabOverviewContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [overview, setOverview] = useState<ValidationOverview | null>(null);
  const [liveOpps, setLiveOpps] = useState<IntegratedOpportunityRecord[]>([]);
  const [selectedOppId, setSelectedOppId] = useState(
    searchParams.get("opportunity") || DEMO_OPPORTUNITIES[0].id
  );
  const [loading, setLoading] = useState(true);
  const [launching, setLaunching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [ov, opps] = await Promise.all([
        fetchValidationOverview(tenantId, userId),
        fetchIntegratedOpportunities(tenantId, userId).catch(() => [] as IntegratedOpportunityRecord[]),
      ]);
      setOverview(ov);
      setLiveOpps(opps);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load Validation Lab overview.");
    } finally {
      setLoading(false);
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleOpenOpportunity = async (oppId: string) => {
    setLaunching(true);
    setError(null);
    try {
      const proj = await bootstrapValidationProject(tenantId, { opportunity_id: oppId }, userId);
      router.push(`/validation/${encodeURIComponent(proj.opportunity_id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initialize validation workspace.");
    } finally {
      setLaunching(false);
    }
  };

  const c = overview?.counts;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Phase 4 · Validation Lab · From Market Signals to Proven Opportunities
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Product Validation Lab
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Test whether a consumer signal represents a real problem people will actually pay to solve —
              combining structured experiments, interviews, surveys, pricing tests, contradiction detection,
              and gated decision audits.
            </p>
          </div>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
            <AlertCircle className="mr-1.5 inline h-4 w-4" />
            {error}
          </div>
        )}

        {/* KPI Strip */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          {[
            { label: "Being Validated", value: c?.total_projects ?? 0, tone: "text-foreground" },
            { label: "Active Experiments", value: c?.active_experiments ?? 0, tone: "text-primary" },
            { label: "Completed Exps", value: c?.completed_experiments ?? 0, tone: "text-signal" },
            { label: "Promising", value: c?.promising_opportunities ?? 0, tone: "text-primary" },
            { label: "Needs Evidence", value: c?.needs_more_evidence ?? 0, tone: "text-warning" },
            { label: "Rejected", value: c?.rejected_opportunities ?? 0, tone: "text-destructive" },
          ].map((stat) => (
            <Card key={stat.label}>
              <CardHeader className="pb-2">
                <span className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                  {stat.label}
                </span>
                <CardTitle className={`font-mono text-2xl tabular-nums ${stat.tone}`}>
                  {stat.value}
                </CardTitle>
              </CardHeader>
            </Card>
          ))}
        </div>

        {/* Start Validating Directly From Opportunity Radar */}
        <Card className="border-primary/25">
          <CardHeader>
            <CardTitle>Launch Opportunity Validation Workspace</CardTitle>
            <CardDescription>
              Select any live Opportunity Radar record or catalog opportunity to start validating without
              re-entering consumer problem, segment, or competitor context.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <select
                aria-label="Select opportunity to validate"
                value={selectedOppId}
                onChange={(e) => setSelectedOppId(e.target.value)}
                className="h-9 min-w-[280px] flex-1 rounded-md border border-input bg-card px-3 text-xs"
              >
                {liveOpps.length > 0 && (
                  <optgroup label="Live Tenant Opportunities (Phase 3)">
                    {liveOpps.map((o) => (
                      <option key={o.id} value={o.id}>
                        [LIVE · {o.score.total_score.toFixed(1)}] {o.title}
                      </option>
                    ))}
                  </optgroup>
                )}
                <optgroup label="Demonstration Catalog Opportunities">
                  {DEMO_OPPORTUNITIES.map((o) => (
                    <option key={o.id} value={o.id}>
                      [DEMO · {o.score.totalScore.toFixed(1)}] {o.title}
                    </option>
                  ))}
                </optgroup>
              </select>
              <Button
                disabled={launching}
                onClick={() => void handleOpenOpportunity(selectedOppId)}
              >
                <Plus className="h-4 w-4" />
                {launching ? "Opening Workspace..." : "Open Validation Workspace"}
              </Button>
            </div>
            <div className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/5 p-3 text-[11px] text-muted-foreground">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
              <span>
                <strong className="text-foreground">Evidence Integrity Rule:</strong> A high Opportunity Score
                never automatically promotes an opportunity to <strong>VALIDATED</strong>. Promotion requires
                real problem, demand, solution, and willingness-to-pay evidence with zero unresolved critical
                contradictions.
              </span>
            </div>
          </CardContent>
        </Card>

        {/* Active Validation Workspaces + Recent Decisions */}
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-8">
            <h2 className="font-display text-xl font-semibold">
              Active Validation Workspaces ({overview?.projects.length ?? 0})
            </h2>
            {loading ? (
              <p className="font-mono text-xs text-evidence">Loading validation workspaces...</p>
            ) : !overview || overview.projects.length === 0 ? (
              <Card>
                <CardContent className="py-10 text-center text-xs text-muted-foreground">
                  <FlaskConical className="mx-auto mb-2 h-6 w-6 text-evidence" />
                  <p className="font-medium text-foreground">No opportunities are being validated yet.</p>
                  <p className="mt-1">
                    Select an opportunity above or click <strong>Validate</strong> on{" "}
                    <Link href="/opportunities" className="text-primary underline">
                      Opportunity Radar
                    </Link>{" "}
                    to begin structured testing.
                  </p>
                </CardContent>
              </Card>
            ) : (
              <div className="space-y-3">
                {overview.projects.map((p) => (
                  <Card key={p.id}>
                    <CardHeader className="pb-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                              STATUS_BADGE[p.validation_status] || STATUS_BADGE.UNVALIDATED
                            }`}
                          >
                            {p.validation_status.replace(/_/g, " ")}
                          </span>
                          {p.is_demo && <DemoDataBadge label="DEMO SEED" />}
                          {p.demand_stage && (
                            <span className="rounded bg-elevated px-2 py-0.5 font-mono text-[10px] text-evidence">
                              Demand: {p.demand_stage}
                            </span>
                          )}
                        </div>
                        <Link href={`/validation/${encodeURIComponent(p.opportunity_id)}`}>
                          <Button variant="outline" size="sm">
                            Open Workspace
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Button>
                        </Link>
                      </div>
                      <CardTitle className="pt-1 font-display text-lg">{p.title}</CardTitle>
                      <CardDescription>{p.consumer_problem}</CardDescription>
                    </CardHeader>
                    <CardContent className="flex flex-wrap gap-4 font-mono text-[11px] text-evidence">
                      <span>Segment: {p.target_segment}</span>
                      {p.opportunity_score !== null && (
                        <span>Opp Score: {p.opportunity_score.toFixed(1)}/100</span>
                      )}
                      <span>Updated: {p.updated_at.slice(0, 10)}</span>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-3 lg:col-span-4">
            <h2 className="font-display text-xl font-semibold">Recent Validation Decisions</h2>
            <Card>
              <CardContent className="space-y-3 pt-5 text-xs">
                {!overview || overview.recent_decisions.length === 0 ? (
                  <p className="text-muted-foreground">
                    No validation decisions recorded yet. Promotions, rejections, and downgrades appear
                    here in an immutable audit trail.
                  </p>
                ) : (
                  overview.recent_decisions.map((d) => (
                    <div key={d.id} className="rounded border border-border bg-elevated/40 p-3">
                      <div className="flex items-center justify-between gap-2 font-mono text-[10px]">
                        <span className="font-semibold text-primary">
                          {d.previous_status} → {d.new_status}
                        </span>
                        <span className="text-evidence">{d.decided_at.slice(0, 10)}</span>
                      </div>
                      <div className="mt-1 font-medium text-foreground">
                        {d.project_title || d.project_id}
                      </div>
                      <p className="mt-0.5 text-muted-foreground">{d.reason}</p>
                      <div className="mt-1 font-mono text-[10px] text-evidence">Actor: {d.actor_id}</div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </AppShell>
  );
}

export default function ValidationLabPage() {
  return (
    <Suspense fallback={<AppShell><p className="font-mono text-xs text-evidence">Loading Validation Lab...</p></AppShell>}>
      <ValidationLabOverviewContent />
    </Suspense>
  );
}
