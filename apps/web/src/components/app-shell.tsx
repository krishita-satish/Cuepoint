"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  Bookmark,
  Building2,
  Compass,
  CreditCard,
  Database,
  FileBarChart2,
  FileSearch,
  FlaskConical,
  Gauge,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Radar,
  Sun,
  TrendingUp,
  Upload,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace-context";
import { ProvenanceBanner } from "./provenance-banner";
import { Button } from "./ui/button";
import { DemoDataBadge } from "./cuepoint";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Intelligence",
    items: [
      { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { href: "/evidence", label: "Evidence Explorer", icon: FileSearch },
      { href: "/problems", label: "Consumer Insights", icon: AlertTriangle },
      { href: "/demand", label: "Emerging Trends", icon: TrendingUp },
      { href: "/opportunities", label: "Opportunity Radar", icon: Radar },
      { href: "/forecasts", label: "Forecast Ledger", icon: Compass },
      { href: "/competitors", label: "Competitor Gaps", icon: Activity },
    ],
  },
  {
    title: "Signal Pipelines",
    items: [
      { href: "/ingest", label: "CSV Ingestion", icon: Upload },
      { href: "/sources", label: "Source Connectors", icon: Database },
      { href: "/operations", label: "Operations Center", icon: Gauge },
    ],
  },
  {
    title: "Research & Validation",
    items: [
      { href: "/validation", label: "Validation Lab", icon: FlaskConical },
      { href: "/assistant", label: "Ask Cuepoint", icon: MessageSquareText },
      { href: "/reports", label: "Intelligence Reports", icon: FileBarChart2 },
      { href: "/saved", label: "Saved Research", icon: Bookmark },
    ],
  },
  {
    title: "Workspace",
    items: [
      { href: "/settings/organization", label: "Organization", icon: Building2 },
      { href: "/settings/account", label: "Account & Plan", icon: CreditCard },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, organization, savedOpportunityIds, theme, toggleTheme, signOut, isDemoDataMode } =
    useWorkspace();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const handleSignOut = async () => {
    await signOut();
    router.push("/auth");
  };

  const renderSidebarContent = (isCompact: boolean) => (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center justify-between border-b border-border px-4">
        <Link href="/dashboard" className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
            <Compass className="h-4 w-4" />
          </div>
          {!isCompact && (
            <div className="flex flex-col">
              <span className="font-display text-base font-semibold leading-none tracking-tight">
                Cuepoint
              </span>
              <span className="mt-0.5 font-mono text-[9px] uppercase tracking-widest text-evidence">
                Evidence for what&apos;s next
              </span>
            </div>
          )}
        </Link>
        <button
          type="button"
          className="hidden rounded p-1 text-muted-foreground transition-colors duration-150 hover:bg-accent lg:inline-flex"
          onClick={() => setCollapsed((c) => !c)}
          aria-label={isCompact ? "Expand sidebar" : "Collapse sidebar"}
          title={isCompact ? "Expand sidebar" : "Collapse sidebar"}
        >
          {isCompact ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
        </button>
        <button
          type="button"
          className="rounded p-1 text-muted-foreground hover:bg-accent lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {!isCompact && (
        <div className="border-b border-border px-4 py-3">
          <div className="font-mono text-[10px] uppercase tracking-wider text-evidence">
            Workspace Tenant
          </div>
          <div className="mt-0.5 truncate text-xs font-medium text-foreground">
            {organization?.name || "Atelier & Form Studio"}
          </div>
          <div className="mt-1.5 flex items-center gap-2">
            {isDemoDataMode ? (
              <DemoDataBadge label="DEMO FALLBACK" />
            ) : (
              <span className="rounded border border-signal/35 bg-signal/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-signal">
                LIVE DB
              </span>
            )}
            {!organization?.onboardingCompleted && (
              <Link
                href="/onboarding"
                className="text-[11px] font-medium text-primary underline underline-offset-2"
              >
                Setup
              </Link>
            )}
          </div>
        </div>
      )}

      <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4" aria-label="Cuepoint Navigation">
        {NAV_GROUPS.map((group) => (
          <div key={group.title}>
            {!isCompact && (
              <div className="mb-1.5 px-2 font-mono text-[10px] font-semibold uppercase tracking-widest text-evidence">
                {group.title}
              </div>
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const isActive =
                  pathname === item.href ||
                  (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`));
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      title={isCompact ? item.label : undefined}
                      className={cn(
                        "flex items-center justify-between rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors duration-150",
                        isActive
                          ? "bg-primary/10 text-primary"
                          : "text-muted-foreground hover:bg-elevated hover:text-foreground"
                      )}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 shrink-0" />
                        {!isCompact && <span>{item.label}</span>}
                      </span>
                      {!isCompact && item.href === "/saved" && savedOpportunityIds.length > 0 && (
                        <span className="rounded bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-foreground tabular-nums">
                          {savedOpportunityIds.length}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="border-t border-border p-3">
        {user ? (
          <div className="flex items-center justify-between gap-2">
            {!isCompact && (
              <div className="min-w-0">
                <div className="truncate text-xs font-medium">{user.fullName}</div>
                <div className="truncate text-[11px] text-muted-foreground">{user.email}</div>
              </div>
            )}
            <Button
              variant="ghost"
              size="icon"
              onClick={handleSignOut}
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </Button>
          </div>
        ) : (
          <Link href="/auth" className="block">
            <Button variant="outline" size="sm" className="w-full">
              {isCompact ? "In" : "Sign In"}
            </Button>
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar (260px expanded, 68px collapsed) */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-30 hidden border-r border-border bg-card transition-[width] duration-200 lg:block",
          collapsed ? "w-[68px]" : "w-[260px]"
        )}
      >
        {renderSidebarContent(collapsed)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/45"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-[264px] border-r border-border bg-card">
            {renderSidebarContent(false)}
          </aside>
        </div>
      )}

      {/* Main Content Column */}
      <div
        className={cn(
          "flex min-h-screen flex-col transition-[padding] duration-200",
          collapsed ? "lg:pl-[68px]" : "lg:pl-[260px]"
        )}
      >
        <ProvenanceBanner />
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-border bg-background/95 px-4 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-md p-1.5 text-muted-foreground hover:bg-elevated lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="hidden font-mono text-[11px] uppercase tracking-wider text-evidence sm:inline">
              Cuepoint · Evidence-First Consumer Intelligence Terminal
            </span>
          </div>

          <div className="flex items-center gap-2">
            <Link href="/evidence">
              <Button variant="ghost" size="sm" className="hidden text-xs sm:inline-flex">
                Evidence
              </Button>
            </Link>
            <Link href="/operations">
              <Button variant="ghost" size="sm" className="hidden text-xs sm:inline-flex">
                Operations
              </Button>
            </Link>
            <Link href="/onboarding">
              <Button variant="ghost" size="sm" className="text-xs">
                Onboarding
              </Button>
            </Link>
            <Button
              variant="outline"
              size="icon"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
              title={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
            >
              {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
