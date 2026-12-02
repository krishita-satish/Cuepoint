"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Check } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { DemoDataBadge } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { GEOGRAPHY_OPTIONS, VERTICALS } from "@/lib/demo-data";
import { useWorkspace } from "@/lib/workspace-context";

const BUSINESS_TYPES = [
  "Independent Fashion / Streetwear Brand",
  "Beauty & Skincare Startup",
  "D2C Lifestyle / Consumer Brand",
  "Product Development / Research Team",
  "Agency / Market Researcher",
];

const DECISION_GOALS = [
  "Identify next hero SKU to develop",
  "Fix recurring quality or fit complaints",
  "Spot competitor product weaknesses",
  "Validate concepts before manufacturing",
];

export default function OnboardingPage() {
  const router = useRouter();
  const { organization, saveOrganizationProfile } = useWorkspace();

  const [brandName, setBrandName] = useState(organization?.name || "");
  const [businessType, setBusinessType] = useState(BUSINESS_TYPES[0]);
  const [primaryVertical, setPrimaryVertical] = useState(
    organization?.primaryIndustrySlug && organization.primaryIndustrySlug !== "all"
      ? organization.primaryIndustrySlug
      : "fashion-streetwear"
  );
  const [selectedGeos, setSelectedGeos] = useState<string[]>(
    organization?.targetGeographies || ["India", "United States"]
  );
  const [selectedDecisions, setSelectedDecisions] = useState<string[]>([DECISION_GOALS[0]]);
  const [firstFocus, setFirstFocus] = useState("heavyweight-essentials");

  const activeVerticalObj = VERTICALS.find((v) => v.slug === primaryVertical) || VERTICALS[0];

  const toggle = (list: string[], value: string, setter: (next: string[]) => void) => {
    setter(list.includes(value) ? list.filter((x) => x !== value) : [...list, value]);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    saveOrganizationProfile({
      id: organization?.id || "demo-org-01",
      name: brandName.trim() || `${businessType} Workspace`,
      primaryIndustrySlug: primaryVertical,
      targetCategories: [firstFocus],
      targetGeographies: selectedGeos.length > 0 ? selectedGeos : ["India"],
      trackedCompetitors: organization?.trackedCompetitors || [],
      onboardingCompleted: true,
    });
    router.push("/dashboard");
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Cuepoint Workspace Setup · Under 60 Seconds
            </span>
            <DemoDataBadge label="NO EXTERNAL KEYS REQUIRED" />
          </div>
          <h1 className="font-display text-3xl font-semibold tracking-tight sm:text-4xl">
            Tailor your intelligence terminal
          </h1>
          <p className="text-sm text-muted-foreground">
            Answer four short questions to calibrate your Cuepoint briefing immediately—connect live
            CSV or API sources whenever you are ready.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle>1. What describes your business?</CardTitle>
              <CardDescription>Sets your workspace name and primary vertical lens.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Input
                aria-label="Brand or workspace name"
                placeholder="Brand or team name (e.g., Atelier & Form)"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                required
              />
              <div className="flex flex-wrap gap-2">
                {BUSINESS_TYPES.map((type) => (
                  <button
                    key={type}
                    type="button"
                    onClick={() => setBusinessType(type)}
                    className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors duration-150 ${
                      businessType === type
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-background hover:bg-elevated"
                    }`}
                  >
                    {type}
                  </button>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>2. Which markets do you monitor?</CardTitle>
              <CardDescription>Select target verticals and geographies.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-3">
                {VERTICALS.map((v) => {
                  const selected = primaryVertical === v.slug;
                  return (
                    <button
                      key={v.slug}
                      type="button"
                      onClick={() => {
                        setPrimaryVertical(v.slug);
                        setFirstFocus(v.categories[0].slug);
                      }}
                      className={`rounded-lg border p-3.5 text-left transition-colors duration-150 ${
                        selected
                          ? "border-primary bg-primary/5"
                          : "border-border bg-background hover:border-foreground/30"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold">{v.name}</span>
                        {selected && <Check className="h-4 w-4 text-primary" />}
                      </div>
                      <p className="mt-1 text-[11px] text-muted-foreground">{v.description}</p>
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap gap-2">
                {GEOGRAPHY_OPTIONS.filter((g) => g !== "All").map((geo) => {
                  const active = selectedGeos.includes(geo);
                  return (
                    <button
                      key={geo}
                      type="button"
                      onClick={() => toggle(selectedGeos, geo, setSelectedGeos)}
                      className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors duration-150 ${
                        active
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border bg-background hover:bg-elevated"
                      }`}
                    >
                      {geo}
                    </button>
                  );
                })}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>3. Which decisions do you need to make?</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {DECISION_GOALS.map((goal) => {
                const active = selectedDecisions.includes(goal);
                return (
                  <button
                    key={goal}
                    type="button"
                    onClick={() => toggle(selectedDecisions, goal, setSelectedDecisions)}
                    className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors duration-150 ${
                      active
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-background hover:bg-elevated"
                    }`}
                  >
                    {goal}
                  </button>
                );
              })}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>4. What is your first intelligence focus?</CardTitle>
              <CardDescription>
                Choose your initial category slice—you can expand or upload CSV datasets anytime.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                {activeVerticalObj.categories.map((cat) => (
                  <button
                    key={cat.slug}
                    type="button"
                    onClick={() => setFirstFocus(cat.slug)}
                    className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors duration-150 ${
                      firstFocus === cat.slug
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-background hover:bg-elevated"
                    }`}
                  >
                    {cat.name}
                  </button>
                ))}
              </div>
              <div className="flex justify-end border-t border-border pt-4">
                <Button type="submit">
                  Enter Cuepoint Briefing
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </CardContent>
          </Card>
        </form>
      </div>
    </AppShell>
  );
}
