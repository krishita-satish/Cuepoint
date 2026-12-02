"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { getSupabaseBrowserClient, isSupabaseConfigured } from "./supabase/client";
import type { OrganizationProfile, WorkspaceUser } from "./types";

interface WorkspaceContextValue {
  user: WorkspaceUser | null;
  organization: OrganizationProfile | null;
  savedOpportunityIds: string[];
  savedProblemIds: string[];
  theme: "light" | "dark";
  isDemoDataMode: boolean;
  isLoadingAuth: boolean;
  signInDemo: (email: string, fullName: string) => void;
  signInWithSupabase: (email: string, password: string) => Promise<{ error?: string }>;
  signUpWithSupabase: (
    email: string,
    password: string,
    fullName: string
  ) => Promise<{ error?: string; message?: string }>;
  signOut: () => Promise<void>;
  saveOrganizationProfile: (profile: OrganizationProfile) => void;
  toggleSavedOpportunity: (opportunityId: string) => void;
  toggleSavedProblem: (problemId: string) => void;
  toggleTheme: () => void;
}

const STORAGE_KEYS = {
  user: "meridian_demo_user_v1",
  org: "meridian_org_profile_v1",
  savedOpps: "meridian_saved_opps_v1",
  savedProbs: "meridian_saved_probs_v1",
  theme: "meridian_theme_v1",
};

const DEFAULT_DEMO_ORG: OrganizationProfile = {
  id: "demo-org-01",
  name: "Atelier & Form Studio (Demo Workspace)",
  primaryIndustrySlug: "all",
  targetCategories: ["heavyweight-essentials", "sunscreens-spf"],
  targetGeographies: ["India", "United States"],
  trackedCompetitors: [
    "Archetype D2C Streetwear Basics (Demo Benchmark A)",
    "Archetype Indie Gel SPF Brand (Demo Benchmark B)",
  ],
  onboardingCompleted: false,
};

