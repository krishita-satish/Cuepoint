import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { WorkspaceProvider } from "@/lib/workspace-context";
import ProblemsExplorerPage from "@/app/problems/page";
import OperationsCenterPage from "@/app/operations/page";
import ReportsPage from "@/app/reports/page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/problems",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useParams: () => ({ id: "fct-1" }),
}));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

describe("Cuepoint Phase 3.1 Hardening UI Integration", () => {
  it("surfaces explicit 401 permission-denied error on Reports page and forwards session Bearer token", async () => {
    window.sessionStorage.setItem("cuepoint_api_token", "session-token-xyz");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Invalid or missing Bearer authorization token." }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(
      <WorkspaceProvider>
        <ReportsPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain("Permission denied (HTTP 401)");
    });
    expect(fetchSpy).toHaveBeenCalled();
    const init = fetchSpy.mock.calls[0][1] as RequestInit;
    const hdrs = init?.headers as Record<string, string>;
    expect(hdrs.Authorization).toBe("Bearer session-token-xyz");
  });

  it("surfaces explicit 503 database unavailable error on Problems page without silently swallowing it", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ detail: "DB_PROVIDER=postgres is explicitly configured, but DATABASE_URL is missing." }),
        { status: 503, headers: { "Content-Type": "application/json" } }
      )
    );

    render(
      <WorkspaceProvider>
        <ProblemsExplorerPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain("Service unavailable (HTTP 503)");
    });
  });

  it("archives a live classification cleanly via DELETE /api/v1/classifications/:id", async () => {
    let archived = false;
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/api/v1/classifications/cls-live-1") && init?.method === "DELETE") {
        archived = true;
        return new Response(JSON.stringify({ archived: true, id: "cls-live-1" }), { status: 200 });
      }
      if (url.includes("/api/v1/classifications")) {
        return new Response(
          JSON.stringify(
            archived
              ? []
              : [
                  {
                    id: "cls-live-1",
                    tenant_id: "demo-org-01",
                    cluster_id: null,
                    classification_label: "Humid SPF Pilling",
                    industry_category: "Beauty & Skincare",
                    product_category: "Sunscreens & Daily SPF",
                    consumer_problem: "Sunscreen pills over serums.",
                    consumer_need: "Clean layering SPF.",
                    severity: "high",
                    frequency_count: 5,
                    recurrence_summary: "5 observations",
                    emotional_intensity: "high",
                    existing_workaround: "Blotting",
                    unmet_need: "Zero-pill UV filter",
                    explicit_purchase_intent: true,
                    purchase_intent_evidence: "Would pay",
                    customer_segment: "Daily SPF Users",
                    geography: "US",
                    commercial_relevance: 81,
                    explanation: "Verified cluster",
                    supporting_observation_ids: ["obs-1"],
                    evidence_excerpts: [],
                    confidence_score: 0.78,
                    confidence_label: "medium",
                    model_provider: "deterministic",
                    model_name: "cuepoint-rule-engine",
                    model_version: "3.1",
                    limitations: "Sample limited",
                    review_status: "pending_review",
                    record_status: "ANALYZED",
                    processed_at: "2026-12-01T00:00:00Z",
                  },
                ]
          ),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <WorkspaceProvider>
        <ProblemsExplorerPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Humid SPF Pilling")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Archive$/i }));

    await waitFor(() => {
      expect(screen.queryByText("Humid SPF Pilling")).not.toBeInTheDocument();
    });
    expect(
      fetchSpy.mock.calls.some(
        ([u, i]) => String(u).includes("/api/v1/classifications/cls-live-1") && i?.method === "DELETE"
      )
    ).toBe(true);
  });

  it("renders rate-limiter status and tenant audit log entries on Operations Center", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/operations/overview")) {
        return new Response(
          JSON.stringify({
            tenant_id: "demo-org-01",
            metrics: {
              total_observations: 12,
              processing_backlog: 0,
              pending_duplicate_reviews: 0,
              active_clusters: 2,
              retrieved_records: 12,
              imported_records: 12,
              duplicate_records: 0,
              rejected_records: 0,
              failed_jobs: 0,
            },
            connectors: [],
            recent_jobs: [],
            datasets: [],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/system/health")) {
        return new Response(
          JSON.stringify({
            database: {
              provider: "sqlite",
              status: "LOCAL_FALLBACK",
              pgvector_available: false,
              is_production_postgres: false,
              details: "Local SQLite",
            },
            llm: {
              provider: "deterministic",
              model: "cuepoint-rule-engine-v3.1",
              status: "DETERMINISTIC_LOCAL",
              external_llm_enabled: false,
              message: "Deterministic engine",
            },
            embeddings: {
              provider: "local_tfidf",
              model_name: "cuepoint-local-ngram",
              model_version: "1.0",
              dimensions: 128,
            },
            rate_limiter: { backend: "sqlite", redis_required: false },
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/audit-logs")) {
        return new Response(
          JSON.stringify([
            {
              id: "aud-1",
              tenant_id: "demo-org-01",
              actor_id: "demo-user-local",
              action: "archive_classification",
              resource_type: "problem_classification",
              resource_id: "cls-live-1",
              details: {},
              created_at: "2026-12-01T10:15:00Z",
            },
          ]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <WorkspaceProvider>
        <OperationsCenterPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Rate limiter: sqlite/i)).toBeInTheDocument();
      expect(screen.getByText(/Recent Workspace Audit Trail \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText("archive_classification")).toBeInTheDocument();
    });
  });
});
