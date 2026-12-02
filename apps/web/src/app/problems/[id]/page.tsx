"use client";

import React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowLeft, ArrowRight, Bookmark, BookmarkCheck, Quote } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_OPPORTUNITIES, DEMO_PROBLEMS } from "@/lib/demo-data";
import { useWorkspace } from "@/lib/workspace-context";

export default function ProblemDetailPage() {
  const params = useParams<{ id: string }>();
  const { savedProblemIds, toggleSavedProblem } = useWorkspace();

  const problem = DEMO_PROBLEMS.find((p) => p.id === params.id || p.slug === params.id);

  if (!problem) {
    return (
      <AppShell>
        <div className="space-y-4 py-12 text-center">
          <h1 className="font-serif text-2xl">Consumer problem record not found</h1>
          <Link href="/problems">
            <Button variant="outline">Back to Problem Explorer</Button>
          </Link>
        </div>
      </AppShell>
    );
  }

  const isSaved = savedProblemIds.includes(problem.id);
  const linkedOpportunities = DEMO_OPPORTUNITIES.filter((o) =>
    problem.linkedOpportunityIds.includes(o.id)
  );
  const duplicatesFiltered = problem.rawMentionCount - problem.independentObservationCount;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/problems"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Consumer Problem Explorer
          </Link>
          <Button variant="outline" size="sm" onClick={() => toggleSavedProblem(problem.id)}>
            {isSaved ? (
              <>
                <BookmarkCheck className="h-3.5 w-3.5 text-primary" /> Saved to Research
              </>
            ) : (
              <>
                <Bookmark className="h-3.5 w-3.5" /> Save Problem
              </>
            )}
          </Button>
        </div>

        {/* Title & Provenance */}
        <div className="space-y-3 border-b border-border pb-6">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">{problem.industryName}</Badge>
            <Badge variant="secondary">{problem.categoryName}</Badge>
            <Badge
              variant={
                problem.severity === "critical"
                  ? "critical"
                  : problem.severity === "high"
                    ? "high"
                    : "moderate"
              }
            >
              Severity: {problem.severity}
            </Badge>
            <Badge variant="muted">Confidence: {problem.confidence}</Badge>
            <Badge variant="demo">Demonstration Record — Not Live Verified</Badge>
          </div>
          <h1 className="font-serif text-3xl font-medium leading-tight tracking-tight">
            {problem.title}
          </h1>
          <p className="max-w-4xl text-sm leading-relaxed text-muted-foreground">
            {problem.explanation}
          </p>
        </div>

        {/* 14-Field Structured Metadata Strip */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase text-muted-foreground">
                Independent Observations
              </span>
              <CardTitle className="font-mono text-2xl tabular-nums">
                {problem.independentObservationCount}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              From {problem.rawMentionCount} raw mentions ({duplicatesFiltered} duplicates filtered)
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase text-muted-foreground">
                Recent Activity (30d)
              </span>
              <CardTitle className="font-mono text-2xl tabular-nums">
                +{problem.recentActivity30d}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              First observed {problem.firstObservedAt} · Latest {problem.lastObservedAt}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase text-muted-foreground">
                Sentiment &amp; Recurrence
              </span>
              <CardTitle className="text-base capitalize">
                {problem.sentiment.replace("_", " ")}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">{problem.recurrence}</CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase text-muted-foreground">
                Geographic Context
              </span>
              <CardTitle className="text-base">{problem.geographicContext.join(", ")}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Segments: {problem.consumerSegments.join(" · ")}
            </CardContent>
          </Card>
        </div>

        {/* Chart + Linked Opportunities */}
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle>Historical Recurrence Progression</CardTitle>
              <CardDescription>
                Monthly deduplicated observations compared against total raw discussion mentions.
              </CardDescription>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={problem.activitySeries}
                  margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                  <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "hsl(var(--card))",
                      borderColor: "hsl(var(--border))",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="rawMentions"
                    name="Raw Mentions"
                    stroke="hsl(var(--muted-foreground))"
                    fill="hsl(var(--muted))"
                    fillOpacity={0.5}
                  />
                  <Area
                    type="monotone"
                    dataKey="independentObservations"
                    name="Independent Observations"
                    stroke="hsl(var(--primary))"
                    fill="hsl(var(--primary))"
                    fillOpacity={0.2}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle>Linked Product Opportunities</CardTitle>
              <CardDescription>
                Commercial concepts derived directly from this recurring consumer problem.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {linkedOpportunities.map((opp) => (
                <Link
                  key={opp.id}
                  href={`/opportunities/${opp.id}`}
                  className="block rounded-md border border-border p-4 transition-colors hover:border-primary/40"
                >
                  <div className="flex items-start justify-between gap-3">
                    <h4 className="text-sm font-semibold leading-snug">{opp.title}</h4>
                    <span className="shrink-0 rounded bg-primary/10 px-2 py-0.5 font-mono text-xs font-semibold text-primary">
                      {opp.score.totalScore.toFixed(1)}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-muted-foreground">{opp.identifiedMarketGap}</p>
                  <div className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-primary">
                    Inspect opportunity dossier <ArrowRight className="h-3.5 w-3.5" />
                  </div>
                </Link>
              ))}

              <div className="rounded-md border border-border bg-secondary/40 p-3 text-xs text-muted-foreground">
                <strong className="text-foreground">Source Channels Represented:</strong>{" "}
                {problem.sourceChannels.join(" · ")}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Supporting Observations / Evidence Ledger */}
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>Supporting Consumer Observations (Traceable Evidence)</CardTitle>
                <CardDescription>
                  Canonical deduplicated sample excerpts with source provenance, geography, date,
                  and demand-tier classification.
                </CardDescription>
              </div>
              <Badge variant="demo">Demo Sample Excerpts</Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {problem.supportingObservations.map((obs) => (
              <div key={obs.id} className="rounded-md border border-border bg-background/60 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">{obs.sourceChannel}</Badge>
                    <span className="font-mono text-[11px] text-muted-foreground">
                      {obs.sourceLabel}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 font-mono text-[11px] text-muted-foreground">
                    <span>{obs.geography}</span>
                    <span>·</span>
                    <span>{obs.observedAt}</span>
                    <Badge variant="secondary" className="uppercase text-[10px]">
                      {obs.demandTier.replace("_", " ")}
                    </Badge>
                  </div>
                </div>
                <blockquote className="mt-2.5 flex items-start gap-2.5 text-sm leading-relaxed text-foreground">
                  <Quote className="mt-1 h-4 w-4 shrink-0 text-muted-foreground" />
                  <span>&ldquo;{obs.excerpt}&rdquo;</span>
                </blockquote>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
