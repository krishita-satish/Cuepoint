"use client";

import React, { useState } from "react";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { VERTICALS } from "@/lib/demo-data";
import { useWorkspace } from "@/lib/workspace-context";

export default function OrganizationSettingsPage() {
  const { organization, saveOrganizationProfile } = useWorkspace();
  const [name, setName] = useState(organization?.name || "");
  const [industry, setIndustry] = useState(organization?.primaryIndustrySlug || "all");
  const [geos, setGeos] = useState((organization?.targetGeographies || []).join(", "));
  const [savedNotice, setSavedNotice] = useState(false);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    saveOrganizationProfile({
      id: organization?.id || "demo-org-01",
      name: name.trim() || "Meridian Workspace",
      primaryIndustrySlug: industry,
      targetCategories: organization?.targetCategories || [],
      targetGeographies: geos
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      trackedCompetitors: organization?.trackedCompetitors || [],
      onboardingCompleted: true,
    });
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 3000);
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
            Workspace Administration
          </span>
          <h1 className="mt-1 font-serif text-3xl font-medium tracking-tight">
            Organization Settings
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage brand profile, vertical defaults, and Row Level Security tenant boundaries.
          </p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Organization Profile</CardTitle>
            <CardDescription>
              Updates apply to default dashboard scoping and opportunity commercial-relevance
              weighting.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSave} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-medium">Organization Name</label>
                <Input value={name} onChange={(e) => setName(e.target.value)} required />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium">Primary Vertical</label>
                <select
                  value={industry}
                  onChange={(e) => setIndustry(e.target.value)}
                  className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                >
                  <option value="all">All Verticals</option>
                  {VERTICALS.map((v) => (
                    <option key={v.slug} value={v.slug}>
                      {v.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium">Target Geographies (comma-separated)</label>
                <Input value={geos} onChange={(e) => setGeos(e.target.value)} />
              </div>

              <div className="flex items-center justify-between pt-2">
                {savedNotice ? (
                  <span className="flex items-center gap-1.5 text-xs text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="h-4 w-4" /> Settings saved
                  </span>
                ) : (
                  <span />
                )}
                <Button type="submit">Save Organization Settings</Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Tenant Isolation &amp; Privacy Guardrails</CardTitle>
              <Badge variant="positive">RLS Schema Ready</Badge>
            </div>
          </CardHeader>
          <CardContent className="flex items-start gap-2.5 text-xs text-muted-foreground">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
            <span>
              PostgreSQL Row Level Security policies in{" "}
              <code className="font-mono">0002_rls_policies.sql</code> isolate uploaded CSV
              datasets, saved opportunities, validation experiments, and AI research conversations
              strictly by <code className="font-mono">organization_id</code>.
            </span>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
