"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, Download, FileBarChart2, Plus, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { DemoDataBadge, EvidenceSnippet } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  downloadReportPdf,
  fetchReportsApi,
  generateReportApi,
  type ResearchReportRecord,
} from "@/lib/phase3-api";
import { useWorkspace } from "@/lib/workspace-context";

const REPORT_TYPES = [
  { value: "weekly_intelligence", label: "Weekly Consumer Intelligence Brief" },
  { value: "trend_intelligence", label: "Trend Intelligence Report" },
  { value: "consumer_problem", label: "Consumer Problem Report" },
  { value: "competitor_gap", label: "Competitor Gap Report" },
  { value: "product_opportunity", label: "Product Opportunity Report" },
  { value: "forecast_review", label: "Forecast Review Report" },
  { value: "custom_research", label: "Custom Research Report" },
];

export default function ReportsPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [reports, setReports] = useState<ResearchReportRecord[]>([]);
  const [selectedReport, setSelectedReport] = useState<ResearchReportRecord | null>(null);
  const [reportType, setReportType] = useState("weekly_intelligence");
  const [customTitle, setCustomTitle] = useState("");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadReports = useCallback(async () => {
    setLoading(true);
    try {
      const list = await fetchReportsApi(tenantId, userId);
      setReports(list);
      if (list.length > 0) {
        setSelectedReport((prev) => prev || list[0]);
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load reports from API.");
    } finally {
      setLoading(false);
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    try {
      const created = await generateReportApi(tenantId, reportType, customTitle, userId);
      setCustomTitle("");
      setSelectedReport(created);
      await loadReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report generation failed.");
    } finally {
      setGenerating(false);
    }
  };

  const handleDownloadPdf = async (rep: ResearchReportRecord) => {
    setDownloadingId(rep.id);
    setError(null);
    try {
      await downloadReportPdf(
        tenantId,
        rep.id,
        `cuepoint-${rep.report_type}-${rep.id}.pdf`,
        userId
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF download failed.");
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
            Evidence-Backed Research Publications &amp; Server-Side PDF Export
          </span>
          <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
            Intelligence Reports
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
            Generate immutable evidence snapshots across 7 report formats and download professionally
            typeset PDF briefs with embedded vector charts, citations, and limitations.
          </p>
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
            <AlertCircle className="mr-1.5 inline h-4 w-4" />
            {error}
          </div>
        )}

        {/* Report Generator Bar */}
        <Card>
          <CardHeader>
            <CardTitle>Generate New Evidence-Snapshot Report</CardTitle>
            <CardDescription>
              Only includes sections supported by actual persisted records in your workspace.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleGenerate} className="grid gap-3 md:grid-cols-4">
              <select
                aria-label="Report type"
                value={reportType}
                onChange={(e) => setReportType(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-xs font-medium"
              >
                {REPORT_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
              <Input
                placeholder="Optional custom report title"
                value={customTitle}
                onChange={(e) => setCustomTitle(e.target.value)}
                className="md:col-span-2"
              />
              <Button type="submit" disabled={generating}>
                <Plus className="h-3.5 w-3.5" />
                {generating ? "Generating Snapshot..." : "Generate Report"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Report History */}
          <Card className="h-fit lg:col-span-4">
            <CardHeader>
              <CardTitle className="text-base">Report History ({reports.length})</CardTitle>
              <CardDescription>Each report preserves its immutable evidence snapshot.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {loading ? (
                <p className="py-4 font-mono text-xs text-evidence">Loading persisted report snapshots...</p>
              ) : reports.length === 0 ? (
                <p className="py-4 text-xs text-muted-foreground">
                  No reports generated yet. Generate your first report above.
                </p>
              ) : (
                reports.map((rep) => (
                  <div
                    key={rep.id}
                    className={`rounded-lg border p-3 text-xs transition-colors ${
                      selectedReport?.id === rep.id
                        ? "border-primary bg-primary/5"
                        : "border-border hover:bg-elevated"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedReport(rep)}
                      className="block w-full text-left"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] uppercase text-evidence">
                          {rep.report_type.replace(/_/g, " ")}
                        </span>
                        {rep.is_demo && <DemoDataBadge label="EMPTY/DEMO" />}
                      </div>
                      <div className="mt-1 font-semibold text-foreground">{rep.title}</div>
                      <div className="mt-0.5 font-mono text-[10px] text-evidence">
                        {rep.generated_at.slice(0, 10)} · {rep.evidence_count} obs
                      </div>
                    </button>
                    <div className="mt-2.5 flex justify-end border-t border-border pt-2">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={downloadingId === rep.id}
                        onClick={() => void handleDownloadPdf(rep)}
                      >
                        <Download className="h-3.5 w-3.5" />
                        {downloadingId === rep.id ? "Rendering PDF..." : "Download PDF"}
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Editorial Preview */}
          <div className="lg:col-span-8">
            {!selectedReport ? (
              <Card>
                <CardContent className="flex flex-col items-center justify-center py-16 text-center text-xs text-muted-foreground">
                  <FileBarChart2 className="h-7 w-7 text-evidence" />
                  <p className="mt-2">
                    Select a report from history or generate a new one to preview its sections and
                    download PDF.
                  </p>
                </CardContent>
              </Card>
            ) : (
              <Card>
                <CardHeader className="border-b border-border">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[10px] uppercase text-primary">
                          Snapshot {selectedReport.snapshot_hash?.slice(0, 12)}
                        </span>
                        {selectedReport.is_demo && <DemoDataBadge label="EMPTY/DEMO BASELINE" />}
                      </div>
                      <CardTitle className="mt-1 font-serif text-2xl font-medium">
                        {selectedReport.title}
                      </CardTitle>
                      <CardDescription className="font-mono text-xs">
                        Generated {selectedReport.generated_at.slice(0, 19).replace("T", " ")} ·{" "}
                        {selectedReport.evidence_count} evidence record(s)
                      </CardDescription>
                    </div>
                    <Button
                      size="sm"
                      disabled={downloadingId === selectedReport.id}
                      onClick={() => void handleDownloadPdf(selectedReport)}
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download PDF
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="space-y-6 p-6">
                  <section>
                    <div className="font-mono text-[10px] uppercase tracking-widest text-evidence">
                      Executive Summary
                    </div>
                    <p className="mt-1.5 font-serif text-base leading-relaxed text-foreground">
                      {selectedReport.executive_summary}
                    </p>
                  </section>

                  {(selectedReport.content.sections || []).map((sec) => (
                    <section key={sec.key} className="space-y-2 border-t border-border pt-4">
                      <div className="font-mono text-[10px] uppercase tracking-widest text-primary">
                        {sec.title}
                      </div>
                      <div className="space-y-2">
                        {(sec.items || []).map((item, idx) => (
                          <div
                            key={idx}
                            className="rounded border border-border bg-elevated/40 p-3 text-xs"
                          >
                            <div className="font-semibold text-foreground">
                              {String(item.label || item.title || item.subject || item.problem || "Item")}
                            </div>
                            <p className="mt-1 text-muted-foreground">
                              {String(item.problem || item.explanation || item.hypothesis || "")}
                            </p>
                          </div>
                        ))}
                      </div>
                    </section>
                  ))}

                  {(selectedReport.content.evidence_appendix || []).length > 0 && (
                    <section className="space-y-2 border-t border-border pt-4">
                      <div className="font-mono text-[10px] uppercase tracking-widest text-evidence">
                        Evidence Appendix
                      </div>
                      <div className="space-y-2">
                        {(selectedReport.content.evidence_appendix || []).slice(0, 5).map((ev) => (
                          <EvidenceSnippet
                            key={ev.id}
                            excerpt={ev.excerpt}
                            sourceName={ev.source_name}
                            timestamp={ev.date}
                            originalUrl={ev.url}
                            recordStatus={
                              (["DEMO", "IMPORTED", "OBSERVED", "ANALYZED", "VALIDATED"].includes(ev.status)
                                ? ev.status
                                : "IMPORTED") as "DEMO" | "IMPORTED" | "OBSERVED" | "ANALYZED" | "VALIDATED"
                            }
                          />
                        ))}
                      </div>
                    </section>
                  )}

                  <section className="rounded-lg border border-warning/35 bg-warning/5 p-4 text-xs">
                    <div className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase text-warning">
                      <ShieldAlert className="h-3.5 w-3.5" />
                      Methodology &amp; Limitations
                    </div>
                    <p className="mt-1 text-muted-foreground">{selectedReport.limitations_note}</p>
                  </section>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
