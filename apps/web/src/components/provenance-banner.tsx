"use client";

import Link from "next/link";
import { Database, ShieldAlert } from "lucide-react";
import { useWorkspace } from "@/lib/workspace-context";

export function ProvenanceBanner() {
  const { isDemoDataMode } = useWorkspace();

  if (!isDemoDataMode) {
    return (
      <div
        role="status"
        data-testid="provenance-banner"
        className="flex flex-wrap items-center justify-between gap-2 border-b border-signal/30 bg-signal/5 px-4 py-1.5 text-xs text-signal"
      >
        <div className="flex items-center gap-2">
          <Database className="h-3.5 w-3.5 shrink-0" />
          <span className="font-mono text-[11px] font-semibold uppercase tracking-wider">
            CONNECTED WORKSPACE
          </span>
          <span className="text-muted-foreground">
            Every Cuepoint record retains its exact status: DEMO, IMPORTED, OBSERVED, ANALYZED, or
            VALIDATED.
          </span>
        </div>
        <Link href="/operations" className="font-medium underline underline-offset-4 hover:opacity-80">
          Operations Center
        </Link>
      </div>
    );
  }

  return (
    <div
      role="status"
      data-testid="provenance-banner"
      className="flex flex-wrap items-center justify-between gap-2 border-b border-warning/30 bg-warning/10 px-4 py-1.5 text-xs text-warning"
    >
      <div className="flex items-center gap-2">
        <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
        <span className="font-mono text-[11px] font-semibold uppercase tracking-wider">
          DEMONSTRATION DATASET
        </span>
        <span className="text-foreground/80">
          Sample fashion &amp; beauty intelligence is clearly labeled DEMO — never live verified
          telemetry. Upload a real CSV or sync a permitted RSS feed to ingest IMPORTED / OBSERVED
          records.
        </span>
      </div>
      <div className="flex items-center gap-3">
        <Link href="/ingest" className="font-medium underline underline-offset-4 hover:opacity-80">
          Upload CSV
        </Link>
        <Link href="/evidence" className="font-medium underline underline-offset-4 hover:opacity-80">
          Evidence Explorer
        </Link>
        <Link href="/operations" className="font-medium underline underline-offset-4 hover:opacity-80">
          Operations
        </Link>
      </div>
    </div>
  );
}
