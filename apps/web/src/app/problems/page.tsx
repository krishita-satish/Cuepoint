"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, Bookmark, BookmarkCheck, Check, Filter, Sparkles, X } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { DEFAULT_FILTERS, FilterBar } from "@/components/filter-bar";
import { ConfidencePill, DemoDataBadge, RecordStatusBadge } from "@/components/cuepoint";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DEMO_PROBLEMS, filterProblems } from "@/lib/demo-data";
import {
  archiveClassification,
  fetchClassifications,
  reviewClassification,
  runClassifications,
  type ProblemClassificationRecord,
} from "@/lib/phase3-api";
import { ApiError } from "@/lib/signal-api";
import type { IntelligenceFilters } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace-context";

export default function ProblemsExplorerPage() {
  const { organization, user, savedProblemIds, toggleSavedProblem } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [filters, setFilters] = useState<IntelligenceFilters>(DEFAULT_FILTERS);
  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [sortBy, setSortBy] = useState<"observations" | "recent" | "severity">("observations");

  // Phase 3 live problem classifications + human review
  const [liveClassifications, setLiveClassifications] = useState<ProblemClassificationRecord[]>([]);
  const [runningCls, setRunningCls] = useState(false);
  const [clsNotice, setClsNotice] = useState<string | null>(null);
  const [clsError, setClsError] = useState<string | null>(null);

  const loadClassifications = useCallback(async () => {
    try {
      const items = await fetchClassifications(tenantId, "all", userId);
      setLiveClassifications(items);
      setClsError(null);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403 || err.status === 503)) {
        setClsError(err.message);
      }
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void loadClassifications();
  }, [loadClassifications]);

  const handleRunClassification = async () => {
    setRunningCls(true);
    setClsNotice(null);
    try {
      const res = await runClassifications(tenantId, userId);
      setClsNotice(
        `Problem classification completed (${res.job_id}): extracted ${res.classifications_created} reviewable problem(s).`
      );
      await loadClassifications();
    } catch (err) {
      setClsNotice(err instanceof Error ? err.message : "Classification failed.");
    } finally {
      setRunningCls(false);
    }
  };

  const handleReviewAction = async (
    id: string,
    action: "accepted" | "rejected" | "insufficient_evidence"
  ) => {
    try {
      await reviewClassification(tenantId, id, { action }, userId);
      setClsError(null);
      await loadClassifications();
    } catch (err) {
      setClsError(err instanceof Error ? err.message : "Review update failed.");
    }
  };

  const handleArchiveClassification = async (id: string) => {
    try {
      await archiveClassification(tenantId, id, userId);
      setClsNotice("Problem classification archived safely (audit history preserved).");
      setClsError(null);
      await loadClassifications();
    } catch (err) {
      setClsError(err instanceof Error ? err.message : "Archive failed.");
    }
  };

  const filtered = useMemo(() => {
    const base = filterProblems(DEMO_PROBLEMS, filters).filter(
      (p) => severityFilter === "all" || p.severity === severityFilter
    );
    const sevRank: Record<string, number> = { critical: 4, high: 3, moderate: 2, low: 1 };
    return [...base].sort((a, b) => {
      if (sortBy === "recent") return b.recentActivity30d - a.recentActivity30d;
      if (sortBy === "severity") return sevRank[b.severity] - sevRank[a.severity];
      return b.independentObservationCount - a.independentObservationCount;
    });
  }, [filters, severityFilter, sortBy]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Consumer Problem Intelligence &amp; Human Review
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Consumer Problem Explorer
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Extract structured consumer problems, workarounds, unmet needs, and explicit purchase
              intent from your ingested evidence—with auditable human review.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" onClick={handleRunClassification} disabled={runningCls}>
              <Sparkles className="h-3.5 w-3.5" />
              {runningCls ? "Classifying..." : "Run Problem Classification"}
            </Button>
            <Link href="/ingest">
              <Button variant="outline" size="sm">
                Import Feedback CSV
              </Button>
            </Link>
          </div>
        </div>

        {clsError && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-xs text-destructive">
            {clsError}
          </div>
        )}

        {clsNotice && (
          <div className="rounded-lg border border-primary/30 bg-primary/5 px-4 py-3 text-xs text-foreground">
            {clsNotice}
          </div>
        )}

        {/* Live Tenant Classifications (Phase 3) */}
        {liveClassifications.length > 0 && (
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl font-semibold">
                Tenant Problem Classifications ({liveClassifications.length})
              </h2>
              <RecordStatusBadge status="ANALYZED" />
            </div>

            <div className="space-y-3">
              {liveClassifications.map((cls) => (
                <Card key={cls.id}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <RecordStatusBadge status="ANALYZED" />
                        <Badge variant="outline">{cls.product_category}</Badge>
                        <Badge variant={cls.severity === "critical" ? "critical" : "high"}>
                          Severity: {cls.severity}
                        </Badge>
                        <ConfidencePill
                          confidence={
                            cls.confidence_label === "unsupported" ? "low" : cls.confidence_label
                          }
                        />
                        <span className="rounded bg-elevated px-2 py-0.5 font-mono text-[10px] uppercase">
                          Review: {cls.review_status.replace(/_/g, " ")}
                        </span>
                      </div>
                      <span className="font-mono text-xs text-primary font-semibold tabular-nums">
                        Relevance: {cls.commercial_relevance}/100 · {cls.frequency_count} obs
                      </span>
                    </div>
                    <CardTitle className="pt-1 font-display text-lg">
                      {cls.classification_label}
                    </CardTitle>
                    <CardDescription>{cls.consumer_problem}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <div className="grid gap-3 md:grid-cols-3">
                      <div className="rounded bg-elevated/60 p-2.5">
                        <div className="font-mono text-[10px] uppercase text-evidence">Unmet Need</div>
                        <p className="mt-1 text-foreground">{cls.unmet_need}</p>
                      </div>
                      <div className="rounded bg-elevated/60 p-2.5">
                        <div className="font-mono text-[10px] uppercase text-evidence">
                          Existing Workaround
                        </div>
                        <p className="mt-1 text-foreground">{cls.existing_workaround}</p>
                      </div>
                      <div className="rounded bg-elevated/60 p-2.5">
                        <div className="font-mono text-[10px] uppercase text-evidence">
                          Segment &amp; Purchase Intent
                        </div>
                        <p className="mt-1 text-foreground">
                          {cls.customer_segment} ·{" "}
                          {cls.explicit_purchase_intent
                            ? "Explicit switching/buying intent evidenced"
                            : "No explicit purchase intent evidenced"}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
                      <span className="font-mono text-[10px] text-evidence">
                        Model: {cls.model_provider}/{cls.model_name} v{cls.model_version} ·{" "}
                        {cls.supporting_observation_ids.length} linked observation(s)
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => void handleReviewAction(cls.id, "accepted")}
                        >
                          <Check className="h-3.5 w-3.5 text-signal" />
                          Accept
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => void handleReviewAction(cls.id, "insufficient_evidence")}
                        >
                          Mark Insufficient
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => void handleReviewAction(cls.id, "rejected")}
                        >
                          <X className="h-3.5 w-3.5 text-destructive" />
                          Reject
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => void handleArchiveClassification(cls.id)}
                        >
                          Archive
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>
        )}

        {/* Preserved Phase 1 Demo Explorer */}
        <div className="flex items-center justify-between border-t border-border pt-4">
          <h2 className="font-display text-lg font-semibold">Reference Demo Problem Corpus</h2>
          <DemoDataBadge />
        </div>

        <FilterBar filters={filters} onChange={setFilters} showStatusFilter={false} />

        <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex items-center gap-1 text-muted-foreground">
              <Filter className="h-3.5 w-3.5" /> Severity:
            </span>
            {["all", "critical", "high", "moderate"].map((sev) => (
              <button
                key={sev}
                type="button"
                onClick={() => setSeverityFilter(sev)}
                className={`rounded border px-2.5 py-1 capitalize transition-colors ${
                  severityFilter === sev
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card text-muted-foreground hover:text-foreground"
                }`}
              >
                {sev === "all" ? "All severities" : sev}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2">
            <span className="text-muted-foreground">Sort by:</span>
            <select
              aria-label="Sort consumer problems"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "observations" | "recent" | "severity")}
              className="h-8 rounded-md border border-input bg-background px-2 text-xs"
            >
              <option value="observations">Independent Observations</option>
              <option value="recent">30-Day Momentum</option>
              <option value="severity">Severity Level</option>
            </select>
          </div>
        </div>

        <div className="space-y-4">
          {filtered.map((problem) => {
            const isSaved = savedProblemIds.includes(problem.id);
            const dupFiltered = problem.rawMentionCount - problem.independentObservationCount;
            return (
              <Card key={problem.id} className="transition-colors hover:border-primary/35">
                <CardContent className="p-5">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="max-w-3xl space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="outline">{problem.industryName}</Badge>
                        <Badge variant="secondary">{problem.categoryName}</Badge>
                        <Badge variant={problem.severity === "critical" ? "critical" : "high"}>
                          Severity: {problem.severity}
                        </Badge>
                        <DemoDataBadge label="DEMO" />
                      </div>
                      <Link href={`/problems/${problem.id}`} className="group block">
                        <h3 className="font-display text-lg font-semibold leading-snug group-hover:text-primary">
                          {problem.title}
                        </h3>
                      </Link>
                      <p className="text-sm leading-relaxed text-muted-foreground">
                        {problem.explanation}
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-2">
                      <div className="rounded-md border border-border bg-elevated px-3.5 py-2 text-right font-mono">
                        <div className="text-xl font-semibold tabular-nums">
                          {problem.independentObservationCount}
                        </div>
                        <div className="text-[10px] uppercase text-evidence">Independent Obs</div>
                        <div className="text-[10px] text-evidence">
                          {problem.rawMentionCount} raw ({dupFiltered} dups)
                        </div>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => toggleSavedProblem(problem.id)}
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
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3 text-xs text-muted-foreground">
                    <span>
                      {problem.geographicContext.join(", ")} · First observed{" "}
                      {problem.firstObservedAt}
                    </span>
                    <Link
                      href={`/problems/${problem.id}`}
                      className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                    >
                      Inspect evidence <ArrowRight className="h-3.5 w-3.5" />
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
