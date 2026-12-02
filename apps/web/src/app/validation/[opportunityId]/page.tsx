"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Compass,
  Plus,
  RefreshCw,
  Send,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { ValidationWorkspaceShell } from "@/components/validation-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useValidationWorkspace } from "@/lib/use-validation-workspace";
import {
  askValidationAssistantApi,
  createValidationHypothesis,
  recordValidationDecisionApi,
  runValidationAssessmentApi,
  updateValidationProject,
  type ValidationStatus,
} from "@/lib/validation-api";

export default function OpportunityValidationWorkspacePage() {
  const params = useParams<{ opportunityId: string }>();
  const opportunityId = decodeURIComponent(params.opportunityId || "");
  const { workspace, loading, error, setError, reload, tenantId, userId } =
    useValidationWorkspace(opportunityId);

  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  // Solution hypothesis form
  const [conceptName, setConceptName] = useState("");
  const [proposedSol, setProposedSol] = useState("");
  const [valueProp, setValueProp] = useState("");
  const [diffText, setDiffText] = useState("");
  const [expectedOutcome, setExpectedOutcome] = useState("");

  // Feasibility & Framework quick editor
  const [techFeas, setTechFeas] = useState("");
  const [supplyChain, setSupplyChain] = useState("");
  const [devCost, setDevCost] = useState("");
  const [timeline, setTimeline] = useState("");
  const [workaround, setWorkaround] = useState("");

  // Validation Decision form
  const [targetStatus, setTargetStatus] = useState<ValidationStatus>("VALIDATING");
  const [decisionReason, setDecisionReason] = useState("");

  // Validation Assistant
  const [assistantQ, setAssistantQ] = useState("");
  const [assistantAns, setAssistantAns] = useState<{
    refused: boolean;
    reason?: string;
    mode?: string;
    labeled_sections: Record<string, string>;
    citations: Array<{ source_label: string; evidence_type: string; stance: string; excerpt: string }>;
    limitations?: string;
  } | null>(null);

  const proj = workspace?.project;
  const assess = workspace?.current_assessment;
  const contra = workspace?.contradictions;
  const gates = workspace?.promotion_gates;

  // Hydrate dossier inputs from persisted project state so reloads display saved data
  useEffect(() => {
    if (!proj) return;
    const pv = proj.problem_validation || {};
    const fv = proj.feasibility_validation || {};
    setWorkaround(String(pv.current_workaround || ""));
    setTechFeas(String(fv.technical_feasibility || ""));
    setSupplyChain(String(fv.supply_chain_requirements || ""));
    setDevCost(String(fv.estimated_development_cost || ""));
    setTimeline(String(fv.estimated_launch_timeline || ""));
  }, [proj]);

  const handleRecalculate = async () => {
    if (!proj) return;
    setBusy("assess");
    setError(null);
    try {
      await runValidationAssessmentApi(tenantId, proj.id, userId);
      setNotice("Validation score recalculated and snapshotted into assessment history.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assessment failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleAddHypothesis = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setBusy("hyp");
    setError(null);
    try {
      await createValidationHypothesis(
        tenantId,
        proj.id,
        {
          concept_name: conceptName,
          proposed_solution: proposedSol,
          core_value_proposition: valueProp,
          differentiation: diffText,
          target_customer: proj.target_segment,
          expected_outcome: expectedOutcome || "Measurable problem reduction and paid conversion",
        },
        userId
      );
      setConceptName("");
      setProposedSol("");
      setValueProp("");
      setDiffText("");
      setExpectedOutcome("");
      setNotice("Solution hypothesis saved.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save hypothesis.");
    } finally {
      setBusy(null);
    }
  };

  const handleSaveFramework = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setBusy("framework");
    setError(null);
    try {
      await updateValidationProject(
        tenantId,
        proj.id,
        {
          problem_validation: {
            ...proj.problem_validation,
            ...(workaround ? { current_workaround: workaround } : {}),
          },
          feasibility_validation: {
            ...proj.feasibility_validation,
            ...(techFeas ? { technical_feasibility: techFeas } : {}),
            ...(supplyChain ? { supply_chain_requirements: supplyChain } : {}),
            ...(devCost ? { estimated_development_cost: devCost } : {}),
            ...(timeline ? { estimated_launch_timeline: timeline } : {}),
          },
        },
        userId
      );
      setNotice("Problem & feasibility framework fields persisted.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save framework updates.");
    } finally {
      setBusy(null);
    }
  };

  const handleDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setBusy("decision");
    setError(null);
    setNotice(null);
    try {
      await recordValidationDecisionApi(tenantId, proj.id, targetStatus, decisionReason, userId);
      setDecisionReason("");
      setNotice(`Validation status updated to ${targetStatus} and recorded in immutable decision history.`);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Decision blocked.");
    } finally {
      setBusy(null);
    }
  };

  const handleAskAssistant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj || !assistantQ.trim()) return;
    setBusy("assistant");
    setError(null);
    try {
      const ans = await askValidationAssistantApi(tenantId, proj.id, assistantQ, userId);
      setAssistantAns(ans);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation assistant request failed.");
    } finally {
      setBusy(null);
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

      {loading || !workspace || !proj || !assess ? (
        <p className="font-mono text-xs text-evidence">Loading opportunity validation workspace...</p>
      ) : (
        <div className="space-y-6">
          {/* 7-Dimension Validation Score Breakdown */}
          <Card className="border-primary/25">
            <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>7-Dimension Explainable Validation Score</CardTitle>
                <CardDescription>
                  Separate from Opportunity Score ({proj.opportunity_score?.toFixed(1) ?? "N/A"}). Missing
                  evidence stays <strong>INSUFFICIENT DATA</strong> — never neutral 50.
                </CardDescription>
              </div>
              <div className="flex items-center gap-3">
                <div className="rounded border border-primary/25 bg-primary/5 px-3 py-1.5 text-right font-mono">
                  <div className="text-xl font-semibold text-primary tabular-nums">
                    {assess.total_score !== null ? `${assess.total_score.toFixed(1)}/100` : "INSUFFICIENT"}
                  </div>
                  <div className="text-[10px] uppercase text-evidence">
                    Confidence: {assess.confidence_label.replace(/_/g, " ")}
                  </div>
                </div>
                <Button variant="outline" size="sm" disabled={busy === "assess"} onClick={handleRecalculate}>
                  <RefreshCw className="h-3.5 w-3.5" />
                  Snapshot Score
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="rounded bg-elevated/60 px-3 py-2 font-mono text-[11px] text-muted-foreground">
                {assess.change_explanation}
              </div>
              <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
                {Object.entries(assess.dimensions).map(([key, dim]) => (
                  <div key={key} className="rounded-lg border border-border bg-card p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] font-semibold uppercase text-evidence">
                        {key.replace(/_/g, " ")} ({Math.round(dim.weight * 100)}%)
                      </span>
                      <span className="font-mono text-sm font-semibold tabular-nums text-foreground">
                        {dim.score !== null ? `${dim.score}` : "N/A"}
                      </span>
                    </div>
                    <p className="mt-1.5 text-[11px] text-muted-foreground">{dim.explanation}</p>
                    {dim.missing_information.length > 0 && (
                      <div className="mt-2 rounded bg-warning/5 px-2 py-1 text-[10px] text-warning">
                        Missing: {dim.missing_information[0]}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* What Could Prove This Opportunity Wrong? + Gated Decision Engine */}
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="border-warning/30 lg:col-span-6">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ShieldAlert className="h-4 w-4 text-warning" />
                  <CardTitle>What Could Prove This Opportunity Wrong?</CardTitle>
                </div>
                <CardDescription>
                  Automated contradiction, sample-size, and confirmation-bias warnings.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                {contra && contra.warnings.length > 0 ? (
                  contra.warnings.map((w, idx) => (
                    <div
                      key={`${w.code}-${idx}`}
                      className={`rounded-md border p-3 ${
                        w.severity === "critical" || w.severity === "high"
                          ? "border-destructive/30 bg-destructive/5"
                          : "border-warning/30 bg-warning/5"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 font-mono text-[10px] uppercase">
                        <span className="font-semibold text-foreground">{w.title}</span>
                        <span className="text-warning">{w.severity}</span>
                      </div>
                      <p className="mt-1 text-muted-foreground">{w.explanation}</p>
                    </div>
                  ))
                ) : (
                  <p className="text-muted-foreground">No active contradiction warnings detected.</p>
                )}
                {contra && contra.suggested_follow_up_experiments.length > 0 && (
                  <div className="border-t border-border pt-3">
                    <div className="font-mono text-[10px] uppercase text-evidence">
                      Suggested Disconfirming Next Steps
                    </div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-muted-foreground">
                      {contra.suggested_follow_up_experiments.map((step) => (
                        <li key={step}>{step}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Gated Validation Decision Engine */}
            <Card className="lg:col-span-6">
              <CardHeader>
                <CardTitle>Validation Decision &amp; Promotion Gates</CardTitle>
                <CardDescription>
                  Promotion to <strong>VALIDATED</strong> requires passing all 9 evidence gates. Every
                  change writes an immutable audit record.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                {gates && (
                  <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
                    {gates.checks.map((chk) => (
                      <div
                        key={chk.gate}
                        className={`flex items-center gap-1.5 rounded border px-2 py-1.5 font-mono text-[10px] ${
                          chk.passed
                            ? "border-signal/30 bg-signal/5 text-signal"
                            : "border-border bg-elevated/50 text-muted-foreground"
                        }`}
                      >
                        {chk.passed ? (
                          <CheckCircle2 className="h-3 w-3 shrink-0" />
                        ) : (
                          <XCircle className="h-3 w-3 shrink-0 text-warning" />
                        )}
                        <span className="truncate">{chk.gate.replace(/_/g, " ")}</span>
                      </div>
                    ))}
                  </div>
                )}

                <form onSubmit={handleDecision} className="space-y-2.5 border-t border-border pt-3">
                  <div className="grid gap-2 sm:grid-cols-3">
                    <select
                      aria-label="Target validation status"
                      value={targetStatus}
                      onChange={(e) => setTargetStatus(e.target.value as ValidationStatus)}
                      className="h-9 rounded-md border border-input bg-card px-2.5 text-xs"
                    >
                      <option value="VALIDATING">VALIDATING</option>
                      <option value="WEAK_EVIDENCE">WEAK_EVIDENCE</option>
                      <option value="NEEDS_MORE_EVIDENCE">NEEDS_MORE_EVIDENCE</option>
                      <option value="PROMISING">PROMISING</option>
                      <option value="VALIDATED">VALIDATED (Gated)</option>
                      <option value="REJECTED">REJECTED</option>
                    </select>
                    <Input
                      className="sm:col-span-2"
                      placeholder="Document evidence-based reason for this decision *"
                      value={decisionReason}
                      onChange={(e) => setDecisionReason(e.target.value)}
                      required
                    />
                  </div>
                  <Button type="submit" disabled={busy === "decision"} className="w-full">
                    Record Immutable Validation Decision
                  </Button>
                </form>

                {workspace.decisions.length > 0 && (
                  <div className="space-y-1.5 border-t border-border pt-3">
                    <div className="font-mono text-[10px] uppercase text-evidence">
                      Immutable Decision History ({workspace.decisions.length})
                    </div>
                    {workspace.decisions.slice(0, 4).map((d) => (
                      <div key={d.id} className="rounded bg-elevated/50 p-2">
                        <div className="flex justify-between font-mono text-[10px]">
                          <span className="font-semibold text-primary">
                            {d.previous_status} → {d.new_status}
                          </span>
                          <span className="text-evidence">{d.decided_at.slice(0, 10)}</span>
                        </div>
                        <p className="mt-0.5 text-muted-foreground">{d.reason}</p>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Solution Hypotheses + Feasibility Framework */}
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-7">
              <CardHeader>
                <CardTitle>Solution Hypotheses ({workspace.hypotheses.length})</CardTitle>
                <CardDescription>
                  Test multiple competing product concepts against the same consumer problem.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <form onSubmit={handleAddHypothesis} className="grid gap-2.5 sm:grid-cols-2">
                  <Input
                    placeholder="Concept name *"
                    value={conceptName}
                    onChange={(e) => setConceptName(e.target.value)}
                    required
                  />
                  <Input
                    placeholder="Core value proposition *"
                    value={valueProp}
                    onChange={(e) => setValueProp(e.target.value)}
                    required
                  />
                  <Input
                    placeholder="Proposed product / solution *"
                    value={proposedSol}
                    onChange={(e) => setProposedSol(e.target.value)}
                    required
                  />
                  <Input
                    placeholder="Key differentiation *"
                    value={diffText}
                    onChange={(e) => setDiffText(e.target.value)}
                    required
                  />
                  <Input
                    className="sm:col-span-2"
                    placeholder="Expected customer outcome (optional)"
                    value={expectedOutcome}
                    onChange={(e) => setExpectedOutcome(e.target.value)}
                  />
                  <Button type="submit" disabled={busy === "hyp"} size="sm" className="w-fit">
                    <Plus className="h-3.5 w-3.5" />
                    Add Solution Hypothesis
                  </Button>
                </form>

                {workspace.hypotheses.map((h) => (
                  <div key={h.id} className="rounded-md border border-border bg-elevated/40 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-foreground">{h.concept_name}</span>
                      <span className="rounded bg-card px-2 py-0.5 font-mono text-[10px] uppercase text-evidence">
                        {h.evidence_type} · {h.status}
                      </span>
                    </div>
                    <p className="mt-1 text-muted-foreground">{h.proposed_solution}</p>
                    <p className="mt-1 text-[11px] text-evidence">
                      Value Prop: {h.core_value_proposition} · Diff: {h.differentiation}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card className="lg:col-span-5">
              <CardHeader>
                <CardTitle>Problem &amp; Feasibility Dossier</CardTitle>
                <CardDescription>
                  Record user-entered estimates separately from externally verified facts.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleSaveFramework} className="space-y-2.5 text-xs">
                  <Input
                    placeholder="Current customer workaround"
                    value={workaround}
                    onChange={(e) => setWorkaround(e.target.value)}
                  />
                  <Input
                    placeholder="Technical feasibility assessment"
                    value={techFeas}
                    onChange={(e) => setTechFeas(e.target.value)}
                  />
                  <Input
                    placeholder="Supply-chain & regulatory requirements"
                    value={supplyChain}
                    onChange={(e) => setSupplyChain(e.target.value)}
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <Input
                      placeholder="Est. dev cost (e.g. $25k)"
                      value={devCost}
                      onChange={(e) => setDevCost(e.target.value)}
                    />
                    <Input
                      placeholder="Est. launch timeline (e.g. 16w)"
                      value={timeline}
                      onChange={(e) => setTimeline(e.target.value)}
                    />
                  </div>
                  <Button type="submit" variant="outline" size="sm" disabled={busy === "framework"}>
                    Save Feasibility &amp; Problem Notes
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>

          {/* Grounded Validation Research Assistant */}
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Compass className="h-4 w-4 text-primary" />
                <CardTitle>Validation Research Assistant</CardTitle>
              </div>
              <CardDescription>
                Cites only persisted validation records and clearly separates Observed Evidence,
                User-Provided Info, Interpretation, Hypothesis, and Recommendation.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <form onSubmit={handleAskAssistant} className="flex flex-wrap gap-2">
                <Input
                  className="min-w-[260px] flex-1"
                  placeholder="Ask: Why is this opportunity not validated yet? What interview questions should we ask?"
                  value={assistantQ}
                  onChange={(e) => setAssistantQ(e.target.value)}
                />
                <Button type="submit" disabled={busy === "assistant"}>
                  <Send className="h-3.5 w-3.5" />
                  Ask Validation Assistant
                </Button>
              </form>

              {assistantAns && (
                <div className="space-y-3 rounded-lg border border-border bg-elevated/40 p-4">
                  {assistantAns.refused ? (
                    <div className="flex items-center gap-2 text-destructive">
                      <AlertTriangle className="h-4 w-4" />
                      <span>{assistantAns.reason}</span>
                    </div>
                  ) : (
                    <>
                      <div className="grid gap-2 md:grid-cols-2">
                        {Object.entries(assistantAns.labeled_sections).map(([label, text]) => (
                          <div key={label} className="rounded border border-border bg-card p-2.5">
                            <div className="font-mono text-[10px] font-semibold uppercase text-primary">
                              {label.replace(/_/g, " ")}
                            </div>
                            <p className="mt-1 text-foreground">{text}</p>
                          </div>
                        ))}
                      </div>
                      {assistantAns.citations.length > 0 && (
                        <div className="border-t border-border pt-2">
                          <div className="font-mono text-[10px] uppercase text-evidence">
                            Verified Citations ({assistantAns.citations.length})
                          </div>
                          <div className="mt-1 space-y-1">
                            {assistantAns.citations.map((cit, idx) => (
                              <div key={idx} className="text-[11px] text-muted-foreground">
                                <strong className="text-foreground">[{cit.evidence_type}] {cit.source_label}:</strong>{" "}
                                {cit.excerpt}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </ValidationWorkspaceShell>
  );
}
