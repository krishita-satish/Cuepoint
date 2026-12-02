"use client";

import React from "react";
import { RotateCcw, Search } from "lucide-react";
import {
  GEOGRAPHY_OPTIONS,
  SOURCE_OPTIONS,
  TIME_PERIOD_OPTIONS,
  VERTICALS,
} from "@/lib/demo-data";
import type { IntelligenceFilters } from "@/lib/types";
import { Input } from "./ui/input";
import { Button } from "./ui/button";

interface FilterBarProps {
  filters: IntelligenceFilters;
  onChange: (next: IntelligenceFilters) => void;
  showStatusFilter?: boolean;
  showSearch?: boolean;
}

export const DEFAULT_FILTERS: IntelligenceFilters = {
  industry: "all",
  category: "all",
  geography: "All",
  source: "All",
  timePeriod: "all",
  segment: "All",
  status: "all",
  search: "",
};

const SEGMENT_OPTIONS = [
  "All",
  "Gen Z Streetwear Buyers",
  "Urban Commuters",
  "Petite & Tall Shoppers",
  "Oily / Humid-Climate Skincare Buyers",
  "Acne-Prone Retinoid Users",
  "Ingredient-Literate Skincare Buyers",
];

export function FilterBar({
  filters,
  onChange,
  showStatusFilter = true,
  showSearch = true,
}: FilterBarProps) {
  const selectedVertical = VERTICALS.find((v) => v.slug === filters.industry);
  const availableCategories: Array<{ slug: string; name: string }> = selectedVertical
    ? [...selectedVertical.categories]
    : VERTICALS.flatMap((v) => [...v.categories]);

  const update = (patch: Partial<IntelligenceFilters>) => {
    const next = { ...filters, ...patch };
    if (patch.industry !== undefined && patch.industry !== filters.industry) {
      next.category = "all";
    }
    onChange(next);
  };

  const hasActiveFilters =
    filters.industry !== "all" ||
    filters.category !== "all" ||
    filters.geography !== "All" ||
    filters.source !== "All" ||
    filters.timePeriod !== "all" ||
    filters.segment !== "All" ||
    filters.status !== "all" ||
    filters.search.trim().length > 0;

  return (
    <div className="rounded-lg border border-border bg-card p-3.5 shadow-[0_1px_2px_rgba(0,0,0,0.02)]">
      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        {showSearch && (
          <div className="relative sm:col-span-2 lg:col-span-2">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              aria-label="Search intelligence records"
              placeholder="Search problems, gaps, ingredients, fabrics..."
              value={filters.search}
              onChange={(e) => update({ search: e.target.value })}
              className="pl-8"
            />
          </div>
        )}

        <select
          aria-label="Filter by industry"
          value={filters.industry}
          onChange={(e) => update({ industry: e.target.value })}
          className="h-9 rounded-md border border-input bg-background px-2.5 text-xs font-medium text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
        >
          <option value="all">All Industries</option>
          {VERTICALS.map((v) => (
            <option key={v.slug} value={v.slug}>
              {v.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by product category"
          value={filters.category}
          onChange={(e) => update({ category: e.target.value })}
          className="h-9 rounded-md border border-input bg-background px-2.5 text-xs font-medium text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
        >
          <option value="all">All Categories</option>
          {availableCategories.map((c) => (
            <option key={c.slug} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by geography"
          value={filters.geography}
          onChange={(e) => update({ geography: e.target.value })}
          className="h-9 rounded-md border border-input bg-background px-2.5 text-xs font-medium text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
        >
          {GEOGRAPHY_OPTIONS.map((g) => (
            <option key={g} value={g}>
              {g === "All" ? "All Geographies" : g}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by source"
          value={filters.source}
          onChange={(e) => update({ source: e.target.value })}
          className="h-9 rounded-md border border-input bg-background px-2.5 text-xs font-medium text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
        >
          {SOURCE_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s === "All" ? "All Sources" : s}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by time period"
          value={filters.timePeriod}
          onChange={(e) => update({ timePeriod: e.target.value })}
          className="h-9 rounded-md border border-input bg-background px-2.5 text-xs font-medium text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
        >
          {TIME_PERIOD_OPTIONS.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by consumer segment"
            value={filters.segment}
            onChange={(e) => update({ segment: e.target.value })}
            className="h-8 rounded-md border border-input bg-background px-2.5 text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
          >
            {SEGMENT_OPTIONS.map((seg) => (
              <option key={seg} value={seg}>
                {seg === "All" ? "All Consumer Segments" : seg}
              </option>
            ))}
          </select>

          {showStatusFilter && (
            <select
              aria-label="Filter by opportunity status"
              value={filters.status}
              onChange={(e) => update({ status: e.target.value })}
              className="h-8 rounded-md border border-input bg-background px-2.5 text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
            >
              <option value="all">All Opportunity Statuses</option>
              <option value="detected">Detected</option>
              <option value="under_review">Under Review</option>
              <option value="validating">Validating</option>
              <option value="validated">Validated</option>
              <option value="deprioritized">Deprioritized</option>
            </select>
          )}
        </div>

        {hasActiveFilters && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onChange(DEFAULT_FILTERS)}
            className="h-8 text-xs text-muted-foreground"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset filters
          </Button>
        )}
      </div>
    </div>
  );
}
