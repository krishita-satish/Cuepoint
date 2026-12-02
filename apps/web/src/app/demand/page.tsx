"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ConfidencePill, DataCoverageNotice, DemoDataBadge, TrendCard } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_TRENDS, VERTICALS } from "@/lib/demo-data";
import {
  fetchDemandHistory,
  runDemandAnalysis,
  type DemandStageHistoryRecord,
} from "@/lib/phase3-api";
import { useWorkspace } from "@/lib/workspace-context";

export default function EmergingDemandPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [industry, setIndustry] = useState("all");
  const [history, setHistory] = useState<DemandStageHistoryRecord[]>([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    try {
      const items = await fetchDemandHistory(tenantId, userId);
      setHistory(items);
    } catch {
      // keep demo trends visible cleanly
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleAnalyze = async () => {
    setAnalyzing(true);
    setNotice(null);
    try {
      const res = await runDemandAnalysis(tenantId, userId);
      setHistory(res);
      setNotice(
        `Evaluated longitudinal demand stages for ${res.length} subject(s) with collection-volume bias adjustment.`
      );
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Demand analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  };

  const trends = DEMO_TRENDS.filter((t) => industry === "all" || t.industrySlug === industry);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Longitudinal Demand-Stage Intelligence
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Emerging Trends &amp; Demand
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Tracks stage transitions (EMERGING, ACCELERATING, MAINSTREAM, SATURATING, DECLINING,
              INSUFFICIENT_DATA) normalized against total collection volume.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" onClick={handleAnalyze} disabled={analyzing}>
              <Sparkles className="h-3.5 w-3.5" />
              {analyzing ? "Analyzing..." : "Analyze Longitudinal Stages"}
            </Button>
            <select
              aria-label="Filter demand by industry"
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              className="h-9 rounded-md border border-input bg-card px-3 text-xs font-medium"
            >
              <option value="all">All Industries</option>
              {VERTICALS.map((v) => (
                <option key={v.slug} value={v.slug}>
                  {v.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {notice && (
          <div className="rounded-lg border border-signal/35 bg-signal/10 px-4 py-2.5 text-xs text-signal">
            {notice}
          </div>
        )}

        {/* Live Longitudinal Stage History */}
        {history.length > 0 && (
          <section className="space-y-3">
            <h2 className="font-display text-xl font-semibold">
              Tenant Longitudinal Stage History ({history.length})
            </h2>
            <div className="grid gap-4 lg:grid-cols-2">
              {history.map((item) => (
                <Card key={item.id}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                          item.current_stage === "ACCELERATING"
                            ? "border-signal/40 bg-signal/10 text-signal"
                            : item.current_stage === "INSUFFICIENT_DATA" || item.current_stage === "SATURATING"
                              ? "border-warning/40 bg-warning/10 text-warning"
                              : item.current_stage === "DECLINING"
                                ? "border-destructive/40 bg-destructive/10 text-destructive"
                                : "border-primary/30 bg-primary/10 text-primary"
                        }`}
                      >
                        {item.current_stage.replace(/_/g, " ")}
                      </span>
                      <ConfidencePill confidence={item.confidence_label} />
                    </div>
                    <CardTitle className="pt-1 text-base">{item.subject_title}</CardTitle>
                    <CardDescription>{item.explanation}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    <div className="flex flex-wrap gap-3 font-mono text-[11px] text-evidence">
                      <span>Volume: {item.observation_volume}</span>
                      <span>Sources: {item.independent_source_count}</span>
                      <span>Persistence: {item.persistence_score}%</span>
                      {item.previous_stage && <span>Prev: {item.previous_stage}</span>}
                    </div>
                    <p className="text-[11px] text-muted-foreground">{item.limitations}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>
        )}

        <div className="flex items-center justify-between border-t border-border pt-4">
          <h2 className="font-display text-lg font-semibold">Reference Demo Trend Trajectories</h2>
          <DemoDataBadge />
        </div>

        <DataCoverageNotice
          isDemo={true}
          message="Reference trend trajectories below use the labeled Demonstration Dataset. Click 'Analyze Longitudinal Stages' above to compute live stage transitions from your ingested tenant observations."
        />

        <div className="grid gap-6 lg:grid-cols-2">
          {trends.map((trend) => (
            <TrendCard key={trend.id} trend={trend} />
          ))}
        </div>
      </div>
    </AppShell>
  );
}
