"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  RefreshCw,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { RecordStatusBadge } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  fetchDatasets,
  importCsvFile,
  previewCsvFile,
  type CsvImportSummary,
  type CsvPreviewResponse,
  type DatasetSummary,
} from "@/lib/signal-api";
import { useWorkspace } from "@/lib/workspace-context";

const MAPPING_FIELDS: Array<{ key: string; label: string; required?: boolean }> = [
  { key: "content", label: "Feedback / Review Text", required: true },
  { key: "source_platform", label: "Source Platform" },
  { key: "original_url", label: "Original URL" },
  { key: "timestamp", label: "Timestamp" },
  { key: "author", label: "Author Reference" },
  { key: "brand", label: "Brand" },
  { key: "product", label: "Product" },
  { key: "category", label: "Product Category" },
  { key: "rating", label: "Rating (0–10)" },
  { key: "language", label: "Language" },
  { key: "geography", label: "Geography" },
  { key: "source_record_id", label: "External Record ID" },
];

const SAMPLE_CSV = `review_text,source_platform,review_date,url,brand,product,category,rating,geography
"My moisturizer makes my skin feel greasy and leaves a sticky layer within an hour in humid weather.",Reddit,2026-11-18,https://example.com/threads/101?utm_source=share,BrandA,Ceramide Cream,Barrier Moisturizers,2,India
"This ceramide cream feels heavy and sticky on acne-prone skin when humidity crosses 70 percent.",Survey,2026-11-20,https://example.com/threads/102,BrandA,Ceramide Cream,Barrier Moisturizers,2,India
"My moisturizer makes my skin feel greasy and leaves a sticky layer within an hour in humid weather.",Reddit,2026-11-18,https://example.com/threads/101,BrandA,Ceramide Cream,Barrier Moisturizers,2,India
"Paid for a 240 GSM heavyweight tee and the neck collar warped after four cold washes.",Reviews,2026-11-21,https://example.com/reviews/201,BrandB,Heavyweight Tee,Heavyweight Essentials,2,United States
"Heavyweight 250 GSM cotton tee neck collar rippled and shrank vertically after three washes.",Reviews,2026-11-23,https://example.com/reviews/202,BrandB,Heavyweight Tee,Heavyweight Essentials,1,United Kingdom
"",Reviews,2026-11-24,https://example.com/reviews/203,BrandB,Heavyweight Tee,Heavyweight Essentials,1,India
"Daily SPF 50 sunscreen pills under moisturizer and stings eyes while commuting in humid heat.",Reddit,2026-11-25,https://example.com/threads/301,BrandC,Daily Fluid SPF,Sunscreens & Daily SPF,1,India
`;

