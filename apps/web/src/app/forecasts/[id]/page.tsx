"use client";

import React, { useCallback, useEffect, useState } from "react";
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
import { AlertCircle, ArrowLeft, CheckCircle2 } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { evaluateForecastApi, fetchForecastDetail, type ForecastRecord } from "@/lib/phase3-api";
import { useWorkspace } from "@/lib/workspace-context";

export default function ForecastDetailPage() {
  const params = useParams<{ id: string }>();
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [forecast, setForecast] = useState<ForecastRecord | null>(null);
  const [actualInput, setActualInput] = useState("");
  const [coverageChanged, setCoverageChanged] = useState(false);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await fetchForecastDetail(tenantId, params.id, userId);
      setForecast(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Forecast not found.");
    }
  }, [tenantId, params.id, userId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleEvaluate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!forecast) return;
    setSaving(true);
    setError(null);
    try {
      const val = actualInput.trim() === "" ? null : Number(actualInput);
      await evaluateForecastApi(
        tenantId,
        forecast.id,
        {
          actual_value: val,
          coverage_changed_materially: coverageChanged,
          coverage_limitation_note: note || undefined,
        },
        userId
      );
      setActualInput("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed.");
    } finally {
      setSaving(false);
    }
  };

  if (!forecast) {
    return (
      <AppShell>
        <div className="space-y-4 py-12 text-center">
          <p className="text-sm text-muted-foreground">{error || "Loading forecast snapshot..."}</p>
          <Link href="/forecasts">
            <Button variant="outline">Back to Forecast Ledger</Button>
          </Link>
        </div>
      </AppShell>
    );
  }

  const latestEval = forecast.evaluations?.[0];
  const chartData = [
    ...forecast.historical_window.map((pt) => ({
      period: pt.period,
      observed: pt.value,
      predicted: null as number | null,
      actualOutcome: null as number | null,
    })),
    {
      period: forecast.target_date.slice(0, 10),
      observed: null as number | null,
      predicted: forecast.predicted_value,
      actualOutcome: latestEval?.actual_value ?? null,
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <Link
          href="/forecasts"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Forecast Ledger
        </Link>

        <header className="space-y-2 border-b border-border pb-5">
          <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] uppercase">
            <span className="rounded border border-primary/30 bg-primary/10 px-2 py-0.5 text-primary">
              {forecast.evaluation_status.replace(/_/g, " ")}
            </span>
            <span className="text-evidence">
              Model: {forecast.model_name} ({forecast.model_version})
            </span>
            <span className="text-evidence">
              Immutable Snapshot: {forecast.snapshot_hash?.slice(0, 16)}
            </span>
          </div>
          <h1 className="font-display text-3xl font-semibold tracking-tight">
            {forecast.subject_title}
          </h1>
          <p className="text-sm text-muted-foreground">{forecast.confidence_explanation}</p>
        </header>

        {error && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
            <AlertCircle className="mr-1.5 inline h-4 w-4" />
            {error}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle>Historical Window vs. Prediction &amp; Observed Actual</CardTitle>
              <CardDescription>
                Baseline model ({forecast.baseline_model_name}) predicted{" "}
                {forecast.baseline_predicted_value}.
              </CardDescription>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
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
                  <Line type="monotone" dataKey="observed" name="Historical" stroke="hsl(var(--foreground))" strokeWidth={2} />
                  <Line type="monotone" dataKey="predicted" name="Predicted" stroke="hsl(var(--primary))" strokeWidth={2.5} dot={{ r: 5 }} />
                  <Line type="monotone" dataKey="actualOutcome" name="Observed Actual" stroke="hsl(var(--signal))" strokeWidth={2.5} dot={{ r: 5 }} />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle>Evaluate Against Actual Outcome</CardTitle>
              <CardDescription>
                Record observed post-horizon outcome without modifying the original immutable
                forecast snapshot.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <form onSubmit={handleEvaluate} className="space-y-3">
                <div className="space-y-1">
                  <label className="text-xs font-medium">Observed Actual Value (leave blank if unavailable)</label>
                  <Input
                    type="number"
                    step="0.01"
                    min="0"
                    placeholder="e.g., 34"
                    value={actualInput}
                    onChange={(e) => setActualInput(e.target.value)}
                  />
                </div>
                <label className="flex items-center gap-2 text-xs text-muted-foreground">
                  <input
                    type="checkbox"
                    checked={coverageChanged}
                    onChange={(e) => setCoverageChanged(e.target.checked)}
                  />
                  Source collection coverage changed materially during horizon
                </label>
                <Input
                  placeholder="Optional evaluation / coverage limitation note"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
                <Button type="submit" disabled={saving} className="w-full">
                  {saving ? "Recording evaluation..." : "Record Outcome Evaluation"}
                </Button>
              </form>

              {latestEval && (
                <div className="space-y-2 rounded-lg border border-signal/35 bg-signal/5 p-3.5 text-xs">
                  <div className="flex items-center gap-1.5 font-mono text-[11px] font-semibold uppercase text-signal">
                    <CheckCircle2 className="h-4 w-4" />
                    Latest Evaluation ({latestEval.evaluation_status})
                  </div>
                  <div className="grid grid-cols-2 gap-2 font-mono">
                    <div>Actual: {latestEval.actual_value ?? "Unavailable"}</div>
                    <div>MAE: {latestEval.mae ?? "—"}</div>
                    <div>RMSE: {latestEval.rmse ?? "—"}</div>
                    <div>MASE: {latestEval.mase ?? "—"}</div>
                    <div>
                      Directional:{" "}
                      {latestEval.directional_correct === null
                        ? "—"
                        : latestEval.directional_correct
                          ? "Correct"
                          : "Missed"}
                    </div>
                    <div>
                      In Interval:{" "}
                      {latestEval.within_interval === null
                        ? "N/A"
                        : latestEval.within_interval
                          ? "Yes"
                          : "No"}
                    </div>
                  </div>
                  {latestEval.coverage_limitation_note && (
                    <p className="text-muted-foreground">{latestEval.coverage_limitation_note}</p>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Assumptions &amp; Limitations</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-muted-foreground">
            <ul className="list-disc space-y-1 pl-4">
              {forecast.assumptions.map((a) => (
                <li key={a}>{a}</li>
              ))}
            </ul>
            <p className="border-t border-border pt-2 text-foreground">{forecast.limitations}</p>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
