"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Compass, ShieldAlert, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { useWorkspace } from "@/lib/workspace-context";
import { isSupabaseConfigured } from "@/lib/supabase/client";

export default function AuthPage() {
  const router = useRouter();
  const { signInDemo, signInWithSupabase, signUpWithSupabase } = useWorkspace();
  const supabaseReady = isSupabaseConfigured();

  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("founder@atelierform.demo");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("Aanya Mehta");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSupabaseSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);

    if (mode === "signin") {
      const res = await signInWithSupabase(email, password);
      setSubmitting(false);
      if (res.error) {
        setError(res.error);
        return;
      }
      router.push("/dashboard");
    } else {
      const res = await signUpWithSupabase(email, password, fullName);
      setSubmitting(false);
      if (res.error) {
        setError(res.error);
        return;
      }
      setMessage(res.message || "Account created.");
    }
  };

  const handleDemoSession = (e: React.FormEvent) => {
    e.preventDefault();
    signInDemo(email, fullName);
    router.push("/onboarding");
  };

  return (
    <div className="flex min-h-screen flex-col justify-between bg-background px-4 py-10">
      <div className="mx-auto w-full max-w-md">
        <Link href="/" className="mb-8 inline-flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded border border-primary/25 bg-primary text-primary-foreground">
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

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="font-serif text-2xl font-medium">
                {supabaseReady
                  ? mode === "signin"
                    ? "Sign in to workspace"
                    : "Create your account"
                  : "Access Intelligence Workspace"}
              </CardTitle>
              {supabaseReady ? (
                <Badge variant="positive">Supabase Auth</Badge>
              ) : (
                <Badge variant="demo">Local Demo Auth</Badge>
              )}
            </div>
            <CardDescription>
              {supabaseReady
                ? "Authenticate with your organization credentials backed by Supabase Row Level Security."
                : "Supabase environment variables are not set. Start an explicitly labeled Local Demo Session without requiring external credentials."}
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-5">
            {!supabaseReady && (
              <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-950 dark:text-amber-200">
                <div className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Transparent Demo Authentication Mode
                </div>
                <p className="mt-1 leading-relaxed opacity-90">
                  To enable production Supabase Auth &amp; multi-tenant PostgreSQL RLS, populate{" "}
                  <code className="font-mono">NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
                  <code className="font-mono">NEXT_PUBLIC_SUPABASE_ANON_KEY</code> in{" "}
                  <code className="font-mono">.env.local</code>.
                </p>
              </div>
            )}

            {supabaseReady ? (
              <form onSubmit={handleSupabaseSubmit} className="space-y-3.5">
                {mode === "signup" && (
                  <div className="space-y-1.5">
                    <label htmlFor="fullName" className="text-xs font-medium">
                      Full name
                    </label>
                    <Input
                      id="fullName"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Aanya Mehta"
                    />
                  </div>
                )}

                <div className="space-y-1.5">
                  <label htmlFor="email" className="text-xs font-medium">
                    Work email
                  </label>
                  <Input
                    id="email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@brand.com"
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="password" className="text-xs font-medium">
                    Password
                  </label>
                  <Input
                    id="password"
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Minimum 8 characters"
                  />
                </div>

                {error && (
                  <div className="rounded border border-destructive/40 bg-destructive/10 p-2.5 text-xs text-destructive">
                    {error}
                  </div>
                )}
                {message && (
                  <div className="rounded border border-emerald-600/30 bg-emerald-600/10 p-2.5 text-xs text-emerald-800 dark:text-emerald-200">
                    {message}
                  </div>
                )}

                <Button type="submit" className="w-full" disabled={submitting}>
                  {submitting
                    ? "Authenticating..."
                    : mode === "signin"
                      ? "Sign In"
                      : "Create Account"}
                </Button>

                <button
                  type="button"
                  onClick={() => setMode(mode === "signin" ? "signup" : "signin")}
                  className="w-full text-center text-xs text-muted-foreground hover:text-foreground"
                >
                  {mode === "signin"
                    ? "Need an organization account? Create one"
                    : "Already have an account? Sign in"}
                </button>
              </form>
            ) : (
              <form onSubmit={handleDemoSession} className="space-y-3.5">
                <div className="space-y-1.5">
                  <label htmlFor="demoName" className="text-xs font-medium">
                    Your name
                  </label>
                  <Input
                    id="demoName"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="demoEmail" className="text-xs font-medium">
                    Workspace email (stored locally only)
                  </label>
                  <Input
                    id="demoEmail"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>

                <Button type="submit" className="w-full">
                  Enter Demo Workspace &amp; Onboarding
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </form>
            )}

            <div className="flex items-center gap-2 border-t border-border pt-4 text-[11px] text-muted-foreground">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-primary" />
              <span>
                Organization data is isolated by PostgreSQL Row Level Security when Supabase is
                connected.
              </span>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="mt-8 text-center text-xs text-muted-foreground">
        <Link href="/" className="hover:underline">
          ← Return to Meridian overview
        </Link>
      </div>
    </div>
  );
}
