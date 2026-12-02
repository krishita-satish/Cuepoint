"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, Plus, Sparkles, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ConfidencePill, DemoDataBadge } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { DEMO_COMPETITORS } from "@/lib/demo-data";
import {
  archiveCompetitorOffering,
  createCompetitorOffering,
  fetchCompetitorOfferings,
  fetchMarketGaps,
  importCompetitorsCsv,
  runMarketGapAnalysis,
  type CompetitorOfferingRecord,
  type MarketGapRecord,
} from "@/lib/phase3-api";
import { useWorkspace } from "@/lib/workspace-context";

export default function CompetitorIntelligencePage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [offerings, setOfferings] = useState<CompetitorOfferingRecord[]>([]);
  const [gaps, setGaps] = useState<MarketGapRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);

  // Manual entry form
  const [brandName, setBrandName] = useState("");
  const [productName, setProductName] = useState("");
  const [category, setCategory] = useState("Sunscreens & Daily SPF");
  const [description, setDescription] = useState("");
  const [features, setFeatures] = useState("");
  const [priceInfo, setPriceInfo] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");

  const load = useCallback(async () => {
    try {
      const [off, gapList] = await Promise.all([
        fetchCompetitorOfferings(tenantId, userId),
        fetchMarketGaps(tenantId, userId),
      ]);
      setOfferings(off);
      setGaps(gapList);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load competitor intelligence.");
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAddOffering = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await createCompetitorOffering(
        tenantId,
        {
          brand_name: brandName,
          product_name: productName,
          product_category: category,
          product_description: description || `${brandName} ${productName}`,
          claimed_features: features
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          price_info: priceInfo || null,
          source_url: sourceUrl || null,
        },
        userId
      );
      setBrandName("");
      setProductName("");
      setDescription("");
      setFeatures("");
      setPriceInfo("");
      setSourceUrl("");
      setNotice("Competitor offering persisted to tenant workspace.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save competitor offering.");
    }
  };

  const handleArchiveOffering = async (offeringId: string) => {
    setError(null);
    setNotice(null);
    try {
      await archiveCompetitorOffering(tenantId, offeringId, userId);
      setNotice("Competitor offering archived.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to archive competitor offering.");
    }
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setNotice(null);
    try {
      const res = await importCompetitorsCsv(tenantId, file, userId);
      setNotice(`Imported ${res.imported_count} competitor product(s) (${res.rejected_count} rejected).`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Competitor CSV import failed.");
    }
  };

  const handleRunGaps = async () => {
    setAnalyzing(true);
    setError(null);
    try {
      const res = await runMarketGapAnalysis(tenantId, userId);
      setGaps(res);
      setNotice(`Evaluated ${res.length} market-gap assessment(s) against tracked competitor offerings.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Market-gap analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Competitor &amp; Market-Gap Intelligence
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Competitor Intelligence &amp; Market Gaps
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Compare classified consumer problems against tracked competitor offerings. Cuepoint
              never claims a market is uncontested simply because competitor data is missing.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md border border-border bg-card px-3 text-xs font-medium hover:bg-elevated">
              <Upload className="h-3.5 w-3.5" />
              Import Competitors CSV
              <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
            </label>
            <Button size="sm" onClick={handleRunGaps} disabled={analyzing}>
              <Sparkles className="h-3.5 w-3.5" />
              {analyzing ? "Evaluating Gaps..." : "Run Market-Gap Analysis"}
            </Button>
          </div>
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
            <AlertCircle className="mr-1.5 inline h-4 w-4" />
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-lg border border-signal/35 bg-signal/10 px-4 py-2.5 text-xs text-signal">
            {notice}
          </div>
        )}

        {/* Add Competitor Offering */}
        <Card>
          <CardHeader>
            <CardTitle>Add Tracked Competitor Product</CardTitle>
            <CardDescription>
              Record observed competitor products, claimed features, pricing, and source URLs
              (zero unauthorized scraping).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAddOffering} className="grid gap-3 md:grid-cols-3">
              <Input
                placeholder="Brand name *"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                required
              />
              <Input
                placeholder="Product name *"
                value={productName}
                onChange={(e) => setProductName(e.target.value)}
                required
              />
              <Input
                placeholder="Product category *"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                required
              />
              <Input
                placeholder="Product description *"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                required
                className="md:col-span-2"
              />
              <Input
                placeholder="Observed price (optional)"
                value={priceInfo}
                onChange={(e) => setPriceInfo(e.target.value)}
              />
              <Input
                placeholder="Claimed features (comma-separated)"
                value={features}
                onChange={(e) => setFeatures(e.target.value)}
                className="md:col-span-2"
              />
              <div className="flex gap-2">
                <Input
                  placeholder="Source URL (optional)"
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                />
                <Button type="submit">
                  <Plus className="h-3.5 w-3.5" />
                  Save
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Explainable Market-Gap Assessments */}
        <section className="space-y-3">
          <h2 className="font-display text-xl font-semibold">
            Explainable Market-Gap Assessments ({gaps.length})
          </h2>
          {gaps.length === 0 ? (
            <Card>
              <CardContent className="py-8 text-center text-xs text-muted-foreground">
                No market-gap assessments generated yet. Run Problem Classification on{" "}
                <strong>Consumer Insights</strong>, add competitor products above, then click{" "}
                <strong>Run Market-Gap Analysis</strong>.
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 lg:grid-cols-2">
              {gaps.map((g) => (
                <Card key={g.id}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                          g.gap_label === "POTENTIAL_GAP"
                            ? "border-signal/40 bg-signal/10 text-signal"
                            : g.gap_label === "INSUFFICIENT_COMPETITOR_EVIDENCE"
                              ? "border-warning/40 bg-warning/10 text-warning"
                              : "border-border bg-elevated text-foreground"
                        }`}
                      >
                        {g.gap_label.replace(/_/g, " ")}
                      </span>
                      <div className="flex items-center gap-2">
                        <ConfidencePill confidence={g.confidence_label} />
                        <span className="font-mono text-lg font-semibold text-primary tabular-nums">
                          {g.composite_gap_score.toFixed(1)}/100
                        </span>
                      </div>
                    </div>
                    <CardTitle className="pt-1 text-base">{g.problem_title}</CardTitle>
                    <CardDescription>{g.explanation}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                      {Object.entries(g.dimension_scores).map(([k, v]) => (
                        <div key={k} className="flex justify-between rounded bg-elevated/60 px-2 py-1">
                          <span className="truncate text-evidence">{k.replace(/_/g, " ")}</span>
                          <span className="font-semibold">{v}</span>
                        </div>
                      ))}
                    </div>
                    <div className="rounded border border-warning/30 bg-warning/5 p-2.5 text-[11px] text-muted-foreground">
                      <strong className="text-warning">Limitations:</strong> {g.limitations}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>

        {/* Persisted Offerings */}
        <section className="space-y-3">
          <h2 className="font-display text-xl font-semibold">
            Tracked Competitor Offerings ({offerings.length})
          </h2>
          {offerings.length === 0 ? (
            <div className="grid gap-4 lg:grid-cols-2">
              {DEMO_COMPETITORS.map((comp) => (
                <Card key={comp.id}>
                  <CardHeader>
                    <div className="flex items-center justify-between gap-2">
                      <CardTitle className="text-base">{comp.name}</CardTitle>
                      <DemoDataBadge label="DEMO BENCHMARK" />
                    </div>
                    <CardDescription>
                      {comp.categoryName} · {comp.pricePositioning}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Repeated weaknesses: {comp.repeatedNegativeFeedback.join(" · ")}
                  </CardContent>
                </Card>
              ))}
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {offerings.map((o) => (
                <Card key={o.id}>
                  <CardHeader>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] uppercase text-evidence">
                        {o.product_category}
                      </span>
                      <span className="font-mono text-xs text-foreground">
                        {o.price_info || "Price unlisted"}
                      </span>
                    </div>
                    <CardTitle className="text-base">
                      {o.brand_name} — {o.product_name}
                    </CardTitle>
                    <CardDescription>{o.product_description}</CardDescription>
                  </CardHeader>
                  <CardContent className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <div className="flex flex-wrap gap-1.5">
                      {o.claimed_features.map((f) => (
                        <span key={f} className="rounded bg-elevated px-2 py-0.5 font-mono text-evidence">
                          {f}
                        </span>
                      ))}
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleArchiveOffering(o.id)}
                    >
                      Archive
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
