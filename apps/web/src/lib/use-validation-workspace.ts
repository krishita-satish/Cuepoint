"use client";

import { useCallback, useEffect, useState } from "react";
import {
  bootstrapValidationProject,
  fetchValidationWorkspace,
  type ValidationWorkspace,
} from "@/lib/validation-api";
import { useWorkspace } from "@/lib/workspace-context";

export function useValidationWorkspace(opportunityId: string) {
  const { organization, user } = useWorkspace();
  const tenantId = organization?.id || "demo-org-01";
  const userId = user?.id || "demo-user-local";

  const [workspace, setWorkspace] = useState<ValidationWorkspace | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!opportunityId) return;
    setLoading(true);
    try {
      let ws: ValidationWorkspace;
      try {
        ws = await fetchValidationWorkspace(tenantId, opportunityId, userId);
      } catch {
        // Automatically bootstrap validation workspace if arriving directly from Opportunity Radar
        const proj = await bootstrapValidationProject(tenantId, { opportunity_id: opportunityId }, userId);
        ws = await fetchValidationWorkspace(tenantId, proj.id, userId);
      }
      setWorkspace(ws);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load validation workspace.");
    } finally {
      setLoading(false);
    }
  }, [opportunityId, tenantId, userId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { workspace, loading, error, setError, reload, tenantId, userId };
}
