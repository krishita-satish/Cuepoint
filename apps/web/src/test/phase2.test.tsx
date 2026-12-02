import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import {
  ConfidencePill,
  DataCoverageNotice,
  DemoDataBadge,
  EvidenceSnippet,
  ForecastCard,
  MomentumBadge,
  RecordStatusBadge,
  ResearchAnswer,
  SourceStatus,
  WeeklyBrief,
} from "@/components/cuepoint";
import CsvIngestionPage from "@/app/ingest/page";
import EvidenceExplorerPage from "@/app/evidence/page";
import OperationsCenterPage from "@/app/operations/page";
import { WorkspaceProvider } from "@/lib/workspace-context";

vi.mock("next/navigation", () => ({
  usePathname: () => "/ingest",
  useRouter: () => ({ push: vi.fn() }),
}));

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Cuepoint Phase 2 Reusable Design Components", () => {
  it("renders status, momentum, confidence, evidence snippet, and honest placeholders cleanly", () => {
    render(
      <div>
        <DemoDataBadge />
        <RecordStatusBadge status="IMPORTED" />
        <RecordStatusBadge status="OBSERVED" />
        <RecordStatusBadge status="ANALYZED" />
        <RecordStatusBadge status="VALIDATED" />
        <MomentumBadge momentumPct={48.5} stage="accelerating" />
        <ConfidencePill confidence="high" />
        <SourceStatus status="NOT_CONFIGURED" />
        <SourceStatus status="CONNECTED" />
        <EvidenceSnippet
          excerpt="Sunscreen pills over serum in humid weather."
          sourceName="CSV Review Batch"
          timestamp="2026-11-24"
          recordStatus="IMPORTED"
        />
        <ForecastCard />
        <WeeklyBrief />
        <DataCoverageNotice message="Sample coverage statement." />
        <ResearchAnswer
          answer="Grounded summary."
          citations={[{ id: "c1", label: "Source #1", href: "/problems/prob-beau-01" }]}
          confidence="medium"
          limitations="Demo corpus only."
          suggestedNextAction="Run customer interviews."
        />
      </div>
    );

    expect(screen.getAllByText("DEMONSTRATION DATA").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("IMPORTED").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("OBSERVED")).toBeInTheDocument();
    expect(screen.getByText("NOT CONFIGURED")).toBeInTheDocument();
    expect(screen.getByText("CONNECTED")).toBeInTheDocument();
    expect(screen.getByText(/48\.5%/)).toBeInTheDocument();
    expect(screen.getByText(/Confidence: high/i)).toBeInTheDocument();
    expect(screen.getByText(/Forecast Ledger/i)).toBeInTheDocument();
    expect(screen.getByText(/Weekly Intelligence Brief/i)).toBeInTheDocument();
    expect(screen.getByText(/Grounded summary\./i)).toBeInTheDocument();
  });
});

