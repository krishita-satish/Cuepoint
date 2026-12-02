"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowRight, Compass, Plus, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  createForecastApi,
  fetchForecastPerformance,
  fetchForecasts,
  type ForecastPerformanceSummary,
  type ForecastRecord,
} from "@/lib/phase3-api";
import { useWorkspace } from "@/lib/workspace-context";

export default function ForecastLedgerPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [forecasts, setForecasts] = useState<ForecastRecord[]>([]);
  const [perf, setPerf] = useState<ForecastPerformanceSummary | null>(null);
  const [statusFilter, setStatusFilter] = useState("all");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  // Create form state
  const [subjectTitle, setSubjectTitle] = useState("Humid-Climate SPF Complaint Volume");
  const [category, setCategory] = useState("Sunscreens & Daily SPF");
  const [modelName, setModelName] = useState<"exponential_smoothing" | "linear_trend" | "moving_average" | "seasonal_naive">("linear_trend");
  const [horizonDays, setHorizonDays] = useState("30");
  const [seriesInput, setSeriesInput] = useState("2026-07:12, 2026-08:16, 2026-09:21, 2026-10:25, 2026-11:31");
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [list, summary] = await Promise.all([
        fetchForecasts(tenantId, statusFilter, userId),
        fetchForecastPerformance(tenantId, userId),
      ]);
      setForecasts(list);
      setPerf(summary);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load Forecast Ledger from API.");
    } finally {
      setLoading(false);
    }
  }, [tenantId, statusFilter, userId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const parsedWindow = seriesInput
        .split(",")
        .map((chunk) => chunk.trim())
        .filter(Boolean)
        .map((chunk) => {
          const [period, val] = chunk.split(":").map((s) => s.trim());
          return { period: period || "period", value: Number(val) };
        })
        .filter((pt) => !Number.isNaN(pt.value));

      await createForecastApi(
        tenantId,
        {
          target_type: "observation_volume",
          subject_id: subjectTitle.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 48),
          subject_title: subjectTitle,
          product_category: category,
          historical_window: parsedWindow,
          horizon_days: Math.max(7, Number(horizonDays) || 30),
          model_name: modelName,
        },
        userId
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create immutable forecast.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Forecast Ledger · Immutable Predictions &amp; Outcome Accountability
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Forecast Ledger
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Every forecast is cryptographically snapshotted before its outcome is known and
              evaluated against observed actuals using MAE, RMSE, MASE, and directional accuracy.
            </p>
          </div>
          <select
            aria-label="Filter forecasts by evaluation status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-md border border-input bg-card px-3 text-xs font-medium"
          >
            <option value="all">All Statuses</option>
            <option value="PENDING_OUTCOME">Pending Outcome</option>
            <option value="EVALUATED">Evaluated</option>
            <option value="INSUFFICIENT_OUTCOME_DATA">Insufficient Outcome Data</option>
          </select>
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
            <div className="flex items-center gap-2 font-mono font-semibold uppercase">
              <AlertCircle className="h-4 w-4" />
              Forecast Error
            </div>
            <p className="mt-1 text-foreground">{error}</p>
          </div>
        )}

        {/* Model Performance & Honest Calibration Overview */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase text-evidence">Total Forecasts</span>
              <CardTitle className="font-mono text-2xl tabular-nums">
                {perf?.total_forecasts ?? 0}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {perf?.pending_outcome ?? 0} pending · {perf?.evaluated_count ?? 0} evaluated
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase text-evidence">Mean MAE / MASE</span>
              <CardTitle className="font-mono text-2xl tabular-nums">
                {perf?.mean_mae !== null && perf?.mean_mae !== undefined
                  ? `${perf.mean_mae} / ${perf.mean_mase ?? "—"}`
                  : "—"}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Scale-independent MASE avoids MAPE divide-by-zero distortion
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <span className="font-mono text-[10px] uppercase text-evidence">
                Directional Accuracy
              </span>
              <CardTitle className="font-mono text-2xl tabular-nums text-signal">
                {perf?.directional_accuracy_pct !== null && perf?.directional_accuracy_pct !== undefined
                  ? `${perf.directional_accuracy_pct}%`
                  : "—"}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Interval coverage:{" "}
              {perf?.interval_coverage_pct !== null && perf?.interval_coverage_pct !== undefined
                ? `${perf.interval_coverage_pct}%`
                : "Pending"}
            </CardContent>
          </Card>

          <Card className="border-warning/35 bg-warning/5">
            <CardHeader className="pb-2">
              <span className="flex items-center gap-1 font-mono text-[10px] uppercase text-warning">
                <ShieldAlert className="h-3.5 w-3.5" />
                Calibration Status
              </span>
              <CardTitle className="text-sm font-semibold">
                {perf?.calibration_status?.replace(/_/g, " ") || "NOT EVALUATED"}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-[11px] leading-relaxed text-muted-foreground">
              {perf?.calibration_note || "No evaluated forecasts yet."}
            </CardContent>
          </Card>
        </div>

        {/* Create Immutable Forecast */}
        <Card>
          <CardHeader>
            <CardTitle>Record New Immutable Forecast</CardTitle>
            <CardDescription>
              Requires at least 3 historical time periods (format: <code>YYYY-MM:count</code>).
              Compared automatically against a 3-period moving average baseline.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="grid gap-3 md:grid-cols-6">
              <div className="space-y-1 md:col-span-2">
                <label className="text-[11px] font-medium text-muted-foreground">Forecast Target</label>
                <Input
                  value={subjectTitle}
                  onChange={(e) => setSubjectTitle(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] font-medium text-muted-foreground">Category</label>
                <Input value={category} onChange={(e) => setCategory(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] font-medium text-muted-foreground">Model</label>
                <select
                  aria-label="Forecast model"
                  value={modelName}
                  onChange={(e) => setModelName(e.target.value as typeof modelName)}
                  className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                >
                  <option value="exponential_smoothing">Exponential Smoothing</option>
                  <option value="linear_trend">Linear Trend</option>
                  <option value="moving_average">Moving Average (3)</option>
                  <option value="seasonal_naive">Seasonal Naive (6+ pts)</option>
                </select>
              </div>
              <div className="space-y-1">
                <label className="text-[11px] font-medium text-muted-foreground">Horizon (days)</label>
                <Input
                  type="number"
                  min={7}
                  max={365}
                  value={horizonDays}
                  onChange={(e) => setHorizonDays(e.target.value)}
                />
              </div>
              <div className="flex items-end">
                <Button type="submit" disabled={submitting} className="w-full">
                  <Plus className="h-3.5 w-3.5" />
                  {submitting ? "Recording..." : "Record Forecast"}
                </Button>
              </div>
              <div className="space-y-1 md:col-span-6">
                <label className="text-[11px] font-medium text-muted-foreground">
                  Historical Window (comma-separated period:value)
                </label>
                <Input value={seriesInput} onChange={(e) => setSeriesInput(e.target.value)} required />
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Forecast Ledger Table */}
        <Card>
          <CardHeader>
            <CardTitle>Recorded Forecasts ({forecasts.length})</CardTitle>
            <CardDescription>
              Click any entry to inspect its immutable snapshot hash, baseline comparison, and
              evaluate against actual observed outcomes.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="h-24 animate-pulse rounded bg-elevated" />
            ) : forecasts.length === 0 ? (
              <p className="py-6 text-center text-xs text-muted-foreground">
                No forecasts recorded for this tenant yet. Create your first falsifiable forecast
                above.
              </p>
            ) : (
              <div className="space-y-3">
                {forecasts.map((f) => {
                  const latestEval = f.evaluations?.[0];
                  return (
                    <Link
                      key={f.id}
                      href={`/forecasts/${f.id}`}
                      className="block rounded-lg border border-border bg-card p-4 transition-colors duration-150 hover:border-primary/40"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] uppercase">
                            <span className="rounded bg-elevated px-2 py-0.5 text-evidence">
                              {f.model_name}
                            </span>
                            <span className="rounded border border-primary/30 bg-primary/5 px-2 py-0.5 text-primary">
                              {f.evaluation_status.replace(/_/g, " ")}
                            </span>
                            <span className="text-evidence">
                              Horizon: {f.horizon_days}d · Target {f.target_date.slice(0, 10)}
                            </span>
                          </div>
                          <h3 className="font-display text-base font-semibold">{f.subject_title}</h3>
                          <p className="text-xs text-muted-foreground">{f.confidence_explanation}</p>
                        </div>

                        <div className="shrink-0 text-right font-mono">
                          <div className="text-xl font-semibold tabular-nums text-primary">
                            {f.predicted_value.toFixed(1)}
                          </div>
                          <div className="text-[10px] uppercase text-evidence">
                            Predicted ({f.predicted_direction}) · Base {f.baseline_value}
                          </div>
                          {latestEval && latestEval.actual_value !== null && (
                            <div className="mt-1 text-[11px] text-signal">
                              Actual: {latestEval.actual_value} · MAE: {latestEval.mae}
                            </div>
                          )}
                        </div>
                      </div>
                      <div className="mt-3 flex items-center justify-between border-t border-border pt-2 text-xs text-evidence">
                        <span className="flex items-center gap-1 font-mono text-[10px]">
                          <Compass className="h-3 w-3" />
                          Snapshot SHA-256: {f.snapshot_hash?.slice(0, 14) || "—"}
                        </span>
                        <span className="inline-flex items-center gap-1 font-medium text-primary">
                          Inspect &amp; evaluate <ArrowRight className="h-3.5 w-3.5" />
                        </span>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
