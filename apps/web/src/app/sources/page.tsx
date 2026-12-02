"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Database, Gauge, Lock, ShieldCheck, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { SourceStatus } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchOperationsOverview, testConnector, type ConnectorDescriptor } from "@/lib/signal-api";
import { useWorkspace } from "@/lib/workspace-context";

const FALLBACK_CONNECTORS: ConnectorDescriptor[] = [
  {
    connector_type: "rss_feed",
    display_name: "Public RSS / Atom Feeds",
    access_policy: "Open Permitted Syndication",
    status: "READY",
    configured: true,
    required_env_vars: [],
    last_tested_at: null,
    last_synced_at: null,
    last_attempted_at: null,
    last_error: null,
    quota_info: {},
    description:
      "Retrieves permitted public editorial & community RSS/Atom feeds with SSRF protection, redirect validation, and size caps.",
  },
  {
    connector_type: "reddit_api",
    display_name: "Reddit Official OAuth API",
    access_policy: "Official OAuth 2.0 API",
    status: "NOT_CONFIGURED",
    configured: false,
    required_env_vars: ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"],
    last_tested_at: null,
    last_synced_at: null,
    last_attempted_at: null,
    last_error: null,
    quota_info: {},
    description:
      "Ingests public subreddit discussions and permitted comments under official OAuth rate limits.",
  },
  {
    connector_type: "youtube_api",
    display_name: "YouTube Data API v3",
    access_policy: "Official Google Data API v3",
    status: "NOT_CONFIGURED",
    configured: false,
    required_env_vars: ["YOUTUBE_API_KEY"],
    last_tested_at: null,
    last_synced_at: null,
    last_attempted_at: null,
    last_error: null,
    quota_info: {},
    description:
      "Retrieves public video metadata and permitted comment threads with daily quota tracking.",
  },
  {
    connector_type: "google_trends",
    display_name: "Google Trends (Permitted Provider Adapter)",
    access_policy: "Permitted API / Licensed Export Only",
    status: "NOT_CONFIGURED",
    configured: false,
    required_env_vars: ["GOOGLE_TRENDS_PROVIDER_API_KEY"],
    last_tested_at: null,
    last_synced_at: null,
    last_attempted_at: null,
    last_error: null,
    quota_info: {},
    description:
      "Extensible provider adapter. Unofficial scraping is intentionally disabled; attach a permitted provider or upload CSV exports.",
  },
];

export default function DataSourcesPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [connectors, setConnectors] = useState<ConnectorDescriptor[]>(FALLBACK_CONNECTORS);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const overview = await fetchOperationsOverview(tenantId, userId);
      setConnectors(overview.connectors);
    } catch {
      // Keep honest NOT_CONFIGURED fallback descriptors without faking connectivity
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleTest = async (connectorType: string) => {
    setNotice(null);
    try {
      const res = await testConnector(tenantId, connectorType, {}, userId);
      setNotice(`[${connectorType}] ${res.status}: ${res.message}`);
      await load();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Connectivity check failed.");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Module B · Permitted Source Connectors
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Data Source Integrations
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Cuepoint connects solely to permitted APIs, open RSS/Atom syndication, and
              customer-uploaded CSV datasets. Unconfigured connectors are explicitly marked NOT
              CONFIGURED.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/operations">
              <Button variant="outline" size="sm">
                <Gauge className="h-3.5 w-3.5" />
                Operations Center
              </Button>
            </Link>
            <Link href="/ingest">
              <Button size="sm">
                <Upload className="h-3.5 w-3.5" />
                Upload CSV Dataset
              </Button>
            </Link>
          </div>
        </div>

        <Card className="border-primary/25 bg-primary/5">
          <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4 text-xs">
            <div className="flex items-start gap-2.5">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
              <div>
                <div className="font-semibold text-foreground">
                  Server-Side Secrets &amp; Honest Connectivity Policy
                </div>
                <p className="mt-0.5 text-muted-foreground">
                  Credentials live strictly in server environment variables (never in browser code).
                  Unavailable connectors never fabricate a successful test.
                </p>
              </div>
            </div>
            <Link href="/operations" className="font-medium text-primary hover:underline">
              Run RSS Sync →
            </Link>
          </CardContent>
        </Card>

        {notice && (
          <div className="rounded-lg border border-border bg-elevated px-4 py-3 font-mono text-xs text-foreground">
            {notice}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          {connectors.map((conn) => (
            <Card key={conn.connector_type}>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Database className="h-4 w-4 text-primary" />
                    <CardTitle className="text-base">{conn.display_name}</CardTitle>
                  </div>
                  <SourceStatus status={conn.status} />
                </div>
                <CardDescription>{conn.description}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
                  <span className="flex items-center gap-1 text-muted-foreground">
                    <CheckCircle2 className="h-3.5 w-3.5 text-signal" />
                    {conn.access_policy}
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleTest(conn.connector_type)}
                  >
                    Test Connectivity
                  </Button>
                </div>

                {conn.required_env_vars.length > 0 && (
                  <div className="flex items-center gap-1.5 rounded bg-elevated px-2.5 py-1.5 font-mono text-[10px] text-evidence">
                    <Lock className="h-3 w-3 shrink-0" />
                    Server env: {conn.required_env_vars.join(", ")}
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
