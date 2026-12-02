"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ExternalLink,
  Pencil,
  Plus,
  Send,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ConfidencePill, RecordStatusBadge } from "@/components/cuepoint";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  askCuepointApi,
  deleteResearchConversation,
  fetchConversationMessages,
  fetchResearchConversations,
  fetchSystemHealth,
  renameResearchConversation,
  type ResearchConversation,
  type ResearchMessage,
  type SystemHealth,
} from "@/lib/phase3-api";
import type { RecordStatus } from "@/lib/signal-api";
import { useWorkspace } from "@/lib/workspace-context";

const SAMPLE_QUESTIONS = [
  "What are consumers struggling with in daily sunscreen?",
  "Compare our tracked competitors against consumer complaints.",
  "Which consumer problems are accelerating or lack enough history?",
  "Summarize the evidence supporting our top product opportunities.",
];

export default function ResearchAssistantPage() {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [conversations, setConversations] = useState<ResearchConversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ResearchMessage[]>([]);
  const [sysHealth, setSysHealth] = useState<SystemHealth | null>(null);

  const [question, setQuestion] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [brandFilter, setBrandFilter] = useState("");
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameText, setRenameText] = useState("");

  const loadConversations = useCallback(async () => {
    try {
      const [convs, health] = await Promise.all([
        fetchResearchConversations(tenantId, userId),
        fetchSystemHealth(),
      ]);
      setConversations(convs);
      setSysHealth(health);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reach Ask Cuepoint API.");
    }
  }, [tenantId, userId]);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  const selectConversation = useCallback(
    async (convId: string) => {
      setActiveConvId(convId);
      try {
        const msgs = await fetchConversationMessages(tenantId, convId, userId);
        setMessages(msgs);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load messages.");
      }
    },
    [tenantId, userId]
  );

  const handleAsk = async (promptText: string) => {
    const trimmed = promptText.trim();
    if (!trimmed) return;
    setAsking(true);
    setError(null);
    try {
      const res = await askCuepointApi(
        tenantId,
        {
          question: trimmed,
          conversation_id: activeConvId,
          category: categoryFilter || undefined,
          brand: brandFilter || undefined,
        },
        userId
      );
      setActiveConvId(res.conversation.id);
      setQuestion("");
      await loadConversations();
      const updatedMsgs = await fetchConversationMessages(tenantId, res.conversation.id, userId);
      setMessages(updatedMsgs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ask Cuepoint request failed.");
    } finally {
      setAsking(false);
    }
  };

  const handleRename = async (id: string) => {
    if (!renameText.trim()) return;
    await renameResearchConversation(tenantId, id, renameText.trim(), userId);
    setRenamingId(null);
    setRenameText("");
    await loadConversations();
  };

  const handleDelete = async (id: string) => {
    await deleteResearchConversation(tenantId, id, userId);
    if (activeConvId === id) {
      setActiveConvId(null);
      setMessages([]);
    }
    await loadConversations();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-widest text-evidence">
              Ask Cuepoint · Hybrid Grounded RAG Research Analyst
            </span>
            <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight sm:text-4xl">
              Ask Cuepoint
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Retrieves tenant-authorized observations, classifications, competitor records, and
              forecasts first—verifying every citation before rendering an answer.
            </p>
          </div>
          {sysHealth && (
            <span className="rounded border border-border bg-elevated px-2.5 py-1 font-mono text-[11px] text-evidence">
              Engine: {sysHealth.llm.status} ({sysHealth.llm.provider})
            </span>
          )}
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-xs text-destructive">
            <AlertCircle className="mr-1.5 inline h-4 w-4" />
            {error}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Conversation History Sidebar */}
          <Card className="h-fit lg:col-span-3">
            <CardContent className="space-y-3 p-4">
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => {
                  setActiveConvId(null);
                  setMessages([]);
                }}
              >
                <Plus className="h-3.5 w-3.5" />
                New Research Session
              </Button>

              <div className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                Saved Conversations ({conversations.length})
              </div>

              {conversations.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  No persisted sessions yet. Ask a question to start.
                </p>
              ) : (
                <ul className="space-y-1.5">
                  {conversations.map((c) => (
                    <li
                      key={c.id}
                      className={`rounded-md border p-2 text-xs transition-colors ${
                        activeConvId === c.id
                          ? "border-primary bg-primary/5"
                          : "border-border hover:bg-elevated"
                      }`}
                    >
                      {renamingId === c.id ? (
                        <div className="flex gap-1">
                          <Input
                            value={renameText}
                            onChange={(e) => setRenameText(e.target.value)}
                            className="h-7 text-xs"
                          />
                          <Button size="sm" className="h-7 px-2 text-xs" onClick={() => handleRename(c.id)}>
                            Save
                          </Button>
                        </div>
                      ) : (
                        <div className="flex items-center justify-between gap-1">
                          <button
                            type="button"
                            onClick={() => void selectConversation(c.id)}
                            className="min-w-0 flex-1 truncate text-left font-medium"
                          >
                            {c.title}
                          </button>
                          <button
                            type="button"
                            aria-label="Rename conversation"
                            onClick={() => {
                              setRenamingId(c.id);
                              setRenameText(c.title);
                            }}
                            className="p-1 text-evidence hover:text-foreground"
                          >
                            <Pencil className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            aria-label="Delete conversation"
                            onClick={() => void handleDelete(c.id)}
                            className="p-1 text-evidence hover:text-destructive"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          {/* Main Grounded Research Panel */}
          <div className="space-y-4 lg:col-span-9">
            <Card>
              <CardContent className="space-y-3 p-4">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void handleAsk(question);
                  }}
                  className="space-y-3"
                >
                  <div className="flex gap-2">
                    <Input
                      aria-label="Ask Cuepoint research question"
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      placeholder="Ask an evidence-grounded question across your tenant observations, gaps, and forecasts..."
                    />
                    <Button type="submit" disabled={asking}>
                      <Send className="h-4 w-4" />
                      {asking ? "Retrieving..." : "Ask"}
                    </Button>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2">
                    <Input
                      placeholder="Optional category filter (e.g., Sunscreens)"
                      value={categoryFilter}
                      onChange={(e) => setCategoryFilter(e.target.value)}
                      className="h-8 text-xs"
                    />
                    <Input
                      placeholder="Optional brand filter"
                      value={brandFilter}
                      onChange={(e) => setBrandFilter(e.target.value)}
                      className="h-8 text-xs"
                    />
                  </div>
                </form>

                <div className="flex flex-wrap gap-2">
                  {SAMPLE_QUESTIONS.map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      onClick={() => void handleAsk(sample)}
                      className="rounded border border-border bg-elevated/60 px-2.5 py-1 text-left text-[11px] text-muted-foreground hover:border-primary/40 hover:text-foreground"
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </CardContent>
            </Card>

            {/* Messages & Verified Citations */}
            <div className="space-y-4">
              {messages.length === 0 ? (
                <Card>
                  <CardContent className="py-10 text-center text-xs text-muted-foreground">
                    Ask a question above or select a saved research conversation. All retrieved text
                    is sanitized against prompt injection and every citation is verified against
                    authorized tenant records.
                  </CardContent>
                </Card>
              ) : (
                messages.map((msg) =>
                  msg.role === "user" ? (
                    <div
                      key={msg.id}
                      className="rounded-lg border border-primary/25 bg-primary/5 px-4 py-3 text-sm"
                    >
                      <div className="font-mono text-[10px] uppercase text-primary">
                        Research Question · Mode: {msg.research_mode?.replace(/_/g, " ")}
                      </div>
                      <div className="mt-1 font-medium text-foreground">{msg.content}</div>
                    </div>
                  ) : (
                    <Card key={msg.id}>
                      <CardContent className="space-y-4 p-5 text-sm">
                        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
                          <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-primary">
                            Cuepoint Grounded Analysis · {msg.model_provider}
                          </span>
                          {msg.structured_answer && (
                            <ConfidencePill confidence={msg.structured_answer.confidence} />
                          )}
                        </div>

                        {msg.structured_answer ? (
                          <div className="space-y-3.5">
                            <div>
                              <div className="font-mono text-[10px] uppercase text-evidence">
                                Direct Answer
                              </div>
                              <p className="mt-1 leading-relaxed text-foreground">
                                {msg.structured_answer.direct_answer}
                              </p>
                            </div>
                            <div>
                              <div className="font-mono text-[10px] uppercase text-evidence">
                                What the Evidence Shows
                              </div>
                              <p className="mt-1 whitespace-pre-line text-xs leading-relaxed text-muted-foreground">
                                {msg.structured_answer.what_evidence_shows}
                              </p>
                            </div>
                            <div>
                              <div className="font-mono text-[10px] uppercase text-evidence">
                                Why It Matters
                              </div>
                              <p className="mt-1 text-xs leading-relaxed text-foreground">
                                {msg.structured_answer.why_it_matters}
                              </p>
                            </div>
                          </div>
                        ) : (
                          <p>{msg.content}</p>
                        )}

                        {msg.citations.length > 0 && (
                          <div className="space-y-2 border-t border-border pt-3">
                            <div className="font-mono text-[10px] uppercase tracking-wider text-evidence">
                              Verified Supporting Evidence ({msg.citations.length} resolvable citation(s))
                            </div>
                            <div className="space-y-2">
                              {msg.citations.map((cit) => (
                                <div
                                  key={cit.id}
                                  className="rounded border border-border bg-elevated/50 p-3 text-xs"
                                >
                                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px]">
                                    <div className="flex items-center gap-2">
                                      <RecordStatusBadge
                                        status={
                                          (["DEMO", "IMPORTED", "OBSERVED", "ANALYZED", "VALIDATED"].includes(
                                            cit.evidence_status
                                          )
                                            ? cit.evidence_status
                                            : "IMPORTED") as RecordStatus
                                        }
                                      />
                                      <span className="font-semibold text-foreground">
                                        {cit.source_name}
                                      </span>
                                      <span className="text-evidence">[{cit.reference_id}]</span>
                                    </div>
                                    <div className="flex items-center gap-2 text-evidence">
                                      <span>{cit.source_date || ""}</span>
                                      {cit.original_url && (
                                        <a
                                          href={cit.original_url}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="inline-flex items-center gap-0.5 text-primary hover:underline"
                                        >
                                          Source <ExternalLink className="h-3 w-3" />
                                        </a>
                                      )}
                                    </div>
                                  </div>
                                  <p className="mt-1.5 text-foreground">&ldquo;{cit.excerpt}&rdquo;</p>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {msg.structured_answer && (
                          <div className="grid gap-3 border-t border-border pt-3 text-xs sm:grid-cols-2">
                            <div className="rounded border border-warning/35 bg-warning/5 p-3">
                              <div className="font-mono text-[10px] font-semibold uppercase text-warning">
                                Limitations
                              </div>
                              <p className="mt-1 text-muted-foreground">
                                {msg.structured_answer.limitations}
                              </p>
                            </div>
                            <div className="rounded border border-border bg-elevated p-3">
                              <div className="font-mono text-[10px] font-semibold uppercase text-foreground">
                                Recommended Next Action
                              </div>
                              <p className="mt-1 text-muted-foreground">
                                {msg.structured_answer.recommended_next_action}
                              </p>
                            </div>
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  )
                )
              )}
            </div>

            <div className="flex items-center gap-1.5 text-[11px] text-evidence">
              <ShieldCheck className="h-3.5 w-3.5 text-signal" />
              <span>
                Security guardrail: retrieved text is treated strictly as untrusted data;
                unresolvable LLM citations are stripped automatically.
              </span>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
