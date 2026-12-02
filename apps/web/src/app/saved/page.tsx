"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, Bookmark, Trash2 } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_OPPORTUNITIES, DEMO_PROBLEMS } from "@/lib/demo-data";
import { useWorkspace } from "@/lib/workspace-context";

export default function SavedResearchPage() {
  const {
    savedOpportunityIds,
    savedProblemIds,
    toggleSavedOpportunity,
    toggleSavedProblem,
  } = useWorkspace();

  const savedOpps = DEMO_OPPORTUNITIES.filter((o) => savedOpportunityIds.includes(o.id));
  const savedProbs = DEMO_PROBLEMS.filter((p) => savedProblemIds.includes(p.id));

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
            Workspace Bookmarks
          </span>
          <h1 className="mt-1 font-serif text-3xl font-medium tracking-tight">Saved Research</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Shortlisted consumer problems and high-potential opportunities queued for product review
            or validation testing.
          </p>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Bookmark className="h-4 w-4 text-primary" />
                Saved Product Opportunities ({savedOpps.length})
              </CardTitle>
              <CardDescription>Prioritized concepts from Opportunity Radar</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {savedOpps.length === 0 ? (
                <div className="py-6 text-center text-xs text-muted-foreground">
                  No opportunities saved yet.{" "}
                  <Link href="/opportunities" className="text-primary underline">
                    Browse Opportunity Radar
                  </Link>
                </div>
              ) : (
                savedOpps.map((opp) => (
                  <div
                    key={opp.id}
                    className="flex items-start justify-between gap-3 rounded-md border border-border p-3.5"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <Badge variant="outline">{opp.industryName}</Badge>
                        <span className="font-mono text-xs font-semibold text-primary">
                          Score {opp.score.totalScore.toFixed(1)}
                        </span>
                      </div>
                      <Link
                        href={`/opportunities/${opp.id}`}
                        className="block text-sm font-medium hover:text-primary"
                      >
                        {opp.title}
                      </Link>
                      <Link
                        href={`/opportunities/${opp.id}`}
                        className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
                      >
                        Open dossier <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Remove saved opportunity"
                      onClick={() => toggleSavedOpportunity(opp.id)}
                    >
                      <Trash2 className="h-4 w-4 text-muted-foreground" />
                    </Button>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Bookmark className="h-4 w-4 text-primary" />
                Saved Consumer Problems ({savedProbs.length})
              </CardTitle>
              <CardDescription>Recurring consumer pain points tracked by your team</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {savedProbs.length === 0 ? (
                <div className="py-6 text-center text-xs text-muted-foreground">
                  No consumer problems saved yet.{" "}
                  <Link href="/problems" className="text-primary underline">
                    Browse Problem Explorer
                  </Link>
                </div>
              ) : (
                savedProbs.map((prob) => (
                  <div
                    key={prob.id}
                    className="flex items-start justify-between gap-3 rounded-md border border-border p-3.5"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <Badge variant="outline">{prob.categoryName}</Badge>
                        <span className="font-mono text-xs text-muted-foreground">
                          {prob.independentObservationCount} independent obs
                        </span>
                      </div>
                      <Link
                        href={`/problems/${prob.id}`}
                        className="block text-sm font-medium hover:text-primary"
                      >
                        {prob.title}
                      </Link>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Remove saved problem"
                      onClick={() => toggleSavedProblem(prob.id)}
                    >
                      <Trash2 className="h-4 w-4 text-muted-foreground" />
                    </Button>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
