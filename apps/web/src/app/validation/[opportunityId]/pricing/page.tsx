"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Plus, ShieldAlert } from "lucide-react";
import { ValidationWorkspaceShell } from "@/components/validation-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useValidationWorkspace } from "@/lib/use-validation-workspace";
import { createPricingExperimentApi, recordPricingResponseApi } from "@/lib/validation-api";

export default function ValidationPricingPage() {
  const params = useParams<{ opportunityId: string }>();
  const opportunityId = decodeURIComponent(params.opportunityId || "");
  const { workspace, loading, error, setError, reload, tenantId, userId } =
    useValidationWorkspace(opportunityId);

  const [notice, setNotice] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [method, setMethod] = useState("van_westendorp");
  const [proposedPrice, setProposedPrice] = useState("28");
  const [currency, setCurrency] = useState("USD");
  const [pricingModel, setPricingModel] = useState("one_time");

  // Response entry
  const [selectedExpId, setSelectedExpId] = useState("");
  const [respCode, setRespCode] = useState("");
  const [behaviourType, setBehaviourType] = useState("hypothetical_survey");
  const [testedPrice, setTestedPrice] = useState("28");
  const [wouldBuy, setWouldBuy] = useState("true");
  const [actualPaid, setActualPaid] = useState("");
  const [vwTooCheap, setVwTooCheap] = useState("12");
  const [vwBargain, setVwBargain] = useState("22");
  const [vwExpensive, setVwExpensive] = useState("34");
  const [vwTooExpensive, setVwTooExpensive] = useState("48");

  const proj = workspace?.project;

  const handleCreatePricing = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setError(null);
    try {
      const created = await createPricingExperimentApi(
        tenantId,
        proj.id,
        {
          name,
          method,
          proposed_price: Number(proposedPrice) || 0,
          currency,
          pricing_model: pricingModel,
          target_segment: proj.target_segment,
        },
        userId
      );
      setName("");
      setSelectedExpId(created.id);
      setNotice("Pricing / willingness-to-pay experiment created.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create pricing experiment.");
    }
  };

  const handleAddResponse = async (e: React.FormEvent) => {
    e.preventDefault();
    const expId = selectedExpId || workspace?.pricing_experiments[0]?.id;
    if (!expId) return;
    setError(null);
    try {
      await recordPricingResponseApi(
        tenantId,
        expId,
        {
          respondent_code: respCode || `R-${Date.now().toString().slice(-4)}`,
          behaviour_type: behaviourType,
          tested_price: testedPrice ? Number(testedPrice) : null,
          would_buy: wouldBuy === "true",
          actual_amount_paid: actualPaid ? Number(actualPaid) : null,
          vw_too_cheap: vwTooCheap ? Number(vwTooCheap) : null,
          vw_bargain: vwBargain ? Number(vwBargain) : null,
          vw_expensive: vwExpensive ? Number(vwExpensive) : null,
          vw_too_expensive: vwTooExpensive ? Number(vwTooExpensive) : null,
        },
        userId
      );
      setRespCode("");
      setActualPaid("");
      setNotice("Pricing evidence recorded.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record pricing response.");
    }
  };

  return (
    <ValidationWorkspaceShell opportunityId={opportunityId} workspace={workspace}>
      {error && (
        <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
          <AlertCircle className="mr-1.5 inline h-4 w-4" />
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-signal/40 bg-signal/10 px-4 py-3 text-xs text-signal">
          <CheckCircle2 className="mr-1.5 inline h-4 w-4" />
          {notice}
        </div>
      )}

      <div className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3 text-xs text-muted-foreground">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
        <span>
          <strong className="text-foreground">WTP Honesty &amp; Security Policy:</strong> Hypothetical
          survey responses never prove willingness to pay (capped at 45/100 in validation scoring). Cuepoint
          does <strong>not</strong> process or store payment card numbers.
        </span>
      </div>

      {loading || !workspace ? (
        <p className="font-mono text-xs text-evidence">Loading pricing experiments...</p>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Create Pricing Experiment */}
            <Card className="lg:col-span-5">
              <CardHeader>
                <CardTitle>Create Pricing / WTP Test</CardTitle>
                <CardDescription>
                  Supports Van Westendorp, Gabor-Granger, Price Survey, Landing-Page Price Test, and Preorder/Deposit tracking.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleCreatePricing} className="space-y-2.5 text-xs">
                  <Input placeholder="Experiment name *" value={name} onChange={(e) => setName(e.target.value)} required />
                  <select
                    aria-label="Pricing method"
                    value={method}
                    onChange={(e) => setMethod(e.target.value)}
                    className="h-9 w-full rounded-md border border-input bg-card px-2.5 text-xs"
                  >
                    <option value="van_westendorp">Van Westendorp Price Sensitivity</option>
                    <option value="gabor_granger">Gabor-Granger Price Ladder</option>
                    <option value="price_survey">Price Survey</option>
                    <option value="landing_page_price_test">Landing-Page Price Test</option>
                    <option value="preorder_deposit">Preorder / Deposit Test</option>
                  </select>
                  <div className="grid grid-cols-3 gap-2">
                    <Input type="number" min={0} step="0.01" placeholder="Price" value={proposedPrice} onChange={(e) => setProposedPrice(e.target.value)} required />
                    <Input placeholder="USD" value={currency} onChange={(e) => setCurrency(e.target.value)} />
                    <select
                      aria-label="Pricing model"
                      value={pricingModel}
                      onChange={(e) => setPricingModel(e.target.value)}
                      className="h-9 rounded-md border border-input bg-card px-2 text-xs"
                    >
                      <option value="one_time">One-Time</option>
                      <option value="subscription">Subscription</option>
                      <option value="bundle">Bundle</option>
                      <option value="deposit">Deposit</option>
                    </select>
                  </div>
                  <Button type="submit" className="w-full">
                    <Plus className="h-3.5 w-3.5" />
                    Create Pricing Test
                  </Button>
                </form>
              </CardContent>
            </Card>

            {/* Record Pricing Response */}
            <Card className="lg:col-span-7">
              <CardHeader>
                <CardTitle>Record Pricing / Purchase Behaviour Evidence</CardTitle>
                <CardDescription>
                  Explicitly classify whether each record is hypothetical stated intent or observed purchasing behaviour.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleAddResponse} className="grid gap-2.5 text-xs sm:grid-cols-3">
                  <select
                    aria-label="Target pricing test"
                    value={selectedExpId || workspace.pricing_experiments[0]?.id || ""}
                    onChange={(e) => setSelectedExpId(e.target.value)}
                    className="h-9 rounded-md border border-input bg-card px-2 text-xs"
                  >
                    {workspace.pricing_experiments.map((pe) => (
                      <option key={pe.id} value={pe.id}>
                        {pe.name} ({pe.method})
                      </option>
                    ))}
                  </select>
                  <Input placeholder="Respondent code (e.g. R-01)" value={respCode} onChange={(e) => setRespCode(e.target.value)} />
                  <select
                    aria-label="Behaviour type"
                    value={behaviourType}
                    onChange={(e) => setBehaviourType(e.target.value)}
                    className="h-9 rounded-md border border-input bg-card px-2 text-xs"
                  >
                    <option value="hypothetical_survey">Hypothetical Survey</option>
                    <option value="stated_interview_wtp">Stated Interview WTP</option>
                    <option value="landing_page_click">Landing-Page Price Click</option>
                    <option value="deposit_or_preorder">Actual Deposit / Preorder</option>
                    <option value="verified_purchase">Verified Completed Purchase</option>
                  </select>
                  <Input type="number" min={0} step="0.01" placeholder="Tested price" value={testedPrice} onChange={(e) => setTestedPrice(e.target.value)} />
                  <select
                    aria-label="Would buy"
                    value={wouldBuy}
                    onChange={(e) => setWouldBuy(e.target.value)}
                    className="h-9 rounded-md border border-input bg-card px-2 text-xs"
                  >
                    <option value="true">Would Buy / Accepted</option>
                    <option value="false">Declined / Too Expensive</option>
                  </select>
                  <Input type="number" min={0} step="0.01" placeholder="Actual paid (if real)" value={actualPaid} onChange={(e) => setActualPaid(e.target.value)} />
                  <Input type="number" min={0} placeholder="VW Too Cheap" value={vwTooCheap} onChange={(e) => setVwTooCheap(e.target.value)} />
                  <Input type="number" min={0} placeholder="VW Bargain" value={vwBargain} onChange={(e) => setVwBargain(e.target.value)} />
                  <Input type="number" min={0} placeholder="VW Expensive" value={vwExpensive} onChange={(e) => setVwExpensive(e.target.value)} />
                  <Input type="number" min={0} placeholder="VW Too Expensive" value={vwTooExpensive} onChange={(e) => setVwTooExpensive(e.target.value)} />
                  <Button type="submit" disabled={workspace.pricing_experiments.length === 0} className="sm:col-span-2">
                    Record WTP Evidence
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>

          {/* Pricing Analytics Cards */}
          {workspace.pricing_analyses.map((pa) => {
            const exp = workspace.pricing_experiments.find((e) => e.id === pa.pricing_experiment_id);
            return (
              <Card key={pa.pricing_experiment_id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] uppercase">
                    <span className="rounded bg-elevated px-2 py-0.5 text-evidence">{pa.method.replace(/_/g, " ")}</span>
                    <span className="text-primary">
                      Proposed: {pa.currency} {pa.proposed_price} · n={pa.total_responses}
                    </span>
                  </div>
                  <CardTitle className="text-base">{exp?.name || pa.pricing_experiment_id}</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="grid gap-2 sm:grid-cols-4 font-mono text-[11px]">
                    <div className="rounded bg-elevated/50 p-2">Hypothetical: {pa.evidence_breakdown.hypothetical_stated_count}</div>
                    <div className="rounded bg-elevated/50 p-2">Price Clicks: {pa.evidence_breakdown.landing_page_price_clicks}</div>
                    <div className="rounded bg-signal/10 p-2 text-signal">Deposits/Preorders: {pa.evidence_breakdown.deposits_or_preorders}</div>
                    <div className="rounded bg-signal/10 p-2 text-signal">Verified Purchases: {pa.evidence_breakdown.verified_purchases}</div>
                  </div>
                  {pa.van_westendorp && (
                    <div className="rounded border border-border bg-card p-3 font-mono text-[11px]">
                      <strong>Van Westendorp (n={pa.van_westendorp.sample_size}):</strong> Acceptable Range{" "}
                      {pa.currency} {pa.van_westendorp.acceptable_price_range[0]}–{pa.van_westendorp.acceptable_price_range[1]} ·
                      OPP {pa.currency} {pa.van_westendorp.optimal_price_point} · IDP {pa.currency} {pa.van_westendorp.indifference_price_point}
                      <p className="mt-1 font-sans text-warning">{pa.van_westendorp.warning}</p>
                    </div>
                  )}
                  {pa.gabor_granger_curve.length > 0 && (
                    <div className="flex flex-wrap gap-2 font-mono text-[11px]">
                      {pa.gabor_granger_curve.map((pt) => (
                        <div key={pt.price} className="rounded border border-border bg-elevated/40 px-2.5 py-1">
                          {pa.currency} {pt.price}: {pt.demand_pct}% buy (n={pt.sample_size}, rev idx {pt.expected_revenue_index})
                        </div>
                      ))}
                    </div>
                  )}
                  {pa.limitations.length > 0 && (
                    <div className="rounded border border-warning/30 bg-warning/5 p-2.5 text-[11px] text-warning">
                      {pa.limitations.join(" ")}
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </ValidationWorkspaceShell>
  );
}
