"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { ArrowRight, Bookmark, BookmarkCheck, FlaskConical } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { DEFAULT_FILTERS, FilterBar } from "@/components/filter-bar";
import { DemoDataBadge, RecordStatusBadge } from "@/components/cuepoint";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_OPPORTUNITIES, filterOpportunities } from "@/lib/demo-data";
import {
  fetchIntegratedOpportunities,
  type IntegratedOpportunityRecord,
} from "@/lib/phase3-api";
import type { IntelligenceFilters } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace-context";

export default function OpportunityRadarPage() {
  const { organization, user, savedOpportunityIds, toggleSavedOpportunity } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [filters, setFilters] = useState<IntelligenceFilters>(DEFAULT_FILTERS);
  const [liveOpps, setLiveOpps] = useState<IntegratedOpportunityRecord[]>([]);

  useEffect(() => {
    fetchIntegratedOpportunities(tenantId, userId)
      .then(setLiveOpps)
      .catch(() => {
        // backend offline: preserve demo radar
      });
  }, [tenantId, userId]);

  const opportunities = useMemo(() => filterOpportunities(DEMO_OPPORTUNITIES, filters), [filters]);

  const scatterData = useMemo(
    () =>
      opportunities.map((o) => ({
        id: o.id,
        name: o.title,
        category: o.categoryName,
        evidenceQuality: o.score.dimensions.evidenceQuality,
        demandMomentum: o.score.dimensions.demandMomentum,
        totalScore: o.score.totalScore,
      })),
    [opportunities]
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Integrated Opportunity Intelligence · Observed vs. Interpretation vs. Hypothesis
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Product Opportunity Radar
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Connects classified consumer problems, longitudinal demand stages, competitor gaps,
              and forecasts into transparent product hypotheses ready for validation.
            </p>
          </div>
          <Link href="/validation">
            <Button variant="outline" size="sm">
              <FlaskConical className="h-3.5 w-3.5" />
              Validation Lab Handoff
            </Button>
          </Link>
        </div>

        {/* Live Phase 3 Integrated Tenant Opportunities */}
        {liveOpps.length > 0 && (
          <section className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl font-semibold">
                Tenant Integrated Opportunities ({liveOpps.length})
              </h2>
              <RecordStatusBadge status="ANALYZED" />
            </div>

            {liveOpps.map((item) => (
              <Card key={item.id} className="border-primary/25">
                <CardHeader>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] uppercase">
                        <RecordStatusBadge status="ANALYZED" />
                        <span className="rounded bg-elevated px-2 py-0.5 text-evidence">
                          Demand: {item.interpretation.demand_stage}
                        </span>
                        <span className="rounded bg-elevated px-2 py-0.5 text-evidence">
                          Gap: {item.interpretation.competitor_gap_label.replace(/_/g, " ")}
                        </span>
                      </div>
                      <CardTitle className="font-display text-xl">{item.title}</CardTitle>
                    </div>
                    <div className="rounded-md border border-primary/25 bg-primary/5 px-3.5 py-2 text-right font-mono">
                      <div className="text-2xl font-semibold tabular-nums text-primary">
                        {item.score.total_score.toFixed(1)}
                      </div>
                      <div className="text-[10px] uppercase text-evidence">7-Dim Score</div>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="grid gap-3 text-xs md:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded border border-border bg-elevated/50 p-3">
                    <div className="font-mono text-[10px] font-semibold uppercase text-signal">
                      Observed
                    </div>
                    <p className="mt-1 text-foreground">{item.observed.summary}</p>
                  </div>
                  <div className="rounded border border-border bg-elevated/50 p-3">
                    <div className="font-mono text-[10px] font-semibold uppercase text-primary">
                      Interpretation
                    </div>
                    <p className="mt-1 text-foreground">{item.interpretation.unmet_need}</p>
                  </div>
                  <div className="rounded border border-warning/30 bg-warning/5 p-3">
                    <div className="font-mono text-[10px] font-semibold uppercase text-warning">
                      Hypothesis (Not Fact)
                    </div>
                    <p className="mt-1 text-foreground">{item.hypothesis.proposed_concept}</p>
                  </div>
                  <div className="rounded border border-border bg-card p-3">
                    <div className="font-mono text-[10px] font-semibold uppercase text-evidence">
                      Recommended Next Step
                    </div>
                    <p className="mt-1 text-muted-foreground">
                      {item.next_step.recommended_investigation}
                    </p>
                    <Link
                      href={`/validation/${encodeURIComponent(item.id)}`}
                      className="mt-2 inline-flex items-center gap-1 font-medium text-primary hover:underline"
                    >
                      Validate in Validation Lab <ArrowRight className="h-3 w-3" />
                    </Link>
                  </div>
                </CardContent>
              </Card>
            ))}
          </section>
        )}

        <div className="flex items-center justify-between border-t border-border pt-4">
          <h2 className="font-display text-lg font-semibold">Reference Demo Opportunity Radar</h2>
          <DemoDataBadge />
        </div>

        <FilterBar filters={filters} onChange={setFilters} showStatusFilter={true} />

        <Card>
          <CardHeader>
            <CardTitle>Evidence Quality vs. Demand Momentum Matrix</CardTitle>
            <CardDescription>
              Upper-right quadrant highlights concepts backed by both strong evidence quality and
              accelerating consumer interest.
            </CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 12, right: 20, bottom: 8, left: -10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis
                  type="number"
                  dataKey="evidenceQuality"
                  name="Evidence Quality"
                  domain={[55, 100]}
                  tick={{ fontSize: 11 }}
                  stroke="hsl(var(--evidence))"
                />
                <YAxis
                  type="number"
                  dataKey="demandMomentum"
                  name="Demand Momentum"
                  domain={[55, 100]}
                  tick={{ fontSize: 11 }}
                  stroke="hsl(var(--evidence))"
                />
                <ZAxis type="number" dataKey="totalScore" range={[120, 420]} name="Composite Score" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "hsl(var(--card))",
                    borderColor: "hsl(var(--border))",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Scatter name="Opportunities" data={scatterData} fill="hsl(var(--primary))" fillOpacity={0.75} />
              </ScatterChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <div className="grid gap-4">
          {opportunities.map((opp, index) => {
            const isSaved = savedOpportunityIds.includes(opp.id);
            return (
              <Card key={opp.id} className="transition-colors hover:border-primary/40">
                <CardContent className="p-5">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="max-w-3xl space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-evidence">
                          #{String(index + 1).padStart(2, "0")}
                        </span>
                        <Badge variant="outline">{opp.industryName}</Badge>
                        <Badge variant="secondary">{opp.categoryName}</Badge>
                        <DemoDataBadge label="DEMO" />
                      </div>
                      <Link href={`/opportunities/${opp.id}`} className="group block">
                        <h3 className="font-display text-lg font-semibold leading-snug group-hover:text-primary">
                          {opp.title}
                        </h3>
                      </Link>
                      <p className="text-sm text-muted-foreground">
                        <strong className="text-foreground">Market gap:</strong>{" "}
                        {opp.identifiedMarketGap}
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-2">
                      <div className="rounded-md border border-primary/25 bg-primary/5 px-4 py-2 text-right font-mono">
                        <div className="text-2xl font-semibold tabular-nums text-primary">
                          {opp.score.totalScore.toFixed(1)}
                        </div>
                        <div className="text-[10px] uppercase text-evidence">7-Dim Score</div>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => toggleSavedOpportunity(opp.id)}
                        className="h-8 text-xs"
                      >
                        {isSaved ? (
                          <>
                            <BookmarkCheck className="h-3.5 w-3.5 text-primary" /> Saved
                          </>
                        ) : (
                          <>
                            <Bookmark className="h-3.5 w-3.5" /> Save
                          </>
                        )}
                      </Button>
                    </div>
                  </div>
                  <div className="mt-3 flex items-center justify-between border-t border-border pt-3 text-xs">
                    <span className="text-muted-foreground">{opp.geography}</span>
                    <Link
                      href={`/opportunities/${opp.id}`}
                      className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                    >
                      Full dossier &amp; score rationale <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </AppShell>
  );
}
