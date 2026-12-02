"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowRight, MessageSquareText, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { DEFAULT_FILTERS, FilterBar } from "@/components/filter-bar";
import {
  ConsumerInsightCard,
  DemoDataBadge,
  EvidenceSnippet,
  ForecastCard,
  OpportunityCard,
  TrendCard,
  WeeklyBrief,
} from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DEMO_OPPORTUNITIES,
  DEMO_PROBLEMS,
  DEMO_TRENDS,
  filterOpportunities,
  filterProblems,
} from "@/lib/demo-data";
import {
  fetchObservations,
  fetchOperationsOverview,
  type CanonicalObservation,
  type OperationsOverview,
} from "@/lib/signal-api";
import type { IntelligenceFilters } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace-context";

export default function DashboardPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [filters, setFilters] = useState<IntelligenceFilters>({
    ...DEFAULT_FILTERS,
    industry:
      organization?.onboardingCompleted && organization.primaryIndustrySlug
        ? organization.primaryIndustrySlug
        : "all",
  });

  const [liveOverview, setLiveOverview] = useState<OperationsOverview | null>(null);
  const [liveObservations, setLiveObservations] = useState<CanonicalObservation[]>([]);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchOperationsOverview(tenantId, userId),
      fetchObservations(tenantId, { limit: "5" }, userId),
    ])
      .then(([ops, obs]) => {
        if (!active) return;
        setLiveOverview(ops);
        setLiveObservations(obs);
      })
      .catch(() => {
        // Backend offline: stay transparently on clearly labeled DEMO data
      });
    return () => {
      active = false;
    };
  }, [tenantId, userId]);

  const filteredProblems = useMemo(() => filterProblems(DEMO_PROBLEMS, filters), [filters]);
  const filteredOpportunities = useMemo(
    () => filterOpportunities(DEMO_OPPORTUNITIES, filters),
    [filters]
  );
  const filteredTrends = useMemo(
    () =>
      DEMO_TRENDS.filter(
        (t) => filters.industry === "all" || t.industrySlug === filters.industry
      ),
    [filters.industry]
  );

  const pulseMetrics = useMemo(() => {
    const demoIndependent = filteredProblems.reduce(
      (sum, p) => sum + p.independentObservationCount,
      0
    );
    const demoRaw = filteredProblems.reduce((sum, p) => sum + p.rawMentionCount, 0);
    const avgScore =
      filteredOpportunities.length > 0
        ? filteredOpportunities.reduce((sum, o) => sum + o.score.totalScore, 0) /
          filteredOpportunities.length
        : 0;
    return {
      tenantObservations: liveOverview?.metrics.total_observations ?? 0,
      tenantClusters: liveOverview?.metrics.active_clusters ?? 0,
      demoIndependent,
      demoDuplicatesFiltered: demoRaw - demoIndependent,
      avgScore,
      acceleratingCount: filteredTrends.filter((t) => t.stage === "accelerating").length,
    };
  }, [filteredProblems, filteredOpportunities, filteredTrends, liveOverview]);

  const momentumSeries = useMemo(() => {
    const periods = ["Jul 26", "Aug 26", "Sep 26", "Oct 26", "Nov 26"];
    return periods.map((period) => {
      let independent = 0;
      let raw = 0;
      for (const prob of filteredProblems) {
        const pt = prob.activitySeries.find((p) => p.period === period);
        if (pt) {
          independent += pt.independentObservations;
          raw += pt.rawMentions;
        }
      }
      return { period, independent, raw };
    });
  }, [filteredProblems]);

  return (
    <AppShell>
      <div className="space-y-8">
        {/* Briefing Header: What changed / Why care / What next */}
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
                Daily Intelligence Briefing
              </span>
              {pulseMetrics.tenantObservations > 0 ? (
                <span className="rounded border border-signal/35 bg-signal/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-signal">
                  {pulseMetrics.tenantObservations} Persisted Tenant Record(s)
                </span>
              ) : (
                <DemoDataBadge />
              )}
            </div>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Intelligence Overview
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              What changed, why it matters commercially, and what to validate next.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link href="/ingest">
              <Button variant="outline" size="sm">
                <Upload className="h-3.5 w-3.5" />
                Ingest CSV
              </Button>
            </Link>
            <Link href="/assistant">
              <Button variant="outline" size="sm">
                <MessageSquareText className="h-3.5 w-3.5" />
                Ask Cuepoint
              </Button>
            </Link>
            <Link href="/evidence">
              <Button size="sm">
                Evidence Explorer
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </div>
        </div>

        <FilterBar filters={filters} onChange={setFilters} />

        {/* Intelligence Pulse */}
        <section aria-label="Intelligence Pulse" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                Persisted Tenant Evidence
              </span>
              <CardTitle className="font-mono text-3xl font-semibold tabular-nums text-primary">
                {pulseMetrics.tenantObservations}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {pulseMetrics.tenantClusters} semantic cluster(s) generated ·{" "}
              <Link href="/evidence" className="text-primary hover:underline">
                Inspect
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                  Demo Independent Signals
                </span>
                <DemoDataBadge label="DEMO" />
              </div>
              <CardTitle className="font-mono text-3xl font-semibold tabular-nums">
                {pulseMetrics.demoIndependent}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {pulseMetrics.demoDuplicatesFiltered} exact duplicates excluded before scoring
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                Accelerating Signals
              </span>
              <CardTitle className="font-mono text-3xl font-semibold tabular-nums text-signal">
                {pulseMetrics.acceleratingCount}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Separated into attention, interest &amp; purchase intention
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                Mean Opportunity Score
              </span>
              <CardTitle className="font-mono text-3xl font-semibold tabular-nums">
                {pulseMetrics.avgScore.toFixed(1)}
                <span className="ml-1 text-xs font-normal text-evidence">/ 100</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Across {filteredOpportunities.length} explainable product concepts
            </CardContent>
          </Card>
        </section>

        {/* Priority Signals (3–5 cards) */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display text-xl font-semibold tracking-tight">
                What Changed · Priority Signals
              </h2>
              <p className="text-xs text-muted-foreground">
                Longitudinal trajectories distinguishing accelerating demand from oversaturation.
              </p>
            </div>
            <Link href="/demand" className="text-xs font-medium text-primary hover:underline">
              All trends →
            </Link>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {filteredTrends.slice(0, 4).map((trend) => (
              <TrendCard key={trend.id} trend={trend} />
            ))}
          </div>
        </section>

        {/* Momentum Map + Live/Demo Evidence Feed */}
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <div>
                  <CardTitle>Momentum Map · Independent vs. Raw Volume</CardTitle>
                  <CardDescription>
                    Tracks monthly complaint recurrence after exact-duplicate stripping.
                  </CardDescription>
                </div>
                <DemoDataBadge label="DEMO SERIES" />
              </div>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={momentumSeries}
                  margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} stroke="hsl(var(--evidence))" />
                  <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--evidence))" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "hsl(var(--card))",
                      borderColor: "hsl(var(--border))",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="raw"
                    name="Raw Mentions"
                    stroke="hsl(var(--evidence))"
                    fill="hsl(var(--elevated))"
                    fillOpacity={0.7}
                  />
                  <Area
                    type="monotone"
                    dataKey="independent"
                    name="Deduplicated Observations"
                    stroke="hsl(var(--signal))"
                    fill="hsl(var(--signal))"
                    fillOpacity={0.18}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <div className="space-y-3 lg:col-span-5">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold">Evidence Feed</h2>
              <Link href="/evidence" className="text-xs font-medium text-primary hover:underline">
                Full ledger →
              </Link>
            </div>
            {liveObservations.length > 0 ? (
              liveObservations.slice(0, 3).map((obs) => (
                <EvidenceSnippet
                  key={obs.id}
                  excerpt={obs.normalized_content}
                  sourceName={obs.source_name}
                  sourceType={obs.source_type}
                  timestamp={obs.published_at || obs.collected_at}
                  geography={obs.geography}
                  originalUrl={obs.original_url}
                  recordStatus={obs.record_status}
                />
              ))
            ) : (
              filteredProblems.slice(0, 2).flatMap((p) => p.supportingObservations.slice(0, 1)).map((ev) => (
                <EvidenceSnippet
                  key={ev.id}
                  excerpt={ev.excerpt}
                  sourceName={ev.sourceLabel}
                  sourceType={ev.sourceChannel}
                  timestamp={ev.observedAt}
                  geography={ev.geography}
                  recordStatus="DEMO"
                />
              ))
            )}
          </div>
        </div>

        {/* Consumer Tensions & Opportunity Radar */}
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-6">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl font-semibold">
                Why Care · Consumer Tensions
              </h2>
              <Link href="/problems" className="text-xs font-medium text-primary hover:underline">
                All insights ({filteredProblems.length}) →
              </Link>
            </div>
            <div className="space-y-3">
              {filteredProblems.slice(0, 3).map((problem) => (
                <ConsumerInsightCard key={problem.id} problem={problem} />
              ))}
            </div>
          </div>

          <div className="space-y-4 lg:col-span-6">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl font-semibold">
                What Next · Opportunity Radar
              </h2>
              <Link
                href="/opportunities"
                className="text-xs font-medium text-primary hover:underline"
              >
                Open radar ({filteredOpportunities.length}) →
              </Link>
            </div>
            <div className="space-y-3">
              {filteredOpportunities.slice(0, 3).map((opp) => (
                <OpportunityCard key={opp.id} opportunity={opp} />
              ))}
            </div>
          </div>
        </div>

        {/* Forecast Ledger & Weekly Brief Placeholders */}
        <div className="grid gap-6 lg:grid-cols-2">
          <ForecastCard />
          <WeeklyBrief />
        </div>
      </div>
    </AppShell>
  );
}
