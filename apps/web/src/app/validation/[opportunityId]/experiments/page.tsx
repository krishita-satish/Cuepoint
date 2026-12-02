"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Copy, ExternalLink, Plus, Trash2, Upload } from "lucide-react";
import { ValidationWorkspaceShell } from "@/components/validation-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useValidationWorkspace } from "@/lib/use-validation-workspace";
import {
  archiveValidationExperiment,
  createLandingPageApi,
  createValidationExperiment,
  duplicateValidationExperiment,
  importCampaignCsvApi,
  recordExperimentResultApi,
  updateLandingPageStatusApi,
  updateValidationExperiment,
} from "@/lib/validation-api";

const EXPERIMENT_TYPES = [
  "customer_interviews",
  "consumer_surveys",
  "landing_page_test",
  "waitlist_experiment",
  "concept_test",
  "price_sensitivity",
  "competitor_comparison",
  "prototype_feedback",
  "preorder_deposit",
  "manual_research",
];

export default function ValidationExperimentsPage() {
  const params = useParams<{ opportunityId: string }>();
  const opportunityId = decodeURIComponent(params.opportunityId || "");
  const { workspace, loading, error, setError, reload, tenantId, userId } =
    useValidationWorkspace(opportunityId);

  const [notice, setNotice] = useState<string | null>(null);
  // Experiment form
  const [name, setName] = useState("");
  const [expType, setExpType] = useState("customer_interviews");
  const [objective, setObjective] = useState("");
  const [hypothesis, setHypothesis] = useState("");
  const [method, setMethod] = useState("");
  const [sampleTarget, setSampleTarget] = useState("15");
  const [successCriteria, setSuccessCriteria] = useState("");
  const [failureCriteria, setFailureCriteria] = useState("");

  // Result form (per selected experiment)
  const [resultExpId, setResultExpId] = useState<string | null>(null);
  const [actualSample, setActualSample] = useState("10");
  const [posSignals, setPosSignals] = useState("6");
  const [negSignals, setNegSignals] = useState("4");
  const [outcomeSummary, setOutcomeSummary] = useState("");
  const [passedCriteria, setPassedCriteria] = useState<"true" | "false">("true");

  // Landing-page experiment form
  const [lpHeadline, setLpHeadline] = useState("");
  const [lpValueProp, setLpValueProp] = useState("");
  const [lpPrice, setLpPrice] = useState("");
  const [lpSuccess, setLpSuccess] = useState(">= 8% waitlist conversion across 50 unique visitors");

  const proj = workspace?.project;

  const handleCreateExperiment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setError(null);
    try {
      await createValidationExperiment(
        tenantId,
        proj.id,
        {
          name,
          experiment_type: expType,
          objective,
          hypothesis,
          target_segment: proj.target_segment,
          method,
          sample_size_target: Math.max(1, Number(sampleTarget) || 15),
          success_criteria: successCriteria,
          failure_criteria: failureCriteria,
          status: "ACTIVE",
        },
        userId
      );
      setName("");
      setObjective("");
      setHypothesis("");
      setMethod("");
      setSuccessCriteria("");
      setFailureCriteria("");
      setNotice("Validation experiment created.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create experiment.");
    }
  };

  const handleRecordResult = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resultExpId) return;
    setError(null);
    try {
      await recordExperimentResultApi(
        tenantId,
        resultExpId,
        {
          sample_size_actual: Number(actualSample) || 0,
          positive_signals: Number(posSignals) || 0,
          negative_signals: Number(negSignals) || 0,
          outcome_summary: outcomeSummary,
          passed_success_criteria: passedCriteria === "true",
        },
        userId
      );
      await updateValidationExperiment(tenantId, resultExpId, { status: "COMPLETED" }, userId);
      setResultExpId(null);
      setOutcomeSummary("");
      setNotice("Experiment result recorded and status marked COMPLETED.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record result.");
    }
  };

  const handleCreateLandingPage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setError(null);
    try {
      await createLandingPageApi(
        tenantId,
        proj.id,
        {
          product_concept: proj.title,
          headline: lpHeadline,
          value_proposition: lpValueProp,
          target_audience: proj.target_segment,
          price_display: lpPrice || null,
          success_criteria: lpSuccess,
          status: "PUBLISHED",
        },
        userId
      );
      setLpHeadline("");
      setLpValueProp("");
      setLpPrice("");
      setNotice("Shareable concept landing-page experiment published.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish landing page.");
    }
  };

  const handleCampaignCsv = async (lpId: string, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await importCampaignCsvApi(tenantId, lpId, file, userId);
      setNotice(`Imported ${res.imported_visits} visit(s), ${res.imported_clicks} click(s), ${res.imported_signups} signup(s).`);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Campaign CSV import failed.");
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

      {loading || !workspace ? (
        <p className="font-mono text-xs text-evidence">Loading experiments...</p>
      ) : (
        <div className="space-y-6">
          {/* Experiment Builder */}
          <Card>
            <CardHeader>
              <CardTitle>Design New Validation Experiment</CardTitle>
              <CardDescription>
                Commit to explicit success and failure criteria before collecting data.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateExperiment} className="grid gap-3 text-xs md:grid-cols-3">
                <Input placeholder="Experiment name *" value={name} onChange={(e) => setName(e.target.value)} required />
                <select
                  aria-label="Experiment type"
                  value={expType}
                  onChange={(e) => setExpType(e.target.value)}
                  className="h-9 rounded-md border border-input bg-card px-2.5 text-xs"
                >
                  {EXPERIMENT_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t.replace(/_/g, " ")}
                    </option>
                  ))}
                </select>
                <Input
                  type="number"
                  min={1}
                  placeholder="Sample target"
                  value={sampleTarget}
                  onChange={(e) => setSampleTarget(e.target.value)}
                />
                <Input placeholder="Objective *" value={objective} onChange={(e) => setObjective(e.target.value)} required />
                <Input placeholder="Hypothesis *" value={hypothesis} onChange={(e) => setHypothesis(e.target.value)} required />
                <Input placeholder="Method *" value={method} onChange={(e) => setMethod(e.target.value)} required />
                <Input placeholder="Success criteria *" value={successCriteria} onChange={(e) => setSuccessCriteria(e.target.value)} required />
                <Input placeholder="Failure criteria *" value={failureCriteria} onChange={(e) => setFailureCriteria(e.target.value)} required />
                <Button type="submit">
                  <Plus className="h-3.5 w-3.5" />
                  Create Experiment
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Experiments List */}
          <section className="space-y-3">
            <h2 className="font-display text-xl font-semibold">
              Experiments ({workspace.experiments.length})
            </h2>
            {workspace.experiments.length === 0 && (
              <Card>
                <CardContent className="py-8 text-center text-xs text-muted-foreground">
                  No experiments designed yet. Define your hypothesis and pre-committed pass/fail
                  criteria above before collecting customer responses.
                </CardContent>
              </Card>
            )}
            {workspace.experiments.map((ex) => (
              <Card key={ex.id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 font-mono text-[10px] uppercase">
                      <select
                        aria-label={`Status for ${ex.name}`}
                        value={ex.status}
                        onChange={async (e) => {
                          try {
                            await updateValidationExperiment(
                              tenantId,
                              ex.id,
                              { status: e.target.value },
                              userId
                            );
                            await reload();
                          } catch (err) {
                            setError(err instanceof Error ? err.message : "Status update failed.");
                          }
                        }}
                        className="h-7 rounded border border-primary/30 bg-primary/5 px-2 font-mono text-[10px] uppercase text-primary"
                      >
                        <option value="DRAFT">DRAFT</option>
                        <option value="PLANNED">PLANNED</option>
                        <option value="ACTIVE">ACTIVE</option>
                        <option value="COMPLETED">COMPLETED</option>
                        <option value="CANCELLED">CANCELLED</option>
                      </select>
                      <span className="rounded bg-elevated px-2 py-0.5 text-evidence">
                        {ex.experiment_type.replace(/_/g, " ")}
                      </span>
                      <span className="text-evidence">Target n={ex.sample_size_target}</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <Button variant="outline" size="sm" onClick={() => setResultExpId(ex.id)}>
                        Record Result
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label={`Duplicate ${ex.name}`}
                        onClick={async () => {
                          try {
                            await duplicateValidationExperiment(tenantId, ex.id, userId);
                            setNotice("Experiment duplicated as DRAFT.");
                            await reload();
                          } catch (err) {
                            setError(err instanceof Error ? err.message : "Duplicate failed.");
                          }
                        }}
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label={`Archive ${ex.name}`}
                        onClick={async () => {
                          try {
                            await archiveValidationExperiment(tenantId, ex.id, userId);
                            setNotice("Experiment archived.");
                            await reload();
                          } catch (err) {
                            setError(err instanceof Error ? err.message : "Archive failed.");
                          }
                        }}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-destructive" />
                      </Button>
                    </div>
                  </div>
                  <CardTitle className="text-base">{ex.name}</CardTitle>
                  <CardDescription>{ex.hypothesis}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 text-xs">
                  <div className="grid gap-2 md:grid-cols-2">
                    <div className="rounded bg-elevated/50 p-2">
                      <span className="font-mono text-[10px] uppercase text-signal">Success Criteria: </span>
                      {ex.success_criteria}
                    </div>
                    <div className="rounded bg-elevated/50 p-2">
                      <span className="font-mono text-[10px] uppercase text-destructive">Failure Criteria: </span>
                      {ex.failure_criteria}
                    </div>
                  </div>
                  {ex.results.map((r) => (
                    <div key={r.id} className="rounded border border-border bg-card p-2.5">
                      <div className="flex justify-between font-mono text-[10px]">
                        <span>
                          Actual n={r.sample_size_actual} · Pos: {r.positive_signals} · Neg: {r.negative_signals}
                        </span>
                        <span className={r.passed_success_criteria ? "text-signal" : "text-destructive"}>
                          {r.passed_success_criteria ? "PASSED CRITERIA" : "FAILED CRITERIA"}
                        </span>
                      </div>
                      <p className="mt-1 text-muted-foreground">{r.outcome_summary}</p>
                    </div>
                  ))}
                </CardContent>
              </Card>
            ))}

            {resultExpId && (
              <Card className="border-primary/40">
                <CardHeader>
                  <CardTitle className="text-base">Record Real Experiment Outcome</CardTitle>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleRecordResult} className="grid gap-2.5 text-xs sm:grid-cols-4">
                    <Input type="number" min={0} placeholder="Actual sample" value={actualSample} onChange={(e) => setActualSample(e.target.value)} />
                    <Input type="number" min={0} placeholder="Positive signals" value={posSignals} onChange={(e) => setPosSignals(e.target.value)} />
                    <Input type="number" min={0} placeholder="Negative signals" value={negSignals} onChange={(e) => setNegSignals(e.target.value)} />
                    <select
                      aria-label="Passed success criteria"
                      value={passedCriteria}
                      onChange={(e) => setPassedCriteria(e.target.value as "true" | "false")}
                      className="h-9 rounded-md border border-input bg-card px-2 text-xs"
                    >
                      <option value="true">Passed Success Criteria</option>
                      <option value="false">Failed Success Criteria</option>
                    </select>
                    <Input
                      className="sm:col-span-3"
                      placeholder="Outcome summary *"
                      value={outcomeSummary}
                      onChange={(e) => setOutcomeSummary(e.target.value)}
                      required
                    />
                    <Button type="submit">Save Outcome</Button>
                  </form>
                </CardContent>
              </Card>
            )}
          </section>

          {/* Shareable Landing-Page & Waitlist Experiments */}
          <Card>
            <CardHeader>
              <CardTitle>Lightweight Landing-Page &amp; Waitlist Experiments ({workspace.landing_pages.length})</CardTitle>
              <CardDescription>
                Publish focused concept test pages to measure real unique visits, CTA clicks, and
                deduplicated waitlist signups — or import external campaign CSV analytics.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <form onSubmit={handleCreateLandingPage} className="grid gap-2.5 md:grid-cols-4">
                <Input placeholder="Concept headline *" value={lpHeadline} onChange={(e) => setLpHeadline(e.target.value)} required />
                <Input placeholder="Value proposition *" value={lpValueProp} onChange={(e) => setLpValueProp(e.target.value)} required className="md:col-span-2" />
                <Input placeholder="Price display (e.g. $29)" value={lpPrice} onChange={(e) => setLpPrice(e.target.value)} />
                <Input placeholder="Success criteria *" value={lpSuccess} onChange={(e) => setLpSuccess(e.target.value)} required className="md:col-span-3" />
                <Button type="submit">Publish Test Page</Button>
              </form>

              {workspace.landing_pages.map((lp) => (
                <div key={lp.id} className="rounded-md border border-border bg-elevated/40 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-foreground">{lp.headline}</div>
                      <div className="text-muted-foreground">{lp.value_proposition}</div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {lp.status === "PUBLISHED" && (
                        <Link href={`/lp/${lp.public_slug}`} target="_blank">
                          <Button variant="outline" size="sm">
                            <ExternalLink className="h-3.5 w-3.5" />
                            Open Shareable Page
                          </Button>
                        </Link>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={async () => {
                          try {
                            await updateLandingPageStatusApi(
                              tenantId,
                              lp.id,
                              lp.status === "PUBLISHED" ? "CLOSED" : "PUBLISHED",
                              userId
                            );
                            await reload();
                          } catch (err) {
                            setError(err instanceof Error ? err.message : "Could not update landing page status.");
                          }
                        }}
                      >
                        {lp.status === "PUBLISHED" ? "Close Page" : "Reopen Page"}
                      </Button>
                      <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-border bg-card px-2.5 py-1.5 text-[11px] hover:bg-elevated">
                        <Upload className="h-3 w-3" />
                        Import Campaign CSV
                        <input type="file" accept=".csv" className="hidden" onChange={(e) => void handleCampaignCsv(lp.id, e)} />
                      </label>
                    </div>
                  </div>
                  <div className="mt-2.5 flex flex-wrap gap-4 font-mono text-[11px]">
                    <span>Visits: {lp.stats.page_visits}</span>
                    <span>Unique: {lp.stats.unique_visitors}</span>
                    <span>CTA Clicks: {lp.stats.cta_clicks}</span>
                    <span className="text-signal">Waitlist: {lp.stats.waitlist_registrations}</span>
                    <span className="text-primary">Conv: {lp.stats.conversion_rate_pct}%</span>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </ValidationWorkspaceShell>
  );
}