const WorkspaceContext = createContext<WorkspaceContextValue | undefined>(undefined);

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<WorkspaceUser | null>(null);
  const [organization, setOrganization] = useState<OrganizationProfile | null>(null);
  const [savedOpportunityIds, setSavedOpportunityIds] = useState<string[]>(["opp-beau-01", "opp-fash-01"]);
  const [savedProblemIds, setSavedProblemIds] = useState<string[]>(["prob-beau-01"]);
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [isLoadingAuth, setIsLoadingAuth] = useState(true);

  const supabaseEnabled = isSupabaseConfigured();

  useEffect(() => {
    // Hydrate theme & local state cleanly on client
    try {
      const storedTheme = localStorage.getItem(STORAGE_KEYS.theme);
      if (storedTheme === "dark" || storedTheme === "light") {
        setTheme(storedTheme);
        document.documentElement.classList.toggle("dark", storedTheme === "dark");
      }

      const storedOrg = localStorage.getItem(STORAGE_KEYS.org);
      if (storedOrg) {
        setOrganization(JSON.parse(storedOrg) as OrganizationProfile);
      } else {
        setOrganization(DEFAULT_DEMO_ORG);
      }

      const storedSavedOpps = localStorage.getItem(STORAGE_KEYS.savedOpps);
      if (storedSavedOpps) {
        setSavedOpportunityIds(JSON.parse(storedSavedOpps) as string[]);
      }

      const storedSavedProbs = localStorage.getItem(STORAGE_KEYS.savedProbs);
      if (storedSavedProbs) {
        setSavedProblemIds(JSON.parse(storedSavedProbs) as string[]);
      }

      const storedUser = localStorage.getItem(STORAGE_KEYS.user);
      if (storedUser && !supabaseEnabled) {
        setUser(JSON.parse(storedUser) as WorkspaceUser);
      }
    } catch {
      setOrganization(DEFAULT_DEMO_ORG);
    }

    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setIsLoadingAuth(false);
      return;
    }

    supabase.auth.getUser().then(({ data }) => {
      if (data.user) {
        setUser({
          id: data.user.id,
          email: data.user.email ?? "",
          fullName: (data.user.user_metadata?.full_name as string) || data.user.email || "Analyst",
          authMode: "supabase",
        });
      }
      setIsLoadingAuth(false);
    });

    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      if (session?.user) {
        setUser({
          id: session.user.id,
          email: session.user.email ?? "",
          fullName:
            (session.user.user_metadata?.full_name as string) || session.user.email || "Analyst",
          authMode: "supabase",
        });
      } else {
        setUser(null);
      }
    });

    return () => {
      listener.subscription.unsubscribe();
    };
  }, [supabaseEnabled]);

  const signInDemo = useCallback((email: string, fullName: string) => {
    const demoUser: WorkspaceUser = {
      id: "demo-user-local",
      email: email.trim() || "founder@demo.meridian.local",
      fullName: fullName.trim() || "Product Founder (Demo)",
      authMode: "demo_local",
    };
    setUser(demoUser);
    try {
      localStorage.setItem(STORAGE_KEYS.user, JSON.stringify(demoUser));
    } catch {
      // ignore storage errors
    }
  }, []);

  const signInWithSupabase = useCallback(async (email: string, password: string) => {
    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      return { error: "Supabase credentials are not configured. Use Local Demo Session instead." };
    }
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) return { error: error.message };
    return {};
  }, []);

  const signUpWithSupabase = useCallback(
    async (email: string, password: string, fullName: string) => {
      const supabase = getSupabaseBrowserClient();
      if (!supabase) {
        return { error: "Supabase credentials are not configured. Use Local Demo Session instead." };
      }
      const { error } = await supabase.auth.signUp({
        email,
        password,
        options: { data: { full_name: fullName } },
      });
      if (error) return { error: error.message };
      return { message: "Account created. Check your email if confirmation is enabled." };
    },
    []
  );

  const signOut = useCallback(async () => {
    const supabase = getSupabaseBrowserClient();
    if (supabase) {
      await supabase.auth.signOut();
    }
    setUser(null);
    try {
      localStorage.removeItem(STORAGE_KEYS.user);
    } catch {
      // ignore
    }
  }, []);

  const saveOrganizationProfile = useCallback((profile: OrganizationProfile) => {
    setOrganization(profile);
    try {
      localStorage.setItem(STORAGE_KEYS.org, JSON.stringify(profile));
    } catch {
      // ignore
    }
  }, []);

  const toggleSavedOpportunity = useCallback((opportunityId: string) => {
    setSavedOpportunityIds((prev) => {
      const next = prev.includes(opportunityId)
        ? prev.filter((id) => id !== opportunityId)
        : [...prev, opportunityId];
      try {
        localStorage.setItem(STORAGE_KEYS.savedOpps, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  }, []);

  const toggleSavedProblem = useCallback((problemId: string) => {
    setSavedProblemIds((prev) => {
      const next = prev.includes(problemId)
        ? prev.filter((id) => id !== problemId)
        : [...prev, problemId];
      try {
        localStorage.setItem(STORAGE_KEYS.savedProbs, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next = prev === "light" ? "dark" : "light";
      document.documentElement.classList.toggle("dark", next === "dark");
      try {
        localStorage.setItem(STORAGE_KEYS.theme, next);
      } catch {
        // ignore
      }
      return next;
    });
  }, []);

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      user,
      organization,
      savedOpportunityIds,
      savedProblemIds,
      theme,
      isDemoDataMode: !supabaseEnabled,
      isLoadingAuth,
      signInDemo,
      signInWithSupabase,
      signUpWithSupabase,
      signOut,
      saveOrganizationProfile,
      toggleSavedOpportunity,
      toggleSavedProblem,
      toggleTheme,
    }),
    [
      user,
      organization,
      savedOpportunityIds,
      savedProblemIds,
      theme,
      supabaseEnabled,
      isLoadingAuth,
      signInDemo,
      signInWithSupabase,
      signUpWithSupabase,
      signOut,
      saveOrganizationProfile,
      toggleSavedOpportunity,
      toggleSavedProblem,
      toggleTheme,
    ]
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used inside WorkspaceProvider");
  }
  return ctx;
}
