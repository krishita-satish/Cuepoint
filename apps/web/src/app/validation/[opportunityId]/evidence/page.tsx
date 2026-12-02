"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Plus, ShieldAlert } from "lucide-react";
import { ValidationWorkspaceShell } from "@/components/validation-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useValidationWorkspace } from "@/lib/use-validation-workspace";
import { addValidationEvidenceApi, resolveContradictionApi } from "@/lib/validation-api";

export default function ValidationEvidencePage() {
  const params = useParams<{ opportunityId: string }>();
  const opportunityId = decodeURIComponent(params.opportunityId || "");
  const { workspace, loading, error, setError, reload, tenantId, userId } =
    useValidationWorkspace(opportunityId);

  const [notice, setNotice] = useState<string | null>(null);
  const [sourceLabel, setSourceLabel] = useState("");
  const [collectionMethod, setCollectionMethod] = useState("customer_research");
  const [excerpt, setExcerpt] = useState("");
  const [stance, setStance] = useState("supporting");
  const [evidenceType, setEvidenceType] = useState("OBSERVED");
  const [isIndependent, setIsIndependent] = useState(true);
  const [isCritical, setIsCritical] = useState(false);

  const proj = workspace?.project;

  const handleAddEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setError(null);
    try {
      await addValidationEvidenceApi(
        tenantId,
        proj.id,
        {
          source_kind: "manual_note",
          source_label: sourceLabel,
          collection_method: collectionMethod,
          excerpt,
          stance,
          evidence_type: evidenceType,
          is_independent: isIndependent,
          is_user_submitted: evidenceType === "USER_SUBMITTED",
          is_inferred: evidenceType === "INFERRED",
          is_critical_contradiction: stance === "contradicting" && isCritical,
        },
        userId
      );
      setSourceLabel("");
      setExcerpt("");
      setIsCritical(false);
      setNotice("Evidence item persisted with explicit provenance tag.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save evidence link.");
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
        <p className="font-mono text-xs text-evidence">Loading evidence &amp; bias diagnostics...</p>
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Log Supporting or Contradicting Evidence</CardTitle>
              <CardDescription>
                Preserve strict provenance (`OBSERVED`, `USER_SUBMITTED`, `EXPERIMENTAL`, `INFERRED`,
                `HYPOTHESIS`, `VALIDATED`) and never erase disconfirming findings.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleAddEvidence} className="grid gap-2.5 text-xs md:grid-cols-4">
                <Input placeholder="Source label *" value={sourceLabel} onChange={(e) => setSourceLabel(e.target.value)} required />
                <Input placeholder="Collection method" value={collectionMethod} onChange={(e) => setCollectionMethod(e.target.value)} required />
                <select aria-label="Evidence stance" value={stance} onChange={(e) => setStance(e.target.value)} className="h-9 rounded-md border border-input bg-card px-2 text-xs">
                  <option value="supporting">Supporting</option>
                  <option value="contradicting">Contradicting</option>
                  <option value="alternative_explanation">Alternative Explanation</option>
                  <option value="neutral">Neutral</option>
                </select>
                <select aria-label="Evidence type" value={evidenceType} onChange={(e) => setEvidenceType(e.target.value)} className="h-9 rounded-md border border-input bg-card px-2 text-xs">
                  <option value="OBSERVED">OBSERVED</option>
                  <option value="USER_SUBMITTED">USER_SUBMITTED</option>
                  <option value="EXPERIMENTAL">EXPERIMENTAL</option>
                  <option value="INFERRED">INFERRED</option>
                  <option value="HYPOTHESIS">HYPOTHESIS</option>
                  <option value="VALIDATED">VALIDATED</option>
                </select>
                <Input className="md:col-span-4" placeholder="Evidence excerpt *" value={excerpt} onChange={(e) => setExcerpt(e.target.value)} required />
                <label className="flex items-center gap-2 md:col-span-2">
                  <input type="checkbox" checked={isIndependent} onChange={(e) => setIsIndependent(e.target.checked)} />
                  Independent source (not a duplicate / repost)
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={isCritical} onChange={(e) => setIsCritical(e.target.checked)} disabled={stance !== "contradicting"} />
                  Critical contradiction (blocks VALIDATED)
                </label>
                <Button type="submit">
                  <Plus className="h-3.5 w-3.5" />
                  Add Evidence
                </Button>
              </form>
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Supporting Evidence ({workspace.evidence_links.filter((e) => e.stance === "supporting").length})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {workspace.evidence_links.filter((e) => e.stance === "supporting").length === 0 ? (
                  <p className="text-muted-foreground">No supporting evidence linked yet.</p>
                ) : (
                  workspace.evidence_links
                    .filter((e) => e.stance === "supporting")
                    .map((e) => (
                      <div key={e.id} className="rounded border border-border bg-elevated/40 p-3">
                        <div className="flex justify-between font-mono text-[10px] uppercase">
                          <span className="text-signal">{e.evidence_type}</span>
                          <span className="text-evidence">{e.source_label}</span>
                        </div>
                        <p className="mt-1 text-foreground">{e.excerpt}</p>
                      </div>
                    ))
                )}
              </CardContent>
            </Card>

            <Card className="border-warning/30">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ShieldAlert className="h-4 w-4 text-warning" />
                  <CardTitle>
                    Contradicting &amp; Alternative Evidence (
                    {workspace.evidence_links.filter((e) => e.stance !== "supporting").length})
                  </CardTitle>
                </div>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {workspace.evidence_links.filter((e) => e.stance !== "supporting").length === 0 ? (
                  <p className="text-muted-foreground">
                    No disconfirming or alternative evidence logged yet — actively look for reasons
                    this opportunity could fail.
                  </p>
                ) : (
                  workspace.evidence_links
                    .filter((e) => e.stance !== "supporting")
                    .map((e) => (
                      <div key={e.id} className="rounded border border-destructive/30 bg-destructive/5 p-3">
                        <div className="flex justify-between font-mono text-[10px] uppercase">
                          <span className="text-destructive">
                            {e.stance.replace(/_/g, " ")} {e.is_critical_contradiction ? "· CRITICAL" : ""}
                          </span>
                          <span className="text-evidence">{e.source_label}</span>
                        </div>
                        <p className="mt-1 text-foreground">{e.excerpt}</p>
                        {e.is_critical_contradiction && !e.resolved && (
                          <Button
                            variant="outline"
                            size="sm"
                            className="mt-2"
                            onClick={async () => {
                              try {
                                await resolveContradictionApi(
                                  tenantId,
                                  e.id,
                                  "Reviewed and addressed via follow-up validation evidence.",
                                  userId
                                );
                                setNotice("Contradiction marked resolved with audit trail.");
                                await reload();
                              } catch (err) {
                                setError(err instanceof Error ? err.message : "Failed to resolve contradiction.");
                              }
                            }}
                          >
                            Mark Investigated &amp; Resolved
                          </Button>
                        )}
                        {e.resolved && (
                          <div className="mt-1 font-mono text-[10px] text-signal">
                            Resolved: {e.resolution_note}
                          </div>
                        )}
                      </div>
                    ))
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </ValidationWorkspaceShell>
  );
}
