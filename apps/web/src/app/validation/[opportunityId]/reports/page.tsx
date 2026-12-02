"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Download, FileBarChart2, Plus } from "lucide-react";
import { ValidationWorkspaceShell } from "@/components/validation-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { downloadReportPdf, fetchReportsApi, type ResearchReportRecord } from "@/lib/phase3-api";
import { useValidationWorkspace } from "@/lib/use-validation-workspace";
import { generateValidationReportApi } from "@/lib/validation-api";

const VALIDATION_REPORT_TYPES = [
  { value: "opportunity_validation", label: "Opportunity Validation Report (Full 16-Section)" },
  { value: "customer_research", label: "Customer Research & Interview Report" },
  { value: "experiment_results", label: "Validation Experiment Results Report" },
  { value: "willingness_to_pay", label: "Willingness-to-Pay & Pricing Report" },
  { value: "market_validation_summary", label: "Market Validation Executive Summary" },
];

export default function ValidationReportsPage() {
  const params = useParams<{ opportunityId: string }>();
  const opportunityId = decodeURIComponent(params.opportunityId || "");
  const { workspace, loading, error, setError, tenantId, userId } =
    useValidationWorkspace(opportunityId);

  const [reportType, setReportType] = useState("opportunity_validation");
  const [customTitle, setCustomTitle] = useState("");
  const [reports, setReports] = useState<ResearchReportRecord[]>([]);
  const [generating, setGenerating] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const proj = workspace?.project;

  const loadReports = async () => {
    try {
      const all = await fetchReportsApi(tenantId, userId);
      setReports(
        all.filter((r) =>
          VALIDATION_REPORT_TYPES.some((t) => t.value === r.report_type)
        )
      );
    } catch {
      // handled gracefully
    }
  };

  useEffect(() => {
    void loadReports();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId, userId]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setGenerating(true);
    setError(null);
    try {
      await generateValidationReportApi(tenantId, proj.id, reportType, customTitle, userId);
      setCustomTitle("");
      setNotice("Immutable validation report snapshot generated and ready for PDF export.");
      await loadReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation report generation failed.");
    } finally {
      setGenerating(false);
    }
  };

  return (
    <ValidationWorkspaceShell opportunityId={opportunityId} workspace={workspace}>
      {error && (
        <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
          <AlertCircle className="mr-1.5 inline h-4 w-4" />
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-signal/40 bg-signal/10 px-4 py-3 text-xs text-signal">
          <CheckCircle2 className="mr-1.5 inline h-4 w-4" />
          {notice}
        </div>
      )}

      {loading || !workspace ? (
        <p className="font-mono text-xs text-evidence">Loading validation reports...</p>
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Generate Evidence-Backed Validation Report</CardTitle>
              <CardDescription>
                Compiled directly from persisted interviews, surveys, pricing tests, contradictions,
                validation scores, and immutable decisions with SHA-256 snapshot attribution.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleGenerate} className="grid gap-3 text-xs md:grid-cols-3">
                <select
                  aria-label="Validation report type"
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value)}
                  className="h-9 rounded-md border border-input bg-card px-2.5 text-xs"
                >
                  {VALIDATION_REPORT_TYPES.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>
                <Input
                  placeholder="Custom report title (optional)"
                  value={customTitle}
                  onChange={(e) => setCustomTitle(e.target.value)}
                />
                <Button type="submit" disabled={generating}>
                  <Plus className="h-3.5 w-3.5" />
                  {generating ? "Generating..." : "Generate Report Snapshot"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <section className="space-y-3">
            <h2 className="font-display text-xl font-semibold">
              Validation Report History ({reports.length})
            </h2>
            {reports.length === 0 ? (
              <Card>
                <CardContent className="py-8 text-center text-xs text-muted-foreground">
                  <FileBarChart2 className="mx-auto mb-2 h-6 w-6 text-evidence" />
                  No validation reports generated yet. Create your first snapshot above.
                </CardContent>
              </Card>
            ) : (
              reports.map((rep) => (
                <Card key={rep.id}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-[10px] uppercase text-evidence">
                        {rep.report_type.replace(/_/g, " ")} · {rep.evidence_count} evidence items ·{" "}
                        {rep.snapshot_hash ? `SHA256 ${rep.snapshot_hash.slice(0, 12)}` : ""}
                      </span>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          void downloadReportPdf(
                            tenantId,
                            rep.id,
                            `cuepoint-${rep.report_type}-${rep.id}.pdf`,
                            userId
                          )
                        }
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download PDF
                      </Button>
                    </div>
                    <CardTitle className="text-base">{rep.title}</CardTitle>
                    <CardDescription>{rep.executive_summary}</CardDescription>
                  </CardHeader>
                </Card>
              ))
            )}
          </section>
        </div>
      )}
    </ValidationWorkspaceShell>
  );
}
