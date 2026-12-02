"use client";

import React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowLeft, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import {
  ConfidencePill,
  DataCoverageNotice,
  DemoDataBadge,
  EvidenceSnippet,
  MomentumBadge,
  TrendScoreBreakdown,
} from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_PROBLEMS, DEMO_TRENDS } from "@/lib/demo-data";

export default function TrendDetailPage() {
  const params = useParams<{ id: string }>();
  const trend = DEMO_TRENDS.find((t) => t.id === params.id);

  if (!trend) {
    return (
      <AppShell>
        <div className="space-y-4 py-12 text-center">
          <h1 className="font-display text-2xl font-semibold">Trend dossier not found</h1>
          <Link href="/demand">
            <Button variant="outline">Back to Emerging Trends</Button>
          </Link>
        </div>
      </AppShell>
    );
  }

  const relatedProblems = DEMO_PROBLEMS.filter((p) => p.industrySlug === trend.industrySlug);
  const supportingObs = relatedProblems.flatMap((p) => p.supportingObservations).slice(0, 4);

  const breakdown = [
    {
      label: "Momentum",
      value: Math.min(100, Math.max(15, Math.round(50 + trend.momentumPct * 0.7))),
      note: `Measured directional slope (${trend.momentumPct > 0 ? `+${trend.momentumPct}%` : `${trend.momentumPct}%`}) over 5-month window.`,
      tone: trend.momentumPct >= 0 ? ("signal" as const) : ("warning" as const),
    },
    {
      label: "Acceleration",
      value: trend.stage === "accelerating" ? 86 : trend.stage === "consistent" ? 64 : 28,
      note: "Rate of change in purchase-intention tier relative to prior 60 days.",
      tone: "default" as const,
    },
    {
      label: "Persistence",
      value: trend.stage === "consistent" ? 84 : trend.stage === "accelerating" ? 78 : 42,
      note: "Multi-month continuity across non-seasonal time buckets.",
      tone: "default" as const,
    },
    {
      label: "Source Diversity",
      value: 74,
      note: "Span across Reddit, YouTube, and CSV review samples in demo corpus.",
      tone: "default" as const,
    },
    {
      label: "Commercial Relevance",
      value: trend.highestEvidenceTier === "purchase_intention" ? 85 : 62,
      note: `Highest evidence tier reached: ${trend.highestEvidenceTier.replace(/_/g, " ")}.`,
      tone: "signal" as const,
    },
    {
      label: "Saturation Risk",
      value: trend.stage === "potentially_oversaturated" ? 88 : 34,
      note: "Higher score indicates aesthetic fatigue or heavy incumbent discounting.",
      tone: "warning" as const,
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <Link
          href="/demand"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Emerging Trends
        </Link>

        {/* Editorial Header */}
        <header className="space-y-3 border-b border-border pb-6">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded border border-border bg-elevated px-2 py-0.5 font-mono text-[11px] uppercase">
              {trend.industryName} · {trend.categoryName}
            </span>
            <span className="font-mono text-xs text-evidence">{trend.geography}</span>
            <MomentumBadge momentumPct={trend.momentumPct} stage={trend.stage} />
            <ConfidencePill confidence={trend.confidence} />
            <DemoDataBadge />
          </div>
          <h1 className="font-display text-3xl font-semibold tracking-tight sm:text-4xl">
            {trend.title}
          </h1>
          <p className="max-w-3xl text-base leading-relaxed text-muted-foreground">
            {trend.summary}
          </p>
        </header>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Trajectory Chart */}
          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle>Attention vs. Interest vs. Purchase Intention</CardTitle>
              <CardDescription>
                Cuepoint never treats viral social attention as equivalent to purchase demand.
              </CardDescription>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={trend.historicalSeries}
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
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <Line
                    type="monotone"
                    dataKey="attention"
                    name="Attention"
                    stroke="hsl(var(--evidence))"
                    strokeDasharray="4 4"
                    strokeWidth={1.5}
                  />
                  <Line
                    type="monotone"
                    dataKey="interest"
                    name="Interest"
                    stroke="hsl(var(--warning))"
                    strokeWidth={2}
                  />
                  <Line
                    type="monotone"
                    dataKey="purchaseIntention"
                    name="Purchase Intention"
                    stroke="hsl(var(--signal))"
                    strokeWidth={2.5}
                  />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Trend Score Breakdown */}
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle>Signal Dimension Breakdown</CardTitle>
              <CardDescription>
                Transparent scoring across momentum, persistence, diversity, and saturation.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <TrendScoreBreakdown metrics={breakdown} />
            </CardContent>
          </Card>
        </div>

        {/* Evidence Section */}
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-xl font-semibold">Supporting Observations</h2>
              <p className="text-xs text-muted-foreground">
                Original source types, timestamps, and geographic context backing this trend.
              </p>
            </div>
            <DemoDataBadge label="DEMO OBSERVATIONS" />
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            {supportingObs.map((obs) => (
              <EvidenceSnippet
                key={obs.id}
                excerpt={obs.excerpt}
                sourceName={obs.sourceLabel}
                sourceType={obs.sourceChannel}
                timestamp={obs.observedAt}
                geography={obs.geography}
                originalUrl={obs.sourceUrl}
                recordStatus="DEMO"
              />
            ))}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <DataCoverageNotice
              title="Explanation of Confidence"
              isDemo={true}
              message={`Assigned '${trend.confidence}' confidence based on multi-month recurrence consistency, presence of explicit '${trend.highestEvidenceTier.replace(/_/g, " ")}' phrasing, and representation across multiple sample channels.`}
            />
            <div className="rounded-lg border border-warning/35 bg-warning/5 p-4 text-xs">
              <div className="flex items-center gap-1.5 font-mono text-[11px] font-semibold uppercase text-warning">
                <ShieldAlert className="h-3.5 w-3.5" />
                Limitations &amp; Uncertainty
              </div>
              <p className="mt-1.5 leading-relaxed text-muted-foreground">
                This trend currently relies on the clearly labeled Demonstration Dataset. No
                verified point-of-sale purchase volume is claimed. Ingest live CSV or permitted
                connector streams before allocating manufacturing budgets.
              </p>
            </div>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
