"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AlertCircle, ArrowDown, ArrowUp, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { getApiBaseUrl } from "@/lib/signal-api";

interface PublicSurvey {
  public_slug: string;
  title: string;
  description: string;
  target_segment: string;
  status: string;
  questions: Array<{
    id: string;
    question_type: string;
    prompt: string;
    options: string[];
    required: boolean;
  }>;
}

export default function PublicSurveyPage() {
  const params = useParams<{ slug: string }>();
  const slug = params.slug || "";

  const [survey, setSurvey] = useState<PublicSurvey | null>(null);
  const [answers, setAnswers] = useState<Record<string, unknown>>({});
  const [segment, setSegment] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${getApiBaseUrl()}/api/v1/public/surveys/${encodeURIComponent(slug)}`)
      .then(async (res) => {
        if (!res.ok) throw new Error("This survey is closed or unavailable.");
        return (await res.json()) as PublicSurvey;
      })
      .then((s) => {
        setSurvey(s);
        const initial: Record<string, unknown> = {};
        for (const q of s.questions) {
          if (q.question_type === "ranking" && q.options.length > 0) {
            initial[q.id] = [...q.options];
          } else if (q.question_type === "multiple_select") {
            initial[q.id] = [];
          }
        }
        setAnswers(initial);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load survey."));
  }, [slug]);

  const toggleMultiSelect = (qid: string, opt: string) => {
    const cur = Array.isArray(answers[qid]) ? (answers[qid] as string[]) : [];
    const next = cur.includes(opt) ? cur.filter((x) => x !== opt) : [...cur, opt];
    setAnswers({ ...answers, [qid]: next });
  };

  const moveRankItem = (qid: string, index: number, delta: -1 | 1) => {
    const cur = Array.isArray(answers[qid]) ? [...(answers[qid] as string[])] : [];
    const target = index + delta;
    if (target < 0 || target >= cur.length) return;
    [cur[index], cur[target]] = [cur[target], cur[index]];
    setAnswers({ ...answers, [qid]: cur });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch(
        `${getApiBaseUrl()}/api/v1/public/surveys/${encodeURIComponent(slug)}/submit`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            segment: segment || null,
            answers,
            completed: true,
            website_url_hp: "",
          }),
        }
      );
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || `Submission failed (HTTP ${res.status})`);
      }
      setSubmitted(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-2xl px-4 py-12">
      <div className="mb-6 border-b border-border pb-3">
        <span className="font-mono text-[10px] uppercase tracking-widest text-evidence">
          Cuepoint Research Survey · Privacy-Minimized Collection
        </span>
      </div>

      {error && (
        <div role="alert" className="mb-4 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
          <AlertCircle className="mr-1.5 inline h-4 w-4" />
          {error}
        </div>
      )}

      {submitted ? (
        <Card>
          <CardContent className="py-10 text-center text-sm">
            <CheckCircle2 className="mx-auto mb-2 h-8 w-8 text-signal" />
            <h1 className="font-display text-xl font-semibold">Thank you for your response.</h1>
            <p className="mt-1 text-xs text-muted-foreground">
              Your feedback has been recorded anonymously without collecting unnecessary personal data.
            </p>
          </CardContent>
        </Card>
      ) : !survey ? (
        <p className="font-mono text-xs text-evidence">Loading survey...</p>
      ) : (
        <Card>
          <CardHeader>
            <CardTitle className="font-display text-2xl">{survey.title}</CardTitle>
            {survey.description && <CardDescription>{survey.description}</CardDescription>}
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4 text-xs">
              <div className="space-y-1">
                <label className="font-medium text-muted-foreground">
                  Optional: How would you describe your consumer profile / segment?
                </label>
                <Input
                  placeholder={`e.g. ${survey.target_segment}`}
                  value={segment}
                  onChange={(e) => setSegment(e.target.value)}
                />
              </div>

              {survey.questions.map((q) => (
                <div key={q.id} className="space-y-2 rounded border border-border bg-elevated/30 p-3">
                  <label className="block font-medium text-foreground">
                    {q.prompt} {q.required ? "*" : ""}
                  </label>

                  {q.question_type === "multiple_select" && q.options.length > 0 ? (
                    <div className="space-y-1.5">
                      {q.options.map((opt) => {
                        const checked = Array.isArray(answers[q.id]) && (answers[q.id] as string[]).includes(opt);
                        return (
                          <label key={opt} className="flex items-center gap-2 text-xs text-foreground">
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => toggleMultiSelect(q.id, opt)}
                            />
                            {opt}
                          </label>
                        );
                      })}
                    </div>
                  ) : q.question_type === "ranking" && q.options.length > 0 ? (
                    <div className="space-y-1.5">
                      <span className="font-mono text-[10px] text-evidence">
                        Order from highest priority (1) to lowest:
                      </span>
                      {(Array.isArray(answers[q.id]) ? (answers[q.id] as string[]) : q.options).map((opt, idx, arr) => (
                        <div key={opt} className="flex items-center justify-between rounded border border-border bg-card px-2.5 py-1.5">
                          <span>
                            <strong className="font-mono text-primary">#{idx + 1}</strong> {opt}
                          </span>
                          <div className="flex gap-1">
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              disabled={idx === 0}
                              aria-label={`Move ${opt} up`}
                              onClick={() => moveRankItem(q.id, idx, -1)}
                            >
                              <ArrowUp className="h-3 w-3" />
                            </Button>
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              disabled={idx === arr.length - 1}
                              aria-label={`Move ${opt} down`}
                              onClick={() => moveRankItem(q.id, idx, 1)}
                            >
                              <ArrowDown className="h-3 w-3" />
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : q.question_type === "long_text" ? (
                    <textarea
                      aria-label={q.prompt}
                      required={q.required}
                      rows={3}
                      value={String(answers[q.id] ?? "")}
                      onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
                      className="w-full rounded-md border border-input bg-card p-2 text-xs"
                    />
                  ) : q.options.length > 0 &&
                    (q.question_type === "single_choice" ||
                      q.question_type === "multiple_choice" ||
                      q.question_type === "rating_scale" ||
                      q.question_type === "price_selection") ? (
                    <select
                      aria-label={q.prompt}
                      required={q.required}
                      value={String(answers[q.id] ?? "")}
                      onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
                      className="h-9 w-full rounded-md border border-input bg-card px-2.5 text-xs"
                    >
                      <option value="">Select an option...</option>
                      {q.options.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <Input
                      required={q.required}
                      type={q.question_type === "numeric" ? "number" : "text"}
                      value={String(answers[q.id] ?? "")}
                      onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
                    />
                  )}
                </div>
              ))}

              <Button type="submit" disabled={submitting} className="w-full">
                {submitting ? "Submitting..." : "Submit Response"}
              </Button>
            </form>
          </CardContent>
        </Card>
      )}
    </main>
  );
}
