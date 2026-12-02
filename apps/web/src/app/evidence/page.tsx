"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Check,
  ExternalLink,
  Layers,
  RefreshCw,
  Search,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import {
  ConfidencePill,
  DataCoverageNotice,
  RecordStatusBadge,
  SourceAttribution,
} from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  fetchClusters,
  fetchDatasets,
  fetchDuplicates,
  fetchObservations,
  reviewDuplicateCandidate,
  runEmbeddingsAndClustering,
  type CanonicalObservation,
  type ClusterSummary,
  type DatasetSummary,
  type DuplicateRelationship,
} from "@/lib/signal-api";
import { useWorkspace } from "@/lib/workspace-context";

type ActiveTab = "observations" | "duplicates" | "clusters";

export default function EvidenceExplorerPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [tab, setTab] = useState<ActiveTab>("observations");
  const [observations, setObservations] = useState<CanonicalObservation[]>([]);
  const [duplicates, setDuplicates] = useState<DuplicateRelationship[]>([]);
  const [clusters, setClusters] = useState<ClusterSummary[]>([]);
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedObs, setSelectedObs] = useState<CanonicalObservation | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [sourceType, setSourceType] = useState("all");
  const [recordStatus, setRecordStatus] = useState("all");
  const [datasetId, setDatasetId] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [brandFilter, setBrandFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");

  // Clustering controls
  const [clusterThreshold, setClusterThreshold] = useState("0.35");
  const [pipelineMessage, setPipelineMessage] = useState<string | null>(null);
  const [runningPipeline, setRunningPipeline] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [obsData, dupData, cluData, dsData] = await Promise.all([
        fetchObservations(
          tenantId,
          {
            search,
            source_type: sourceType,
            record_status: recordStatus,
            dataset_id: datasetId,
            category: categoryFilter || undefined,
            brand: brandFilter || undefined,
            date_from: dateFrom || undefined,
          },
          userId
        ),
        fetchDuplicates(tenantId, "all", userId),
        fetchClusters(tenantId, userId),
        fetchDatasets(tenantId, userId),
      ]);
      setObservations(obsData);
      setDuplicates(dupData);
      setClusters(cluData);
      setDatasets(dsData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load evidence records from API.");
    } finally {
      setLoading(false);
    }
  }, [tenantId, userId, search, sourceType, recordStatus, datasetId, categoryFilter, brandFilter, dateFrom]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleRunClustering = async () => {
    setRunningPipeline(true);
    setPipelineMessage(null);
    setError(null);
    try {
      const thresh = Math.min(0.95, Math.max(0.15, Number(clusterThreshold) || 0.35));
      const res = await runEmbeddingsAndClustering(tenantId, thresh, userId);
      setPipelineMessage(
        `Embedded & clustered ${res.clustered_observations} observations into ${res.clusters_created} traceable cluster(s) (${res.unclustered_observations} unclustered · ${res.processing_version}).`
      );
      await loadAll();
      setTab("clusters");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run embedding & clustering pipeline.");
    } finally {
      setRunningPipeline(false);
    }
  };

  const handleReviewDuplicate = async (
    dupId: string,
    decision: "confirmed_duplicate" | "distinct_experience"
  ) => {
    try {
      await reviewDuplicateCandidate(tenantId, dupId, decision, userId);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update duplicate review.");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Module F · Canonical Evidence Ledger
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Evidence Explorer
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Inspect raw &amp; normalized observations, verify provenance, review near-duplicate
              candidates, and trace generated clusters back to original consumer evidence.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link href="/ingest">
              <Button variant="outline" size="sm">
                <Upload className="h-3.5 w-3.5" />
                Upload CSV
              </Button>
            </Link>
            <Button size="sm" onClick={handleRunClustering} disabled={runningPipeline}>
              <Sparkles className="h-3.5 w-3.5" />
              {runningPipeline ? "Running Embeddings & Clustering..." : "Embed & Cluster Signals"}
            </Button>
          </div>
        </div>

        {/* Record Status Legend (Never Interchangeable) */}
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-card px-4 py-2.5 text-xs">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-evidence">
            Status Legend:
          </span>
          <span className="flex items-center gap-1.5">
            <RecordStatusBadge status="DEMO" /> Synthetic sample
          </span>
          <span className="flex items-center gap-1.5">
            <RecordStatusBadge status="IMPORTED" /> User CSV
          </span>
          <span className="flex items-center gap-1.5">
            <RecordStatusBadge status="OBSERVED" /> Permitted connector
          </span>
          <span className="flex items-center gap-1.5">
            <RecordStatusBadge status="ANALYZED" /> Clustered by pipeline
          </span>
          <span className="flex items-center gap-1.5">
            <RecordStatusBadge status="VALIDATED" /> Commercial field proof
          </span>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive"
          >
            <div className="flex items-center gap-2 font-mono font-semibold uppercase">
              <AlertCircle className="h-4 w-4" />
              Backend Signal Store Unavailable
            </div>
            <p className="mt-1 text-foreground">{error}</p>
          </div>
        )}

        {pipelineMessage && (
          <div className="rounded-lg border border-signal/40 bg-signal/10 px-4 py-3 text-xs text-signal">
            {pipelineMessage}
          </div>
        )}

        {/* Tabs */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-2">
          <div className="flex items-center gap-1">
            {(
              [
                ["observations", `Observations (${observations.length})`],
                [
                  "duplicates",
                  `Near-Duplicates (${duplicates.filter((d) => d.review_status === "pending").length} pending)`,
                ],
                ["clusters", `Semantic Clusters (${clusters.length})`],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`rounded-md px-3.5 py-1.5 text-xs font-medium transition-colors duration-150 ${
                  tab === key
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-elevated hover:text-foreground"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 text-xs">
            <label htmlFor="cluster-threshold" className="font-mono text-[11px] text-evidence">
              Cluster threshold:
            </label>
            <input
              id="cluster-threshold"
              type="number"
              step="0.05"
              min="0.15"
              max="0.90"
              value={clusterThreshold}
              onChange={(e) => setClusterThreshold(e.target.value)}
              className="h-8 w-20 rounded border border-input bg-background px-2 font-mono text-xs"
            />
            <Button variant="ghost" size="icon" onClick={() => void loadAll()} aria-label="Refresh evidence">
              <RefreshCw className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>

        {/* TAB 1: OBSERVATIONS LEDGER */}
        {tab === "observations" && (
          <div className="space-y-4">
            <div className="grid gap-2.5 rounded-lg border border-border bg-card p-3.5 sm:grid-cols-2 lg:grid-cols-6">
              <div className="relative lg:col-span-2">
                <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-evidence" />
                <Input
                  aria-label="Search evidence text"
                  placeholder="Search content, brand, or category..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="pl-8"
                />
              </div>

              <select
                aria-label="Filter by source type"
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2.5 text-xs"
              >
                <option value="all">All Sources</option>
                <option value="csv_upload">CSV Upload</option>
                <option value="rss_feed">RSS / Atom</option>
                <option value="reddit_api">Reddit API</option>
                <option value="youtube_api">YouTube API</option>
              </select>

              <select
                aria-label="Filter by record status"
                value={recordStatus}
                onChange={(e) => setRecordStatus(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2.5 text-xs"
              >
                <option value="all">All Statuses</option>
                <option value="IMPORTED">IMPORTED</option>
                <option value="OBSERVED">OBSERVED</option>
                <option value="ANALYZED">ANALYZED</option>
                <option value="VALIDATED">VALIDATED</option>
              </select>

              <select
                aria-label="Filter by dataset"
                value={datasetId}
                onChange={(e) => setDatasetId(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2.5 text-xs"
              >
                <option value="all">All Datasets</option>
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>
                    {ds.filename}
                  </option>
                ))}
              </select>

              <Input
                aria-label="Filter from date"
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
              />

              <Input
                aria-label="Filter by category"
                placeholder="Category filter..."
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
              />
              <Input
                aria-label="Filter by brand"
                placeholder="Brand filter..."
                value={brandFilter}
                onChange={(e) => setBrandFilter(e.target.value)}
              />
            </div>

            {loading ? (
              <div className="space-y-3">
                {[1, 2, 3].map((k) => (
                  <div key={k} className="h-24 animate-pulse rounded-lg border border-border bg-card" />
                ))}
              </div>
            ) : observations.length === 0 ? (
              <Card>
                <CardContent className="space-y-3 py-12 text-center">
                  <p className="text-sm font-medium text-foreground">
                    No persisted tenant observations match your active filters.
                  </p>
                  <p className="mx-auto max-w-md text-xs text-muted-foreground">
                    Cuepoint never fills your Evidence Explorer with unrequested synthetic records.
                    Upload a CSV dataset or sync a permitted RSS feed to populate verifiable
                    evidence here.
                  </p>
                  <div className="flex justify-center gap-2 pt-1">
                    <Link href="/ingest">
                      <Button size="sm">Upload CSV Dataset</Button>
                    </Link>
                    <Link href="/sources">
                      <Button variant="outline" size="sm">
                        Sync Permitted RSS Feed
                      </Button>
                    </Link>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-4 lg:grid-cols-12">
                <div className={`space-y-3 ${selectedObs ? "lg:col-span-7" : "lg:col-span-12"}`}>
                  {observations.map((obs) => (
                    <button
                      type="button"
                      key={obs.id}
                      onClick={() => setSelectedObs(obs)}
                      className={`block w-full rounded-lg border p-4 text-left transition-colors duration-150 ${
                        selectedObs?.id === obs.id
                          ? "border-primary bg-primary/5"
                          : "border-border bg-card hover:border-primary/40"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <SourceAttribution
                          sourceName={obs.source_name}
                          sourceType={obs.source_type}
                          timestamp={obs.published_at || obs.collected_at}
                          geography={obs.geography}
                          recordStatus={obs.record_status}
                        />
                        <span className="font-mono text-[10px] uppercase text-evidence">
                          {obs.ingestion_status}
                        </span>
                      </div>
                      <p className="mt-2 text-sm leading-relaxed text-foreground">
                        {obs.normalized_content}
                      </p>
                      <div className="mt-2.5 flex flex-wrap items-center gap-2 font-mono text-[11px] text-evidence">
                        {obs.product_category && (
                          <span className="rounded bg-elevated px-2 py-0.5 text-foreground">
                            {obs.product_category}
                          </span>
                        )}
                        {obs.brand_reference && <span>Brand: {obs.brand_reference}</span>}
                        {obs.cluster_title && (
                          <span className="inline-flex items-center gap-1 rounded border border-primary/30 bg-primary/5 px-2 py-0.5 text-primary">
                            <Layers className="h-3 w-3" />
                            {obs.cluster_title}
                          </span>
                        )}
                        {obs.duplicate_candidate_count > 0 && (
                          <span className="text-warning">
                            {obs.duplicate_candidate_count} near-dup link(s)
                          </span>
                        )}
                      </div>
                    </button>
                  ))}
                </div>

                {/* Observation Provenance Inspector */}
                {selectedObs && (
                  <Card className="h-fit lg:sticky lg:top-20 lg:col-span-5">
                    <CardHeader className="flex-row items-start justify-between space-y-0">
                      <div>
                        <div className="flex items-center gap-2">
                          <RecordStatusBadge status={selectedObs.record_status} />
                          <span className="font-mono text-[11px] text-evidence">
                            {selectedObs.id}
                          </span>
                        </div>
                        <CardTitle className="mt-2 text-base">Provenance &amp; Audit Record</CardTitle>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => setSelectedObs(null)}
                        aria-label="Close inspector"
                      >
                        <X className="h-4 w-4" />
                      </Button>
                    </CardHeader>
                    <CardContent className="space-y-3.5 text-xs">
                      <div>
                        <div className="font-mono text-[10px] uppercase text-evidence">
                          Original Unmodified Content
                        </div>
                        <p className="mt-1 rounded border border-border bg-elevated/60 p-2.5 leading-relaxed">
                          {selectedObs.content}
                        </p>
                      </div>

                      <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                        <div>
                          <span className="text-evidence">Published: </span>
                          <span>{selectedObs.published_at?.slice(0, 10) || "Unspecified"}</span>
                        </div>
                        <div>
                          <span className="text-evidence">Collected: </span>
                          <span>{selectedObs.collected_at.slice(0, 10)}</span>
                        </div>
                        <div>
                          <span className="text-evidence">Language: </span>
                          <span>{selectedObs.language}</span>
                        </div>
                        <div>
                          <span className="text-evidence">Rating: </span>
                          <span>{selectedObs.rating ?? "—"}</span>
                        </div>
                      </div>

                      {selectedObs.original_url && (
                        <div>
                          <div className="font-mono text-[10px] uppercase text-evidence">
                            Original &amp; Canonical URL
                          </div>
                          <a
                            href={selectedObs.original_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mt-1 inline-flex items-center gap-1 break-all text-primary hover:underline"
                          >
                            {selectedObs.canonical_url || selectedObs.original_url}
                            <ExternalLink className="h-3 w-3 shrink-0" />
                          </a>
                        </div>
                      )}

                      <div>
                        <div className="font-mono text-[10px] uppercase text-evidence">
                          Content SHA-256 Hash
                        </div>
                        <code className="mt-0.5 block break-all font-mono text-[10px] text-muted-foreground">
                          {selectedObs.content_hash}
                        </code>
                      </div>

                      <div>
                        <div className="font-mono text-[10px] uppercase text-evidence">
                          Provenance JSON
                        </div>
                        <pre className="mt-1 max-h-40 overflow-auto rounded border border-border bg-elevated p-2 font-mono text-[10px]">
                          {JSON.stringify(selectedObs.provenance, null, 2)}
                        </pre>
                      </div>
                    </CardContent>
                  </Card>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 2: NEAR-DUPLICATE REVIEW QUEUE */}
        {tab === "duplicates" && (
          <div className="space-y-4">
            <DataCoverageNotice
              title="Near-Duplicate Preservation Policy"
              isDemo={false}
              message="Cuepoint never automatically deletes distinct consumer experiences just because they discuss a similar topic. Review lexical and semantic near-duplicate candidates below and record an auditable decision."
            />

            {duplicates.length === 0 ? (
              <Card>
                <CardContent className="py-10 text-center text-xs text-muted-foreground">
                  No near-duplicate candidates flagged for this tenant.
                </CardContent>
              </Card>
            ) : (
              duplicates.map((dup) => (
                <Card key={dup.id}>
                  <CardContent className="space-y-3 p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
                        <span className="rounded border border-primary/30 bg-primary/10 px-2 py-0.5 uppercase text-primary">
                          {dup.match_type.replace("_", " ")}
                        </span>
                        <span className="font-semibold tabular-nums">
                          Similarity: {(dup.similarity_score * 100).toFixed(1)}%
                        </span>
                        <span className="text-evidence">
                          (threshold {(dup.threshold_used * 100).toFixed(0)}%)
                        </span>
                      </div>
                      <span className="rounded bg-elevated px-2 py-0.5 font-mono text-[10px] uppercase">
                        Status: {dup.review_status.replace("_", " ")}
                      </span>
                    </div>

                    <div className="grid gap-3 md:grid-cols-2">
                      <div className="rounded border border-border bg-elevated/50 p-3 text-xs">
                        <div className="font-mono text-[10px] uppercase text-evidence">
                          Reference Observation ({dup.source_observation_id})
                        </div>
                        <p className="mt-1 leading-relaxed text-foreground">{dup.source_excerpt}</p>
                      </div>
                      <div className="rounded border border-border bg-elevated/50 p-3 text-xs">
                        <div className="font-mono text-[10px] uppercase text-evidence">
                          Candidate Observation ({dup.candidate_observation_id})
                        </div>
                        <p className="mt-1 leading-relaxed text-foreground">
                          {dup.candidate_excerpt}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-end gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleReviewDuplicate(dup.id, "distinct_experience")}
                      >
                        <Check className="h-3.5 w-3.5 text-signal" />
                        Keep as Distinct Experience
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => handleReviewDuplicate(dup.id, "confirmed_duplicate")}
                      >
                        Mark Confirmed Duplicate
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        )}

        {/* TAB 3: TRACEABLE SEMANTIC CLUSTERS */}
        {tab === "clusters" && (
          <div className="space-y-4">
            <DataCoverageNotice
              title="Generated Cluster Summaries vs. Verified Demand"
              isDemo={false}
              message="Clusters group semantically similar observations using vector embeddings. Every cluster title and summary is generated metadata traceable to underlying records—cluster membership alone is NOT verified commercial demand."
            />

            {clusters.length === 0 ? (
              <Card>
                <CardContent className="space-y-3 py-10 text-center">
                  <p className="text-sm font-medium">No semantic clusters generated yet.</p>
                  <p className="text-xs text-muted-foreground">
                    Import at least 2 related observations and click &ldquo;Embed &amp; Cluster
                    Signals&rdquo; above.
                  </p>
                </CardContent>
              </Card>
            ) : (
              clusters.map((clu) => (
                <Card key={clu.id}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded border border-primary/30 bg-primary/5 px-2 py-0.5 font-mono text-[10px] uppercase text-primary">
                          Generated Summary · {clu.processing_version}
                        </span>
                        {clu.product_category && (
                          <span className="rounded bg-elevated px-2 py-0.5 text-xs">
                            {clu.product_category}
                          </span>
                        )}
                        <ConfidencePill confidence={clu.confidence} />
                      </div>
                      <span className="font-mono text-xs tabular-nums text-evidence">
                        {clu.observation_count} observations · {clu.distinct_source_count} distinct
                        source(s)
                      </span>
                    </div>
                    <CardTitle className="pt-1 font-display text-xl">{clu.title}</CardTitle>
                    <CardDescription>{clu.description}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="flex flex-wrap gap-4 font-mono text-[11px] text-evidence">
                      <span>First observed: {clu.first_observed_at?.slice(0, 10) || "—"}</span>
                      <span>Last observed: {clu.last_observed_at?.slice(0, 10) || "—"}</span>
                    </div>

                    <div className="space-y-2 border-t border-border pt-3">
                      <div className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                        Representative Original Observations
                      </div>
                      {clu.representative_observations.map((obs) => (
                        <div key={obs.id} className="rounded border border-border bg-elevated/40 p-3 text-xs">
                          <SourceAttribution
                            sourceName={obs.source_name}
                            sourceType={obs.source_type}
                            timestamp={obs.published_at || obs.collected_at}
                            originalUrl={obs.original_url}
                            recordStatus={obs.record_status}
                          />
                          <p className="mt-1.5 leading-relaxed text-foreground">
                            &ldquo;{obs.normalized_content}&rdquo;
                          </p>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
