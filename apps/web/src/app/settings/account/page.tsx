"use client";

import React from "react";
import Link from "next/link";
import { Check, CreditCard } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useWorkspace } from "@/lib/workspace-context";

const PLANS = [
  {
    code: "starter",
    name: "Founder / Indie Brand",
    price: "$0 / mo",
    current: true,
    description: "Zero-cost development & validation tier for early D2C teams.",
    features: [
      "Fashion & Beauty labeled demo intelligence",
      "CSV uploads up to 5,000 rows / month",
      "Transparent 7-dimension Opportunity Radar",
      "Product Validation Lab manual tracking",
    ],
  },
  {
    code: "growth",
    name: "Product Team",
    price: "$149 / mo",
    current: false,
    description: "For scaling D2C brands running continuous signal ingestion.",
    features: [
      "Reddit Official API, YouTube & RSS connectors",
      "Semantic embedding clustering (50k obs/mo)",
      "Grounded AI Market Research Assistant",
      "Exportable PDF Intelligence Briefings",
    ],
  },
  {
    code: "enterprise",
    name: "Research & Multi-Brand",
    price: "$499 / mo",
    current: false,
    description: "For retail groups, agencies, and multi-vertical consumer research teams.",
    features: [
      "Custom industry taxonomies & vertical setup",
      "Up to 30 seats with organization RBAC",
      "Dedicated connectors & API access",
      "Audit logs & SLA support",
    ],
  },
];

export default function AccountSettingsPage() {
  const { user, theme, toggleTheme } = useWorkspace();

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
            Account &amp; Subscription
          </span>
          <h1 className="mt-1 font-serif text-3xl font-medium tracking-tight">
            Account &amp; Plan Settings
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage session credentials, display preferences, and subscription tiers. No payment
            details are required to run Meridian locally.
          </p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Active Session &amp; Preferences</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-4 text-sm">
            <div>
              <div className="font-medium">{user?.fullName || "Not signed in"}</div>
              <div className="text-xs text-muted-foreground">
                {user?.email || "Use Auth to establish a Supabase or Local Demo session"}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={toggleTheme}>
                Theme: {theme === "light" ? "Light Editorial" : "Dark Terminal"}
              </Button>
              <Link href="/auth">
                <Button variant="outline" size="sm">
                  Switch Account
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>

        <div className="grid gap-4 lg:grid-cols-3">
          {PLANS.map((plan) => (
            <Card key={plan.code} className={plan.current ? "border-primary" : ""}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">{plan.name}</CardTitle>
                  {plan.current && <Badge variant="positive">Active</Badge>}
                </div>
                <div className="font-mono text-2xl font-semibold">{plan.price}</div>
                <CardDescription>{plan.description}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <ul className="space-y-1.5 text-xs text-muted-foreground">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-start gap-2">
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
                <Button
                  variant={plan.current ? "secondary" : "outline"}
                  size="sm"
                  className="w-full"
                  disabled={plan.current}
                >
                  <CreditCard className="h-3.5 w-3.5" />
                  {plan.current ? "Current Plan" : "Billing Activates in Phase 5"}
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
