"use client";

import React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  CheckCircle2,
  FlaskConical,
  Quote,
  ShieldAlert,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ScoreBreakdown } from "@/components/score-breakdown";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_OPPORTUNITIES, DEMO_PROBLEMS } from "@/lib/demo-data";
import { useWorkspace } from "@/lib/workspace-context";

export default function OpportunityDetailPage() {
  const params = useParams<{ id: string }>();
  const { savedOpportunityIds, toggleSavedOpportunity } = useWorkspace();

  const opp = DEMO_OPPORTUNITIES.find((o) => o.id === params.id || o.slug === params.id);

  if (!opp) {
    return (
      <AppShell>
        <div className="space-y-4 py-12 text-center">
          <h1 className="font-serif text-2xl">Product opportunity not found</h1>
          <Link href="/opportunities">
            <Button variant="outline">Return to Opportunity Radar</Button>
          </Link>
        </div>
      </AppShell>
    );
  }

  const isSaved = savedOpportunityIds.includes(opp.id);
  const linkedProblem = DEMO_PROBLEMS.find((p) => p.id === opp.primaryProblemId);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/opportunities"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Opportunity Radar
          </Link>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => toggleSavedOpportunity(opp.id)}>
              {isSaved ? (
                <>
                  <BookmarkCheck className="h-3.5 w-3.5 text-primary" /> Saved
                </>
              ) : (
                <>
                  <Bookmark className="h-3.5 w-3.5" /> Save Opportunity
                </>
              )}
            </Button>
            <Link href={`/validation/${encodeURIComponent(opp.id)}`}>
              <Button size="sm">
                <FlaskConical className="h-3.5 w-3.5" />
                Open in Validation Lab
              </Button>
            </Link>
          </div>
        </div>

        {/* Header */}
        <div className="space-y-3 border-b border-border pb-6">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">{opp.industryName}</Badge>
            <Badge variant="secondary">{opp.categoryName}</Badge>
            <Badge variant="muted" className="capitalize">
              Status: {opp.status.replace("_", " ")}
            </Badge>
            <Badge variant="demo">Demonstration Opportunity — Untested Commercial Hypothesis</Badge>
          </div>
          <h1 className="font-serif text-3xl font-medium leading-tight tracking-tight">
            {opp.title}
          </h1>
          <p className="text-sm text-muted-foreground">
            Geography: <strong className="text-foreground">{opp.geography}</strong> · Primary
            Segment: <strong className="text-foreground">{opp.consumerSegment}</strong>
          </p>
        </div>

        {/* Main 2-Column Dossier */}
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left 7 cols: Full 13-Section Opportunity Brief */}
          <div className="space-y-6 lg:col-span-7">
            <Card>
              <CardHeader>
                <CardTitle>Problem Solved &amp; Market Gap</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-sm leading-relaxed">
                <div>
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Consumer Problem Being Solved
                  </div>
                  <p className="mt-1 text-foreground">{opp.consumerProblemSolved}</p>
                  {linkedProblem && (
                    <Link
                      href={`/problems/${linkedProblem.id}`}
                      className="mt-1.5 inline-block text-xs font-medium text-primary hover:underline"
                    >
                      View root problem dossier ({linkedProblem.independentObservationCount}{" "}
                      independent demo observations) →
                    </Link>
                  )}
                </div>

                <div className="border-t border-border pt-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Target Customer
                  </div>
                  <p className="mt-1 text-muted-foreground">{opp.targetCustomer}</p>
                </div>

                <div className="border-t border-border pt-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Evidence of Demand
                  </div>
                  <p className="mt-1 text-muted-foreground">{opp.evidenceOfDemand}</p>
                </div>

                <div className="border-t border-border pt-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Existing Competing Solutions
                  </div>
                  <p className="mt-1 text-muted-foreground">{opp.existingCompetingSolutions}</p>
                </div>

                <div className="border-t border-border pt-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Identified Market Gap
                  </div>
                  <p className="mt-1 font-medium text-foreground">{opp.identifiedMarketGap}</p>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Proposed Product Concept &amp; Commercial Positioning</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-sm leading-relaxed">
                <div>
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Proposed Product Concept
                  </div>
                  <p className="mt-1 text-foreground">{opp.proposedProductConcept}</p>
                </div>

                <div className="border-t border-border pt-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Potential Differentiators
                  </div>
                  <ul className="mt-2 space-y-1.5">
                    {opp.potentialDifferentiators.map((diff) => (
                      <li key={diff} className="flex items-start gap-2 text-muted-foreground">
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                        <span>{diff}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="border-t border-border pt-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Possible Price Positioning (Hypothesis Only)
                  </div>
                  <p className="mt-1 text-foreground">{opp.possiblePricePositioning}</p>
                </div>

                <div className="border-t border-border pt-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                    Commercial &amp; Execution Risks
                  </div>
                  <ul className="mt-2 space-y-1.5">
                    {opp.commercialRisks.map((risk) => (
                      <li key={risk} className="flex items-start gap-2 text-muted-foreground">
                        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                        <span>{risk}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-md border border-primary/25 bg-primary/5 p-4">
                  <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-primary">
                    Recommended Validation Experiment
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-foreground">
                    {opp.recommendedValidationExperiment}
                  </p>
                </div>
              </CardContent>
            </Card>

            {/* Supporting Complaints */}
            <Card>
              <CardHeader>
                <CardTitle>Supporting Consumer Complaints &amp; Source References</CardTitle>
                <CardDescription>
                  Every commercial recommendation links directly back to deduplicated consumer
                  evidence.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {opp.supportingComplaints.map((ev) => (
                  <div key={ev.id} className="rounded-md border border-border p-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-mono text-[11px] font-medium">{ev.sourceLabel}</span>
                      <span className="font-mono text-[11px] text-muted-foreground">
                        {ev.geography} · {ev.observedAt}
                      </span>
                    </div>
                    <blockquote className="mt-2 flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
                      <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      <span>&ldquo;{ev.excerpt}&rdquo;</span>
                    </blockquote>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          {/* Right 5 cols: Explainable Score + Explicit Assumptions */}
          <div className="space-y-6 lg:col-span-5">
            <Card>
              <CardHeader>
                <CardTitle>Transparent Opportunity Score</CardTitle>
                <CardDescription>
                  All 7 dimensions and weights are exposed. No black-box AI confidence claims.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ScoreBreakdown score={opp.score} />
              </CardContent>
            </Card>

            <Card className="border-amber-500/35 bg-amber-500/5">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ShieldAlert className="h-4 w-4 text-amber-700 dark:text-amber-400" />
                  <CardTitle className="text-sm">Explicit Assumptions &amp; Limitations</CardTitle>
                </div>
                <CardDescription>
                  Meridian does not fabricate market sizes (TAM/SAM), revenue projections, or
                  untested willingness-to-pay figures.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2 text-xs leading-relaxed text-foreground/90">
                  {opp.explicitAssumptions.map((item) => (
                    <li key={item} className="flex items-start gap-2">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-600" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
