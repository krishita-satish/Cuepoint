"use client";

import React, { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { AlertCircle, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { getApiBaseUrl } from "@/lib/signal-api";

interface PublicLandingPage {
  public_slug: string;
  product_concept: string;
  headline: string;
  value_proposition: string;
  target_audience: string;
  primary_cta: string;
  price_display: string | null;
  is_demo: boolean;
}

export default function PublicLandingPageExperiment() {
  const params = useParams<{ slug: string }>();
  const slug = params.slug || "";
  const visitedRef = useRef(false);

  const [page, setPage] = useState<PublicLandingPage | null>(null);
  const [contact, setContact] = useState("");
  const [note, setNote] = useState("");
  const [joined, setJoined] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const visitorKey = useRef(`v-${Math.random().toString(36).slice(2, 12)}`);

  useEffect(() => {
    fetch(`${getApiBaseUrl()}/api/v1/public/landing-pages/${encodeURIComponent(slug)}`)
      .then(async (res) => {
        if (!res.ok) throw new Error("Experiment landing page not found or closed.");
        return (await res.json()) as PublicLandingPage;
      })
      .then((lp) => {
        setPage(lp);
        if (!visitedRef.current) {
          visitedRef.current = true;
          void fetch(`${getApiBaseUrl()}/api/v1/public/landing-pages/${encodeURIComponent(slug)}/event`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              event_type: "page_visit",
              visitor_key: visitorKey.current,
              traffic_source: typeof document !== "undefined" && document.referrer ? "referral" : "direct",
              website_url_hp: "",
            }),
          });
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load page."));
  }, [slug]);

  const handleJoin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await fetch(`${getApiBaseUrl()}/api/v1/public/landing-pages/${encodeURIComponent(slug)}/event`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          event_type: "cta_click",
          visitor_key: visitorKey.current,
          website_url_hp: "",
        }),
      });
      const res = await fetch(`${getApiBaseUrl()}/api/v1/public/landing-pages/${encodeURIComponent(slug)}/event`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          event_type: "waitlist_signup",
          visitor_key: visitorKey.current,
          contact_email_or_handle: contact,
          stated_note: note || null,
          website_url_hp: "",
        }),
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || "Waitlist signup failed.");
      }
      setJoined(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Waitlist registration failed.");
    }
  };

  return (
    <main className="mx-auto max-w-2xl px-4 py-14">
      {error && (
        <div role="alert" className="mb-4 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
          <AlertCircle className="mr-1.5 inline h-4 w-4" />
          {error}
        </div>
      )}

      {!page ? (
        <p className="font-mono text-xs text-evidence">Loading product concept...</p>
      ) : (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between font-mono text-[10px] uppercase text-evidence">
              <span>Product Concept Validation</span>
              {page.is_demo && <span className="text-warning">DEMO EXPERIMENT</span>}
            </div>
            <CardTitle className="pt-2 font-display text-3xl leading-tight">{page.headline}</CardTitle>
            <CardDescription className="pt-1 text-sm">{page.value_proposition}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-5 text-xs">
            <div className="flex flex-wrap gap-3 font-mono text-[11px] text-evidence">
              <span>Built for: {page.target_audience}</span>
              {page.price_display && <span className="text-foreground">Planned price: {page.price_display}</span>}
            </div>

            {joined ? (
              <div className="rounded-md border border-signal/40 bg-signal/10 p-4 text-signal">
                <CheckCircle2 className="mr-1.5 inline h-4 w-4" />
                You are on the early-access waitlist. No payment card was collected or stored.
              </div>
            ) : (
              <form onSubmit={handleJoin} className="space-y-3 border-t border-border pt-4">
                <Input
                  required
                  placeholder="Email or social handle for early access *"
                  value={contact}
                  onChange={(e) => setContact(e.target.value)}
                />
                <Input
                  placeholder="What problem would you want this to solve first? (optional)"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
                <Button type="submit" className="w-full">
                  {page.primary_cta}
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
      )}
    </main>
  );
}
