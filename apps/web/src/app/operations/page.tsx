"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, CheckCircle2, Play, RefreshCw, RotateCw, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { SourceStatus } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  fetchOperationsOverview,
  retryIngestionJob,
  syncConnector,
  testConnector,
  type OperationsOverview,
} from "@/lib/signal-api";
import {
  fetchAuditLogs,
  fetchSystemHealth,
  runClassifications,
  runDemandAnalysis,
  runMarketGapAnalysis,
  type AuditLogRecord,
  type SystemHealth,
} from "@/lib/phase3-api";
import { useWorkspace } from "@/lib/workspace-context";

export default function OperationsCenterPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [overview, setOverview] = useState<OperationsOverview | null>(null);
  const [sysHealth, setSysHealth] = useState<SystemHealth | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogRecord[]>([]);
  const [rssUrl, setRssUrl] = useState("");
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    try {
      const [data, health, logs] = await Promise.all([
        fetchOperationsOverview(tenantId, userId),
        fetchSystemHealth(),
        fetchAuditLogs(tenantId, 15, userId).catch(() => [] as AuditLogRecord[]),
      ]);
      setOverview(data);
      setSysHealth(health);
      setAuditLogs(logs);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load operations telemetry.");
    }
  }, [tenantId, userId]);

  const handleRunPipeline = async (kind: "classify" | "demand" | "gaps") => {
    setBusyKey(kind);
    setError(null);
    setActionNotice(null);
    try {
      if (kind === "classify") {
        const res = await runClassifications(tenantId, userId);
        setActionNotice(`Problem classification created ${res.classifications_created} record(s).`);
      } else if (kind === "demand") {
        const res = await runDemandAnalysis(tenantId, userId);
        setActionNotice(`Longitudinal demand analysis recorded ${res.length} stage snapshot(s).`);
      } else {
        const res = await runMarketGapAnalysis(tenantId, userId);
        setActionNotice(`Market-gap engine evaluated ${res.length} problem gap(s).`);
      }
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Intelligence pipeline run failed.");
    } finally {
      setBusyKey(null);
    }
  };

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const handleTest = async (connectorType: string) => {
    setBusyKey(`test-${connectorType}`);
    setActionNotice(null);
    setError(null);
    try {
      const payload = connectorType === "rss_feed" && rssUrl ? { feed_url: rssUrl } : {};
      const res = await testConnector(tenantId, connectorType, payload, userId);
      setActionNotice(`[${connectorType}] ${res.status}: ${res.message}`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Connection test failed.");
    } finally {
      setBusyKey(null);
    }
  };

  const handleSync = async (connectorType: string) => {
    setBusyKey(`sync-${connectorType}`);
    setActionNotice(null);
    setError(null);
    try {
      const payload = connectorType === "rss_feed" ? { feed_url: rssUrl } : {};
      const res = await syncConnector(tenantId, connectorType, payload, userId);
      setActionNotice(
        `Sync completed (${res.job_id}): ${res.retrieved_count} retrieved, ${res.imported_count} new OBSERVED, ${res.duplicate_count} exact duplicates skipped.`
      );
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed.");
      await loadOverview();
    } finally {
      setBusyKey(null);
    }
  };

  const handleRetry = async (jobId: string) => {
    setBusyKey(`retry-${jobId}`);
    try {
      await retryIngestionJob(tenantId, jobId, userId);
      setActionNotice(`Retry queued for job ${jobId}.`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed.");
    } finally {
      setBusyKey(null);
    }
  };

  const m = overview?.metrics;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Module G · Pipeline Telemetry &amp; Health
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Ingestion Operations Center
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Monitor live connector health, verify real connectivity, track processing backlogs,
              inspect rejected rows, and retry failed jobs.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/ingest">
              <Button variant="outline" size="sm">
                <Upload className="h-3.5 w-3.5" />
                Upload CSV
              </Button>
            </Link>
            <Button variant="outline" size="sm" onClick={() => void loadOverview()}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
          </div>
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
            <div className="flex items-center gap-2 font-mono font-semibold uppercase">
              <AlertCircle className="h-4 w-4" />
              Operational Error
            </div>
            <p className="mt-1 text-foreground">{error}</p>
          </div>
        )}

        {actionNotice && (
          <div className="flex items-center gap-2 rounded-lg border border-signal/40 bg-signal/10 px-4 py-3 text-xs text-signal">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{actionNotice}</span>
          </div>
        )}

        {/* Operational Metrics Strip */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: "Total Observations", value: m?.total_observations ?? 0, tone: "text-foreground" },
            { label: "Retrieved Records", value: m?.retrieved_records ?? 0, tone: "text-primary" },
            { label: "Duplicates Skipped", value: m?.duplicate_records ?? 0, tone: "text-warning" },
            { label: "Rejected Rows", value: m?.rejected_records ?? 0, tone: "text-destructive" },
            { label: "Processing Backlog", value: m?.processing_backlog ?? 0, tone: "text-signal" },
          ].map((stat) => (
            <Card key={stat.label}>
              <CardHeader className="pb-2">
                <span className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                  {stat.label}
                </span>
                <CardTitle className={`font-mono text-2xl tabular-nums ${stat.tone}`}>
                  {stat.value}
                </CardTitle>
              </CardHeader>
            </Card>
          ))}
        </div>

        {/* System Provider Health & Phase 3 Intelligence Pipelines */}
        {sysHealth?.database && sysHealth?.llm && sysHealth?.embeddings && (
          <Card>
            <CardHeader>
              <CardTitle>System &amp; Intelligence Provider Health</CardTitle>
              <CardDescription>
                Truthful backend provider status — sensitive configuration values are never exposed.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 text-xs md:grid-cols-3">
                <div className="rounded-lg border border-border bg-elevated/50 p-3">
                  <div className="font-mono text-[10px] uppercase text-evidence">
                    Database Provider
                  </div>
                  <div className="mt-1 font-semibold text-foreground">
                    {sysHealth.database.provider.toUpperCase()} ({sysHealth.database.status})
                  </div>
                  <div className="mt-1 text-[11px] text-muted-foreground">
                    pgvector: {sysHealth.database.pgvector_available ? "Active" : "Unavailable (SQLite cosine fallback)"}
                  </div>
                </div>
                <div className="rounded-lg border border-border bg-elevated/50 p-3">
                  <div className="font-mono text-[10px] uppercase text-evidence">LLM Provider</div>
                  <div className="mt-1 font-semibold text-foreground">
                    {sysHealth.llm.provider} ({sysHealth.llm.status})
                  </div>
                  <div className="mt-1 text-[11px] text-muted-foreground">{sysHealth.llm.message}</div>
                </div>
                <div className="rounded-lg border border-border bg-elevated/50 p-3">
                  <div className="font-mono text-[10px] uppercase text-evidence">
                    Embedding Model
                  </div>
                  <div className="mt-1 font-semibold text-foreground">
                    {sysHealth.embeddings.model_name} v{sysHealth.embeddings.model_version}
                  </div>
                  <div className="mt-1 text-[11px] text-muted-foreground">
                    Provider: {sysHealth.embeddings.provider} · {sysHealth.embeddings.dimensions} dims
                    {sysHealth.rate_limiter
                      ? ` · Rate limiter: ${sysHealth.rate_limiter.backend}`
                      : ""}
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 border-t border-border pt-3">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busyKey === "classify"}
                  onClick={() => void handleRunPipeline("classify")}
                >
                  Run Problem Classification
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busyKey === "demand"}
                  onClick={() => void handleRunPipeline("demand")}
                >
                  Run Demand-Stage Analysis
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busyKey === "gaps"}
                  onClick={() => void handleRunPipeline("gaps")}
                >
                  Run Market-Gap Analysis
                </Button>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Connector Health & Live Connectivity Tests */}
        <Card>
          <CardHeader>
            <CardTitle>Connector Connectivity &amp; Synchronization</CardTitle>
            <CardDescription>
              A connector is only marked CONNECTED after a verified connectivity check—never solely
              because environment variables exist.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-elevated/50 p-3">
              <span className="font-mono text-[11px] font-medium text-foreground">
                Public RSS / Atom URL (SSRF-Protected):
              </span>
              <Input
                aria-label="Public RSS feed URL"
                placeholder="https://example.com/feed.xml"
                value={rssUrl}
                onChange={(e) => setRssUrl(e.target.value)}
                className="max-w-md flex-1"
              />
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              {(overview?.connectors || []).map((conn) => (
                <div key={conn.connector_type} className="rounded-lg border border-border bg-card p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-display text-sm font-semibold">{conn.display_name}</span>
                    <SourceStatus status={conn.status} />
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                    {conn.description}
                  </p>
                  <div className="mt-3 space-y-1 font-mono text-[11px] text-evidence">
                    <div>Last synced: {conn.last_synced_at?.slice(0, 19).replace("T", " ") || "Never"}</div>
                    <div>
                      Last attempted: {conn.last_attempted_at?.slice(0, 19).replace("T", " ") || "Never"}
                    </div>
                    {conn.last_error && (
                      <div className="text-destructive">Last error: {conn.last_error}</div>
                    )}
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2 border-t border-border pt-3">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyKey === `test-${conn.connector_type}`}
                      onClick={() => handleTest(conn.connector_type)}
                    >
                      Test Connection
                    </Button>
                    <Button
                      size="sm"
                      disabled={
                        busyKey === `sync-${conn.connector_type}` ||
                        (!conn.configured && conn.connector_type !== "rss_feed") ||
                        (conn.connector_type === "rss_feed" && !rssUrl.trim())
                      }
                      onClick={() => handleSync(conn.connector_type)}
                    >
                      <Play className="h-3 w-3" />
                      Sync Now
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Recent Ingestion Jobs */}
        <Card>
          <CardHeader>
            <CardTitle>Ingestion &amp; Pipeline Job Ledger</CardTitle>
            <CardDescription>
              Observable history of CSV imports, connector syncs, embedding batches, and clustering
              runs.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!overview || overview.recent_jobs.length === 0 ? (
              <p className="py-4 text-xs text-muted-foreground">
                No jobs recorded for this tenant yet.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-lg border border-border">
                <table className="w-full text-left text-xs">
                  <thead className="bg-elevated font-mono text-[10px] uppercase text-evidence">
                    <tr>
                      <th className="px-3 py-2.5">Job</th>
                      <th className="px-3 py-2.5">Source</th>
                      <th className="px-3 py-2.5">Status</th>
                      <th className="px-3 py-2.5 text-right">Retrieved</th>
                      <th className="px-3 py-2.5 text-right">Imported</th>
                      <th className="px-3 py-2.5 text-right">Dups</th>
                      <th className="px-3 py-2.5 text-right">Rejected</th>
                      <th className="px-3 py-2.5">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.recent_jobs.map((job) => (
                      <tr key={job.id} className="border-t border-border">
                        <td className="px-3 py-2.5">
                          <div className="font-medium">{job.job_type}</div>
                          <div className="font-mono text-[10px] text-evidence">{job.id}</div>
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px]">{job.source_type}</td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`font-mono text-[11px] uppercase ${
                              job.status === "failed"
                                ? "text-destructive"
                                : job.status === "completed"
                                  ? "text-signal"
                                  : "text-warning"
                            }`}
                          >
                            {job.status}
                          </span>
                          {job.error_message && (
                            <div className="max-w-xs truncate text-[11px] text-destructive">
                              {job.error_message}
                            </div>
                          )}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums">
                          {job.retrieved_count}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums text-signal">
                          {job.imported_count}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums text-warning">
                          {job.duplicate_count}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums text-destructive">
                          {job.rejected_count}
                        </td>
                        <td className="px-3 py-2.5">
                          {job.status === "failed" && job.retry_count < job.max_retries ? (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={busyKey === `retry-${job.id}`}
                              onClick={() => handleRetry(job.id)}
                            >
                              <RotateCw className="h-3 w-3" />
                              Retry ({job.retry_count}/{job.max_retries})
                            </Button>
                          ) : (
                            <span className="font-mono text-[10px] text-evidence">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Tenant Audit Trail */}
        {auditLogs.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Recent Workspace Audit Trail ({auditLogs.length})</CardTitle>
              <CardDescription>
                Tenant-scoped record of human reviews, archival actions, and verified report exports.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-2 text-xs">
                {auditLogs.map((log) => (
                  <div
                    key={log.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border border-border bg-elevated/40 px-3 py-2"
                  >
                    <div>
                      <span className="font-mono text-[11px] font-semibold text-primary">
                        {log.action}
                      </span>{" "}
                      <span className="text-muted-foreground">
                        on {log.resource_type}
                        {log.resource_id ? ` (${log.resource_id})` : ""}
                      </span>
                    </div>
                    <span className="font-mono text-[10px] text-evidence">
                      {log.actor_id} · {log.created_at.slice(0, 19).replace("T", " ")}Z
                    </span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </AppShell>
  );
}