export default function CsvIngestionPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<CsvPreviewResponse | null>(null);
  const [mapping, setMapping] = useState<Record<string, string | null>>({});
  const [importSummary, setImportSummary] = useState<CsvImportSummary | null>(null);
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    try {
      const list = await fetchDatasets(tenantId, userId);
      setDatasets(list);
      setApiError(null);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Could not reach Cuepoint API.");
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const runPreview = async (file: File, customMapping?: Record<string, string | null>) => {
    setLoading(true);
    setApiError(null);
    setImportSummary(null);
    try {
      const res = await previewCsvFile(file, tenantId, userId, customMapping);
      setPreview(res);
      setMapping(res.detected_mapping);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Failed to preview CSV file.");
      setPreview(null);
    } finally {
      setLoading(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedFile(file);
    await runPreview(file);
  };

  const handleDownloadSample = () => {
    const blob = new Blob([SAMPLE_CSV], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "cuepoint-sample-consumer-feedback.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleConfirmImport = async () => {
    if (!selectedFile) return;
    setImporting(true);
    setApiError(null);
    try {
      const summary = await importCsvFile(selectedFile, tenantId, userId, mapping);
      setImportSummary(summary);
      setPreview(null);
      setSelectedFile(null);
      await loadHistory();
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Failed to import CSV dataset.");
    } finally {
      setImporting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
                Module A · Persistent CSV Signal Pipeline
              </span>
              <RecordStatusBadge status="IMPORTED" />
            </div>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              CSV Dataset Ingestion
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Upload customer reviews, support logs, or research exports. Cuepoint detects columns,
              validates every row, flags exact &amp; near duplicates, preserves rejection reports,
              and persists valid records to your tenant workspace.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" onClick={handleDownloadSample}>
              <Download className="h-3.5 w-3.5" />
              Download Sample CSV
            </Button>
            <Link href="/evidence">
              <Button size="sm">
                Open Evidence Explorer
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </div>
        </div>

        {apiError && (
          <div
            role="alert"
            className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive"
          >
            <div className="flex items-center gap-2 font-mono font-semibold uppercase">
              <AlertCircle className="h-4 w-4 shrink-0" />
              Ingestion API Error (No Fake Fallback Substituted)
            </div>
            <p className="mt-1 text-foreground">{apiError}</p>
            <p className="mt-1 font-mono text-[11px] text-muted-foreground">
              Ensure the Cuepoint FastAPI backend is running at{" "}
              <code>{process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}</code>.
            </p>
          </div>
        )}

        {/* Upload Zone */}
        <Card>
          <CardHeader>
            <CardTitle>1. Select CSV File</CardTitle>
            <CardDescription>
              UTF-8 / CP1252 / Latin-1 supported · Up to 5 MB and 10,000 rows per upload · Zero
              external API keys required.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-border bg-elevated/50 px-6 py-9 text-center transition-colors duration-150 hover:border-primary/50">
              <Upload className="h-6 w-6 text-primary" />
              <span className="mt-2 text-sm font-medium text-foreground">
                {loading
                  ? "Parsing, validating & scanning duplicates..."
                  : selectedFile
                    ? `Selected: ${selectedFile.name}`
                    : "Choose a CSV file to upload and validate"}
              </span>
              <span className="mt-1 text-xs text-muted-foreground">
                Supports feedback text, platform, URL, timestamp, author, brand, product, category,
                rating, language &amp; geography
              </span>
              <input
                aria-label="Upload CSV file"
                type="file"
                accept=".csv,text/csv"
                onChange={handleFileChange}
                className="hidden"
              />
            </label>
          </CardContent>
        </Card>

        {/* Preview, Mapping & Validation Report */}
        {preview && (
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <FileSpreadsheet className="h-5 w-5 text-primary" />
                  <div>
                    <CardTitle>{preview.filename}</CardTitle>
                    <CardDescription>
                      Encoding: {preview.encoding_used} · {(preview.file_size_bytes / 1024).toFixed(1)} KB ·{" "}
                      {preview.total_rows} total rows
                    </CardDescription>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                  <span className="rounded border border-signal/40 bg-signal/10 px-2.5 py-1 text-signal">
                    {preview.valid_row_count} valid
                  </span>
                  <span className="rounded border border-warning/40 bg-warning/10 px-2.5 py-1 text-warning">
                    {preview.exact_duplicate_count} exact dups
                  </span>
                  <span className="rounded border border-primary/35 bg-primary/10 px-2.5 py-1 text-primary">
                    {preview.near_duplicate_candidate_count} near-dup candidates
                  </span>
                  <span className="rounded border border-destructive/40 bg-destructive/10 px-2.5 py-1 text-destructive">
                    {preview.invalid_row_count} rejected
                  </span>
                </div>
              </div>
            </CardHeader>

            <CardContent className="space-y-6">
              {/* Column Mapper */}
              <div>
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-display text-sm font-semibold">
                    2. Column Mapping (Auto-Detected — Override Any Field)
                  </h3>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={loading || !selectedFile}
                    onClick={() => selectedFile && runPreview(selectedFile, mapping)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Re-validate Mapping
                  </Button>
                </div>

                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {MAPPING_FIELDS.map((field) => (
                    <div key={field.key} className="space-y-1">
                      <label
                        htmlFor={`map-${field.key}`}
                        className="text-[11px] font-medium text-muted-foreground"
                      >
                        {field.label}
                        {field.required && <span className="ml-1 text-destructive">*</span>}
                      </label>
                      <select
                        id={`map-${field.key}`}
                        value={mapping[field.key] || ""}
                        onChange={(e) =>
                          setMapping((prev) => ({
                            ...prev,
                            [field.key]: e.target.value || null,
                          }))
                        }
                        className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs text-foreground"
                      >
                        <option value="">— Not mapped —</option>
                        {preview.headers.map((h) => (
                          <option key={h} value={h}>
                            {h}
                          </option>
                        ))}
                      </select>
                    </div>
                  ))}
                </div>
              </div>

              {/* Row Preview Table */}
              <div>
                <h3 className="mb-2 font-display text-sm font-semibold">
                  3. Data Preview (First {preview.preview_rows.length} Rows)
                </h3>
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-elevated font-mono text-[10px] uppercase text-evidence">
                      <tr>
                        {preview.headers.map((h) => (
                          <th key={h} className="whitespace-nowrap px-3 py-2">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {preview.preview_rows.map((row, idx) => (
                        <tr key={idx} className="border-t border-border">
                          {preview.headers.map((h) => (
                            <td key={h} className="max-w-[260px] truncate px-3 py-2 text-foreground">
                              {row[h] || "—"}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Row-Level Rejection Report */}
              {preview.errors.length > 0 && (
                <div className="rounded-lg border border-destructive/30 bg-destructive/5 p-4">
                  <div className="font-mono text-[11px] font-semibold uppercase tracking-wider text-destructive">
                    Row-Level Validation Errors ({preview.invalid_row_count} rows will be rejected,
                    never silently dropped)
                  </div>
                  <div className="mt-2 max-h-44 space-y-1.5 overflow-y-auto text-xs">
                    {preview.errors.map((err, i) => (
                      <div
                        key={i}
                        className="flex flex-wrap items-center justify-between gap-2 rounded border border-border bg-card px-3 py-1.5"
                      >
                        <span className="font-mono text-[11px] text-destructive">
                          Row {err.row_number} [{err.error_code}]
                        </span>
                        <span className="flex-1 text-foreground">{err.error_message}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-end gap-2 border-t border-border pt-4">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setPreview(null);
                    setSelectedFile(null);
                  }}
                >
                  Cancel
                </Button>
                <Button
                  size="sm"
                  disabled={importing || preview.valid_row_count === 0}
                  onClick={handleConfirmImport}
                >
                  {importing
                    ? "Persisting valid observations..."
                    : `Import ${preview.valid_row_count} Valid Record(s)`}
                </Button>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Completed Import Summary */}
        {importSummary && (
          <Card className="border-signal/40 bg-signal/5">
            <CardContent className="space-y-3 p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-signal">
                  <CheckCircle2 className="h-5 w-5" />
                  <span className="font-display text-base font-semibold">
                    Import Persisted: {importSummary.filename}
                  </span>
                </div>
                <span className="font-mono text-xs text-evidence">
                  Dataset {importSummary.dataset_id} · Job {importSummary.job_id}
                </span>
              </div>
              <div className="grid gap-3 font-mono text-xs sm:grid-cols-4">
                <div className="rounded border border-border bg-card p-3">
                  <div className="text-[10px] uppercase text-evidence">Imported</div>
                  <div className="mt-1 text-xl font-semibold text-signal tabular-nums">
                    {importSummary.imported_count}
                  </div>
                </div>
                <div className="rounded border border-border bg-card p-3">
                  <div className="text-[10px] uppercase text-evidence">Exact Dups Skipped</div>
                  <div className="mt-1 text-xl font-semibold text-warning tabular-nums">
                    {importSummary.exact_duplicate_count}
                  </div>
                </div>
                <div className="rounded border border-border bg-card p-3">
                  <div className="text-[10px] uppercase text-evidence">Near-Dup Candidates</div>
                  <div className="mt-1 text-xl font-semibold text-primary tabular-nums">
                    {importSummary.near_duplicate_candidates}
                  </div>
                </div>
                <div className="rounded border border-border bg-card p-3">
                  <div className="text-[10px] uppercase text-evidence">Rejected Rows</div>
                  <div className="mt-1 text-xl font-semibold text-destructive tabular-nums">
                    {importSummary.rejected_count}
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                <Link href="/evidence">
                  <Button size="sm">
                    Inspect in Evidence Explorer &amp; Cluster
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </Link>
                <Link href="/operations">
                  <Button variant="outline" size="sm">
                    View Ingestion Job Audit
                  </Button>
                </Link>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Persistent Import History */}
        <Card>
          <CardHeader>
            <CardTitle>Import History (Tenant: {tenantId})</CardTitle>
            <CardDescription>
              Persistent dataset audit trail with exact duplicate and row-rejection counts.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {datasets.length === 0 ? (
              <p className="py-4 text-xs text-muted-foreground">
                No CSV datasets persisted for this tenant yet. Download the sample CSV above or
                upload your own file to test the end-to-end ingestion pipeline.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-lg border border-border">
                <table className="w-full text-left text-xs">
                  <thead className="bg-elevated font-mono text-[10px] uppercase text-evidence">
                    <tr>
                      <th className="px-3 py-2.5">Dataset</th>
                      <th className="px-3 py-2.5">Status</th>
                      <th className="px-3 py-2.5 text-right">Total</th>
                      <th className="px-3 py-2.5 text-right">Imported</th>
                      <th className="px-3 py-2.5 text-right">Dups</th>
                      <th className="px-3 py-2.5 text-right">Rejected</th>
                      <th className="px-3 py-2.5">Imported At</th>
                    </tr>
                  </thead>
                  <tbody>
                    {datasets.map((ds) => (
                      <tr key={ds.id} className="border-t border-border">
                        <td className="px-3 py-2.5 font-medium">
                          <div>{ds.filename}</div>
                          <div className="font-mono text-[10px] text-evidence">{ds.id}</div>
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px] uppercase">{ds.status}</td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums">
                          {ds.total_rows}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono font-semibold text-signal tabular-nums">
                          {ds.imported_rows}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono text-warning tabular-nums">
                          {ds.duplicate_rows_skipped}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono text-destructive tabular-nums">
                          {ds.rejected_rows}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px] text-evidence">
                          {ds.created_at.slice(0, 19).replace("T", " ")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
