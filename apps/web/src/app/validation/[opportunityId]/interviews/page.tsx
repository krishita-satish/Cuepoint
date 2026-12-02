"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Download, Plus, Upload } from "lucide-react";
import { ValidationWorkspaceShell } from "@/components/validation-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useValidationWorkspace } from "@/lib/use-validation-workspace";
import {
  createInterviewApi,
  exportInterviewsCsvApi,
  importInterviewsCsvApi,
} from "@/lib/validation-api";

export default function ValidationInterviewsPage() {
  const params = useParams<{ opportunityId: string }>();
  const opportunityId = decodeURIComponent(params.opportunityId || "");
  const { workspace, loading, error, setError, reload, tenantId, userId } =
    useValidationWorkspace(opportunityId);

  const [notice, setNotice] = useState<string | null>(null);
  const [participantCode, setParticipantCode] = useState("");
  const [segment, setSegment] = useState("");
  const [objective, setObjective] = useState("Neutral problem & workaround discovery");
  const [notes, setNotes] = useState("");
  const [painPoints, setPainPoints] = useState("");
  const [existingSolutions, setExistingSolutions] = useState("");
  const [wtpStatement, setWtpStatement] = useState("");
  const [wtpAmount, setWtpAmount] = useState("");
  const [contradicts, setContradicts] = useState(false);

  const proj = workspace?.project;

  const handleSaveInterview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj) return;
    setError(null);
    try {
      await createInterviewApi(
        tenantId,
        proj.id,
        {
          participant_code: participantCode,
          segment: segment || proj.target_segment,
          objective,
          notes,
          pain_points: painPoints.split(",").map((s) => s.trim()).filter(Boolean),
          existing_solutions: existingSolutions.split(",").map((s) => s.trim()).filter(Boolean),
          explicit_wtp_statement: wtpStatement || null,
          wtp_amount: wtpAmount ? Number(wtpAmount) : null,
          contradicts_hypothesis: contradicts,
        },
        userId
      );
      setParticipantCode("");
      setNotes("");
      setPainPoints("");
      setExistingSolutions("");
      setWtpStatement("");
      setWtpAmount("");
      setContradicts(false);
      setNotice("Customer interview persisted.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save interview.");
    }
  };

  const handleImportCsv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !proj) return;
    try {
      const res = await importInterviewsCsvApi(tenantId, proj.id, file, userId);
      setNotice(`Imported ${res.imported_count} interview(s), rejected ${res.rejected_count}.`);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Interview CSV import failed.");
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

      {loading || !workspace || !proj ? (
        <p className="font-mono text-xs text-evidence">Loading customer interviews...</p>
      ) : (
        <div className="space-y-6">
          {/* Neutral Interview Templates */}
          <div className="grid gap-4 lg:grid-cols-2">
            {workspace.interview_templates.map((tpl) => (
              <Card key={tpl.template_id}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-base">{tpl.title}</CardTitle>
                  <CardDescription>{tpl.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  <ol className="list-decimal space-y-1 pl-4 text-xs text-muted-foreground">
                    {tpl.questions.map((q) => (
                      <li key={q}>{q}</li>
                    ))}
                  </ol>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Record Interview + CSV Import/Export */}
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>Record Customer Interview</CardTitle>
                <CardDescription>
                  Use anonymized participant codes (e.g. P-01) for data minimization. Duplicate codes are
                  automatically flagged and deduplicated in validation scoring.
                </CardDescription>
              </div>
              <div className="flex gap-2">
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs hover:bg-elevated">
                  <Upload className="h-3.5 w-3.5" />
                  Import CSV
                  <input type="file" accept=".csv" className="hidden" onChange={(e) => void handleImportCsv(e)} />
                </label>
                <Button variant="outline" size="sm" onClick={() => void exportInterviewsCsvApi(tenantId, proj.id, userId)}>
                  <Download className="h-3.5 w-3.5" />
                  Export CSV
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSaveInterview} className="grid gap-2.5 text-xs md:grid-cols-3">
                <Input placeholder="Participant code (e.g. P-01) *" value={participantCode} onChange={(e) => setParticipantCode(e.target.value)} required />
                <Input placeholder="Segment" value={segment} onChange={(e) => setSegment(e.target.value)} />
                <Input placeholder="Objective *" value={objective} onChange={(e) => setObjective(e.target.value)} required />
                <Input placeholder="Pain points (comma-separated)" value={painPoints} onChange={(e) => setPainPoints(e.target.value)} />
                <Input placeholder="Existing solutions used (comma-separated)" value={existingSolutions} onChange={(e) => setExistingSolutions(e.target.value)} />
                <Input placeholder="Explicit WTP statement (if any)" value={wtpStatement} onChange={(e) => setWtpStatement(e.target.value)} />
                <Input className="md:col-span-2" placeholder="Interview notes & key quotes *" value={notes} onChange={(e) => setNotes(e.target.value)} required />
                <Input type="number" min={0} step="0.01" placeholder="Stated WTP amount (optional)" value={wtpAmount} onChange={(e) => setWtpAmount(e.target.value)} />
                <label className="flex items-center gap-2 text-xs text-muted-foreground md:col-span-2">
                  <input type="checkbox" checked={contradicts} onChange={(e) => setContradicts(e.target.checked)} />
                  This interview contradicts our opportunity hypothesis
                </label>
                <Button type="submit">
                  <Plus className="h-3.5 w-3.5" />
                  Save Interview
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Recorded Interviews */}
          <section className="space-y-3">
            <h2 className="font-display text-xl font-semibold">
              Recorded Interviews ({workspace.interviews.length} interviews · {workspace.participants.length} unique participants)
            </h2>
            {workspace.interviews.length === 0 && (
              <Card>
                <CardContent className="py-8 text-center text-xs text-muted-foreground">
                  No customer interviews recorded yet. Use the neutral discovery templates above and
                  log each unique participant with an anonymized code (e.g. P-01).
                </CardContent>
              </Card>
            )}
            {workspace.interviews.map((iv) => (
              <Card key={iv.id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] uppercase">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-foreground">{iv.participant_alias}</span>
                      <span className="rounded bg-elevated px-2 py-0.5 text-evidence">{iv.participant_segment}</span>
                      {iv.is_repeat_participant && (
                        <span className="rounded bg-warning/10 px-2 py-0.5 text-warning">Repeat Participant</span>
                      )}
                      {iv.contradicts_hypothesis && (
                        <span className="rounded bg-destructive/10 px-2 py-0.5 text-destructive">Contradicts Hypothesis</span>
                      )}
                    </div>
                    <span className="text-evidence">{iv.interview_date.slice(0, 10)}</span>
                  </div>
                  <CardTitle className="text-sm">{iv.objective}</CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5 text-xs text-muted-foreground">
                  <p className="text-foreground">{iv.notes}</p>
                  {iv.pain_points.length > 0 && <div><strong>Pain points:</strong> {iv.pain_points.join(" · ")}</div>}
                  {iv.explicit_wtp_statement && (
                    <div><strong>Stated WTP (hypothetical):</strong> {iv.explicit_wtp_statement}</div>
                  )}
                </CardContent>
              </Card>
            ))}
          </section>
        </div>
      )}
    </ValidationWorkspaceShell>
  );
}