describe("CSV Ingestion Workflow (Upload, Mapping, Preview, Validation & Import Summary)", () => {
  it("previews an uploaded CSV, displays mapping & row errors, and completes import summary", async () => {
    const fetchMock = vi.spyOn(global, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/datasets")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.endsWith("/api/v1/ingest/csv/preview")) {
        return new Response(
          JSON.stringify({
            filename: "reviews.csv",
            file_size_bytes: 512,
            encoding_used: "utf-8",
            total_rows: 3,
            headers: ["review_text", "brand", "review_date"],
            detected_mapping: { content: "review_text", brand: "brand", timestamp: "review_date" },
            preview_rows: [
              { review_text: "Collar warped after wash", brand: "BrandX", review_date: "2026-11-20" },
            ],
            valid_row_count: 2,
            invalid_row_count: 1,
            exact_duplicate_count: 0,
            near_duplicate_candidate_count: 1,
            errors: [
              {
                row_number: 4,
                error_code: "missing_content",
                error_message: "Required content column 'review_text' is empty.",
                raw_row: {},
              },
            ],
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/v1/ingest/csv/import")) {
        return new Response(
          JSON.stringify({
            dataset_id: "ds-abc123",
            job_id: "job-xyz789",
            filename: "reviews.csv",
            status: "completed_with_errors",
            total_rows: 3,
            imported_count: 2,
            exact_duplicate_count: 0,
            near_duplicate_candidates: 1,
            rejected_count: 1,
            errors: [],
            created_at: "2026-12-01T16:00:00Z",
          }),
          { status: 200 }
        );
      }
      return new Response("Not Found", { status: 404 });
    });

    render(
      <WorkspaceProvider>
        <CsvIngestionPage />
      </WorkspaceProvider>
    );

    const fileInput = screen.getByLabelText(/Upload CSV file/i);
    const file = new File(["review_text,brand,review_date\nCollar warped,BrandX,2026-11-20"], "reviews.csv", {
      type: "text/csv",
    });
    fireEvent.change(fileInput, { target: { files: [file] } });

    await waitFor(() => {
      expect(screen.getByText("reviews.csv")).toBeInTheDocument();
      expect(screen.getByText(/Row 4 \[missing_content\]/i)).toBeInTheDocument();
    });

    const importBtn = screen.getByRole("button", { name: /Import 2 Valid Record/i });
    fireEvent.click(importBtn);

    await waitFor(() => {
      expect(screen.getByText(/Import Persisted: reviews\.csv/i)).toBeInTheDocument();
      expect(screen.getByText(/Dataset ds-abc123/i)).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalled();
  });
});

describe("Evidence Explorer & Operations Center Live Integration", () => {
  it("renders imported observations and filters in Evidence Explorer without faking empty states", async () => {
    vi.spyOn(global, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/observations")) {
        return new Response(
          JSON.stringify([
            {
              id: "obs-1",
              tenant_id: "demo-org-01",
              dataset_id: "ds-1",
              source_type: "csv_upload",
              source_name: "Reddit",
              source_record_id: null,
              original_url: "https://example.com/r/1",
              canonical_url: "https://example.com/r/1",
              content: "Moisturizer feels greasy",
              normalized_content: "Moisturizer feels greasy",
              content_hash: "abc123",
              language: "en",
              author_reference: null,
              published_at: "2026-11-20T00:00:00Z",
              collected_at: "2026-12-01T00:00:00Z",
              imported_at: "2026-12-01T00:00:00Z",
              product_category: "Barrier Moisturizers",
              brand_reference: "BrandA",
              product_reference: null,
              geography: "India",
              rating: 2,
              metadata: {},
              provenance: { origin: "csv_upload" },
              record_status: "IMPORTED",
              ingestion_status: "normalized",
              cluster_id: null,
              cluster_title: null,
              duplicate_candidate_count: 0,
              is_demo: false,
              created_at: "2026-12-01T00:00:00Z",
            },
          ]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <WorkspaceProvider>
        <EvidenceExplorerPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Moisturizer feels greasy")).toBeInTheDocument();
      expect(screen.getByText("Barrier Moisturizers")).toBeInTheDocument();
    });
  });

  it("displays accurate connector statuses and job retry controls in Operations Center", async () => {
    vi.spyOn(global, "fetch").mockImplementation(async () =>
      new Response(
        JSON.stringify({
          tenant_id: "demo-org-01",
          metrics: {
            total_observations: 12,
            processing_backlog: 2,
            pending_duplicate_reviews: 1,
            active_clusters: 3,
            retrieved_records: 15,
            imported_records: 12,
            duplicate_records: 2,
            rejected_records: 1,
            failed_jobs: 1,
          },
          connectors: [
            {
              connector_type: "reddit_api",
              display_name: "Reddit Official OAuth API",
              access_policy: "Official OAuth 2.0",
              status: "NOT_CONFIGURED",
              configured: false,
              required_env_vars: ["REDDIT_CLIENT_ID"],
              last_tested_at: null,
              last_synced_at: null,
              last_attempted_at: null,
              last_error: null,
              quota_info: {},
              description: "Reddit official API.",
            },
          ],
          recent_jobs: [
            {
              id: "job-fail-1",
              tenant_id: "demo-org-01",
              dataset_id: null,
              job_type: "connector_sync",
              source_type: "rss_feed",
              status: "failed",
              retrieved_count: 0,
              imported_count: 0,
              duplicate_count: 0,
              rejected_count: 0,
              retry_count: 0,
              max_retries: 3,
              error_message: "Feed returned HTTP 503",
              started_at: "2026-12-01T00:00:00Z",
              finished_at: "2026-12-01T00:00:02Z",
              created_at: "2026-12-01T00:00:00Z",
            },
          ],
          datasets: [],
        }),
        { status: 200 }
      )
    );

    render(
      <WorkspaceProvider>
        <OperationsCenterPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("NOT CONFIGURED")).toBeInTheDocument();
      expect(screen.getByText(/Feed returned HTTP 503/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Retry \(0\/3\)/i })).toBeInTheDocument();
    });
  });
});
