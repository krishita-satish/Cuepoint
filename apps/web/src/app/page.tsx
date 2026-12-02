import Link from "next/link";
import {
  ArrowRight,
  Compass,
  Database,
  FileSearch,
  FlaskConical,
  Layers,
  Radar,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  ConfidencePill,
  DemoDataBadge,
  EvidenceSnippet,
  MomentumBadge,
} from "@/components/cuepoint";
import { DEMO_OPPORTUNITIES, DEMO_PROBLEMS, DEMO_TRENDS } from "@/lib/demo-data";

export default function LandingPage() {
  const featuredTrends = DEMO_TRENDS.slice(0, 2);
  const featuredEvidence = DEMO_PROBLEMS[0].supportingObservations.slice(0, 2);
  const topOpportunity = DEMO_OPPORTUNITIES[0];

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-border bg-background/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 sm:px-8">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <Compass className="h-4 w-4" />
            </div>
            <div>
              <div className="font-display text-lg font-semibold leading-none tracking-tight">
                Cuepoint
              </div>
              <div className="mt-0.5 font-mono text-[9px] uppercase tracking-widest text-evidence">
                Evidence for what&apos;s next.
              </div>
            </div>
          </Link>

          <nav className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
            <a href="#preview" className="transition-colors duration-150 hover:text-foreground">
              Live Sample
            </a>
            <a href="#principles" className="transition-colors duration-150 hover:text-foreground">
              Principles
            </a>
            <Link href="/evidence" className="transition-colors duration-150 hover:text-foreground">
              Evidence Explorer
            </Link>
            <Link href="/dashboard" className="transition-colors duration-150 hover:text-foreground">
              Terminal
            </Link>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link href="/auth">
              <Button variant="ghost" size="sm">
                Sign In
              </Button>
            </Link>
            <Link href="/auth">
              <Button size="sm">
                Start free
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="border-b border-border">
        <div className="mx-auto max-w-[1440px] px-4 py-16 sm:px-8 lg:py-24">
          <div className="max-w-3xl space-y-6">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-border bg-elevated px-2.5 py-0.5 font-mono text-[11px] uppercase tracking-wider text-evidence">
                Consumer &amp; Product Opportunity Intelligence
              </span>
              <DemoDataBadge />
            </div>

            <h1 className="font-display text-4xl font-semibold tracking-tight text-foreground sm:text-6xl lg:text-[64px] lg:leading-[1.04]">
              See the shift before the market does.
            </h1>

            <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              Evidence-backed cultural and consumer intelligence for fashion, beauty, and consumer
              brands.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link href="/auth">
                <Button size="lg">
                  Start free
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/reports">
                <Button variant="outline" size="lg">
                  See a sample intelligence report
                </Button>
              </Link>
            </div>

            <div className="grid gap-4 border-t border-border pt-6 text-xs text-muted-foreground sm:grid-cols-3">
              <div className="flex items-start gap-2">
                <FileSearch className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                <span>
                  <strong className="text-foreground">Evidence before interpretation.</strong> Every
                  signal links back to canonical observations and source provenance.
                </span>
              </div>
              <div className="flex items-start gap-2">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-signal" />
                <span>
                  <strong className="text-foreground">Honest uncertainty.</strong> No fabricated
                  TAMs, fake accuracy stats, or opaque AI confidence claims.
                </span>
              </div>
              <div className="flex items-start gap-2">
                <Database className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                <span>
                  <strong className="text-foreground">Permitted sources only.</strong> CSV uploads,
                  SSRF-protected RSS feeds, and official Reddit/YouTube APIs.
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Realistic Product Preview */}
      <section id="preview" className="border-b border-border bg-elevated/50 py-16">
        <div className="mx-auto max-w-[1440px] px-4 sm:px-8">
          <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
            <div>
              <div className="font-mono text-[11px] uppercase tracking-widest text-evidence">
                Terminal Preview
              </div>
              <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight sm:text-3xl">
                Traceable consumer signals, never black-box summaries
              </h2>
            </div>
            <DemoDataBadge label="DEMONSTRATION DATA — SAMPLE RECORDS ONLY" />
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Left 7 cols: Trends + Evidence Snippets */}
            <div className="space-y-4 lg:col-span-7">
              <div className="grid gap-4 sm:grid-cols-2">
                {featuredTrends.map((trend) => (
                  <Link
                    key={trend.id}
                    href={`/demand/${trend.id}`}
                    className="group rounded-lg border border-border bg-card p-5 transition-colors duration-150 hover:border-primary/40"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                        {trend.categoryName}
                      </span>
                      <MomentumBadge momentumPct={trend.momentumPct} stage={trend.stage} />
                    </div>
                    <h3 className="mt-2 font-display text-base font-semibold leading-snug group-hover:text-primary">
                      {trend.title}
                    </h3>
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                      <ConfidencePill confidence={trend.confidence} />
                      <span className="font-mono text-[11px] text-evidence">{trend.geography}</span>
                    </div>
                  </Link>
                ))}
              </div>

              <div className="space-y-3">
                <div className="font-mono text-[11px] uppercase tracking-wider text-evidence">
                  Supporting Evidence Snippets (3 sample channels · deduplicated)
                </div>
                {featuredEvidence.map((ev) => (
                  <EvidenceSnippet
                    key={ev.id}
                    excerpt={ev.excerpt}
                    sourceName={ev.sourceLabel}
                    sourceType={ev.sourceChannel}
                    timestamp={ev.observedAt}
                    geography={ev.geography}
                    recordStatus="DEMO"
                  />
                ))}
              </div>
            </div>

            {/* Right 5 cols: Opportunity Recommendation Dossier */}
            <div className="lg:col-span-5">
              <div className="rounded-lg border border-border bg-card p-6">
                <div className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <span className="rounded border border-primary/30 bg-primary/5 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-primary">
                      Recommended Product Concept
                    </span>
                    <div className="text-xs text-evidence">{topOpportunity.categoryName}</div>
                  </div>
                  <div className="text-right font-mono">
                    <div className="text-2xl font-semibold tabular-nums text-primary">
                      {topOpportunity.score.totalScore.toFixed(1)}
                    </div>
                    <div className="text-[10px] uppercase text-evidence">7-Dim Score</div>
                  </div>
                </div>

                <h3 className="mt-3 font-display text-xl font-semibold leading-snug">
                  {topOpportunity.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                  {topOpportunity.identifiedMarketGap}
                </p>

                <div className="mt-4 space-y-2 border-t border-border pt-4 text-xs">
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Problem Recurrence</span>
                    <span className="font-mono font-semibold tabular-nums">
                      {topOpportunity.score.dimensions.problemRecurrence}/100
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Evidence Quality</span>
                    <span className="font-mono font-semibold tabular-nums">
                      {topOpportunity.score.dimensions.evidenceQuality}/100
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Demand Momentum</span>
                    <span className="font-mono font-semibold tabular-nums">
                      {topOpportunity.score.dimensions.demandMomentum}/100
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Competitive Whitespace</span>
                    <span className="font-mono font-semibold tabular-nums">
                      {topOpportunity.score.dimensions.competitiveWhitespace}/100
                    </span>
                  </div>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-border pt-4">
                  <DemoDataBadge label="DEMO" />
                  <Link
                    href={`/opportunities/${topOpportunity.id}`}
                    className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                  >
                    Inspect evidence &amp; assumptions
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Philosophy */}
      <section id="principles" className="py-16">
        <div className="mx-auto max-w-[1440px] px-4 sm:px-8">
          <div className="max-w-2xl">
            <div className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Cuepoint Standard
            </div>
            <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight sm:text-3xl">
              A product that shows its work
            </h2>
          </div>

          <div className="mt-8 grid gap-6 md:grid-cols-3">
            {[
              {
                icon: Layers,
                title: "Deduplicated Signal Engine",
                body: "Normalizes raw text, preserves original provenance, filters exact duplicates, flags near-duplicate candidates for review, and clusters observations traceably.",
              },
              {
                icon: Radar,
                title: "Explainable Seven-Dimension Scoring",
                body: "Every opportunity displays exact dimension weights, rationales, commercial risks, and explicit assumptions—distinguishing recommendations from observed facts.",
              },
              {
                icon: FlaskConical,
                title: "Validation Before Inventory Risk",
                body: "Helps fashion, beauty, and lifestyle teams record customer interviews, waitlist conversion, and willingness-to-pay proof before manufacturing.",
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="rounded-lg border border-border bg-card p-6">
                  <Icon className="h-5 w-5 text-primary" />
                  <h3 className="mt-3 font-display text-base font-semibold">{item.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
                    {item.body}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <footer className="border-t border-border bg-card py-8">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-4 px-4 text-xs text-muted-foreground sm:px-8">
          <div>Cuepoint — Evidence for what&apos;s next.</div>
          <div className="flex flex-wrap items-center gap-4">
            <Link href="/dashboard" className="hover:text-foreground">
              Dashboard
            </Link>
            <Link href="/evidence" className="hover:text-foreground">
              Evidence Explorer
            </Link>
            <Link href="/ingest" className="hover:text-foreground">
              CSV Ingestion
            </Link>
            <Link href="/operations" className="hover:text-foreground">
              Operations Center
            </Link>
            <Link href="/reports" className="hover:text-foreground">
              Sample Report
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
