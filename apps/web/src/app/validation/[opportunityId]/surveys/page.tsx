"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Download, ExternalLink, Plus } from "lucide-react";
import { ValidationWorkspaceShell } from "@/components/validation-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useValidationWorkspace } from "@/lib/use-validation-workspace";
import { createSurveyApi, exportSurveyCsvApi, updateSurveyStatusApi } from "@/lib/validation-api";

export default function ValidationSurveysPage() {
  const params = useParams<{ opportunityId: string }>();
  const opportunityId = decodeURIComponent(params.opportunityId || "");
  const { workspace, loading, error, setError, reload, tenantId, userId } =
    useValidationWorkspace(opportunityId);

  const [notice, setNotice] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [targetResponses, setTargetResponses] = useState("30");
  const [qPrompt, setQPrompt] = useState("How frequently do you experience this problem?");
  const [qType, setQType] = useState("single_choice");
  const [qOptions, setQOptions] = useState("Daily, Weekly, Monthly, Rarely / Never");
  const [questions, setQuestions] = useState<
    Array<{ question_type: string; prompt: string; options: string[]; required: boolean }>
  >([
    {
      question_type: "single_choice",
      prompt: "How frequently do you experience this problem?",
      options: ["Daily", "Weekly", "Monthly", "Rarely / Never"],
      required: true,
    },
    {
      question_type: "rating_scale",
      prompt: "How dissatisfied are you with your current solution? (1 = Satisfied, 5 = Very Frustrated)",
      options: ["1", "2", "3", "4", "5"],
      required: true,
    },
    {
      question_type: "price_selection",
      prompt: "At what price point would you consider switching to a proven alternative?",
      options: ["18", "24", "32", "45"],
      required: true,
    },
  ]);

  const proj = workspace?.project;

  const handleAddQuestion = () => {
    if (!qPrompt.trim()) return;
    setQuestions([
      ...questions,
      {
        question_type: qType,
        prompt: qPrompt.trim(),
        options: qOptions.split(",").map((s) => s.trim()).filter(Boolean),
        required: true,
      },
    ]);
    setQPrompt("");
  };

  const handleCreateSurvey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proj || questions.length === 0) return;
    setError(null);
    try {
      await createSurveyApi(
        tenantId,
        proj.id,
        {
          title,
          description,
          target_segment: proj.target_segment,
          target_responses: Math.max(1, Number(targetResponses) || 30),
          status: "PUBLISHED",
          questions,
        },
        userId
      );
      setTitle("");
      setDescription("");
      setNotice("Survey created and published with a shareable public link.");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create survey.");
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
        <p className="font-mono text-xs text-evidence">Loading surveys...</p>
      ) : (
        <div className="space-y-6">
          {/* Survey Builder */}
          <Card>
            <CardHeader>
              <CardTitle>Survey Builder (9 Question Types)</CardTitle>
              <CardDescription>
                Build and publish shareable surveys with rate-limited, privacy-minimized public
                submission endpoints. Sample sizes and limitations are always displayed prominently.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <form onSubmit={handleCreateSurvey} className="space-y-3">
                <div className="grid gap-2.5 md:grid-cols-3">
                  <Input placeholder="Survey title *" value={title} onChange={(e) => setTitle(e.target.value)} required />
                  <Input placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} />
                  <Input type="number" min={1} placeholder="Target responses" value={targetResponses} onChange={(e) => setTargetResponses(e.target.value)} />
                </div>

                <div className="rounded-md border border-border bg-elevated/40 p-3 space-y-2">
                  <div className="font-mono text-[10px] uppercase text-evidence">
                    Survey Questions ({questions.length})
                  </div>
                  {questions.map((q, idx) => (
                    <div key={idx} className="flex items-center justify-between gap-2 rounded bg-card px-2.5 py-1.5">
                      <span>
                        <strong className="font-mono text-[10px] uppercase text-primary">[{q.question_type}]</strong>{" "}
                        {q.prompt}
                      </span>
                      <button
                        type="button"
                        className="font-mono text-[10px] text-destructive"
                        onClick={() => setQuestions(questions.filter((_, i) => i !== idx))}
                      >
                        Remove
                      </button>
                    </div>
                  ))}
                  <div className="grid gap-2 pt-2 md:grid-cols-4">
                    <select
                      aria-label="Question type"
                      value={qType}
                      onChange={(e) => setQType(e.target.value)}
                      className="h-9 rounded-md border border-input bg-card px-2 text-xs"
                    >
                      {[
                        "single_choice",
                        "multiple_choice",
                        "multiple_select",
                        "rating_scale",
                        "numeric",
                        "short_text",
                        "long_text",
                        "price_selection",
                        "ranking",
                      ].map((t) => (
                        <option key={t} value={t}>
                          {t.replace(/_/g, " ")}
                        </option>
                      ))}
                    </select>
                    <Input placeholder="Question prompt" value={qPrompt} onChange={(e) => setQPrompt(e.target.value)} />
                    <Input placeholder="Options (comma-separated)" value={qOptions} onChange={(e) => setQOptions(e.target.value)} />
                    <Button type="button" variant="outline" onClick={handleAddQuestion}>
                      <Plus className="h-3.5 w-3.5" />
                      Add Question
                    </Button>
                  </div>
                </div>

                <Button type="submit">Publish Shareable Survey</Button>
              </form>
            </CardContent>
          </Card>

          {/* Survey List & Honest Analytics */}
          <section className="space-y-4">
            <h2 className="font-display text-xl font-semibold">
              Surveys &amp; Response Analytics ({workspace.surveys.length})
            </h2>
            {workspace.surveys.length === 0 && (
              <Card>
                <CardContent className="py-8 text-center text-xs text-muted-foreground">
                  No surveys published yet. Build a structured survey above to collect privacy-minimized
                  responses via a shareable link.
                </CardContent>
              </Card>
            )}
            {workspace.surveys.map((s) => {
              const analytics = workspace.surveys_analytics.find((a) => a.survey_id === s.id);
              return (
                <Card key={s.id}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 font-mono text-[10px] uppercase">
                        <span className="rounded bg-primary/10 px-2 py-0.5 text-primary">{s.status}</span>
                        <span className="text-evidence">
                          n={analytics?.total_responses ?? s.response_count} / target {s.target_responses}
                        </span>
                        <span className="text-evidence">
                          Completion: {analytics?.completion_rate_pct ?? 0}%
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {s.status === "PUBLISHED" && (
                          <Link href={`/s/${s.public_slug}`} target="_blank">
                            <Button variant="outline" size="sm">
                              <ExternalLink className="h-3.5 w-3.5" />
                              Public Survey Link
                            </Button>
                          </Link>
                        )}
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={async () => {
                            try {
                              await exportSurveyCsvApi(tenantId, s.id, userId);
                            } catch (err) {
                              setError(err instanceof Error ? err.message : "Survey CSV export failed.");
                            }
                          }}
                        >
                          <Download className="h-3.5 w-3.5" />
                          Export CSV
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={async () => {
                            try {
                              await updateSurveyStatusApi(
                                tenantId,
                                s.id,
                                s.status === "PUBLISHED" ? "CLOSED" : "PUBLISHED",
                                userId
                              );
                              await reload();
                            } catch (err) {
                              setError(err instanceof Error ? err.message : "Status update failed.");
                            }
                          }}
                        >
                          {s.status === "PUBLISHED" ? "Close Survey" : "Reopen"}
                        </Button>
                      </div>
                    </div>
                    <CardTitle className="text-base">{s.title}</CardTitle>
                    {s.description && <CardDescription>{s.description}</CardDescription>}
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    {analytics && analytics.limitations.length > 0 && (
                      <div className="rounded border border-warning/30 bg-warning/5 p-2.5 text-[11px] text-warning">
                        <strong>Sample &amp; Limitations:</strong> {analytics.limitations.join(" ")}
                      </div>
                    )}
                    {analytics && analytics.price_sensitivity_summary && (
                      <div className="rounded bg-elevated/60 p-2.5 font-mono text-[11px]">
                        Median Selected Price: {analytics.price_sensitivity_summary.median_selected_price} (range{" "}
                        {analytics.price_sensitivity_summary.min_price}–{analytics.price_sensitivity_summary.max_price}) ·{" "}
                        {analytics.price_sensitivity_summary.note}
                      </div>
                    )}
                    {analytics &&
                      analytics.question_analytics.map((qa) => (
                        <div key={qa.question_id} className="rounded border border-border bg-card p-2.5">
                          <div className="font-medium text-foreground">{qa.prompt}</div>
                          <div className="mt-1 font-mono text-[11px] text-evidence">
                            Responses: {qa.response_count}
                            {qa.mean !== undefined ? ` · Mean: ${qa.mean} · Median: ${qa.median}` : ""}
                            {Object.keys(qa.distribution).length > 0
                              ? " · " +
                                Object.entries(qa.distribution)
                                  .map(([k, v]) => `${k}: ${v}`)
                                  .join(" | ")
                              : ""}
                          </div>
                        </div>
                      ))}
                  </CardContent>
                </Card>
              );
            })}
          </section>
        </div>
      )}
    </ValidationWorkspaceShell>
  );
}
