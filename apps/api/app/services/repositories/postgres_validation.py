"""Production PostgreSQL Validation Lab Repository with full Phase 4 CRUD parity.

Implements every method of ValidationRepository against migration 0007_phase4_validation_lab.sql
with parameterized SQL, explicit tenant_id scoping, transactional commits, UTC timestamps,
and soft-archival semantics.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Callable

from app.services.repositories.postgres_repo import to_pg_uuid
from app.services.storage import utc_now_iso

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]


def _iso(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.isoformat()
    return str(val)


def _jl(val: Any, default: Any) -> Any:
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    return json.loads(val)


class PostgresValidationRepository:
    """Full Phase 4 Validation Lab repository for Supabase / PostgreSQL."""

    def __init__(self, database_url: str, *, connect_fn: Callable[[], Any] | None = None) -> None:
        if not database_url and connect_fn is None:
            raise ValueError("DATABASE_URL is required for PostgresValidationRepository.")
        self.database_url = database_url
        self._connect_fn = connect_fn

    def _connect(self):
        if self._connect_fn is not None:
            return self._connect_fn()
        if psycopg is None:
            raise RuntimeError("psycopg package is not installed.")
        return psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=5)

    # ------------------------------------------------------------------
    # Validation Projects
    # ------------------------------------------------------------------
    def _hydrate_project(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "opportunity_id": r["opportunity_id"],
            "classification_id": r.get("classification_id"),
            "title": r["title"],
            "consumer_problem": r["consumer_problem"],
            "target_segment": r["target_segment"],
            "proposed_solution": r["proposed_solution"],
            "product_category": r.get("product_category"),
            "industry_category": r.get("industry_category"),
            "opportunity_score": float(r["opportunity_score"]) if r.get("opportunity_score") is not None else None,
            "demand_stage": r.get("demand_stage"),
            "validation_status": r["validation_status"],
            "problem_validation": _jl(r.get("problem_validation"), {}),
            "demand_validation": _jl(r.get("demand_validation"), {}),
            "competitive_validation": _jl(r.get("competitive_validation"), {}),
            "feasibility_validation": _jl(r.get("feasibility_validation"), {}),
            "validation_thresholds": _jl(r.get("validation_thresholds"), {}),
            "is_demo": bool(r.get("is_demo", False)),
            "archived_at": _iso(r.get("archived_at")),
            "created_by": r["created_by"],
            "created_at": _iso(r.get("created_at")),
            "updated_at": _iso(r.get("updated_at")),
        }

    def create_or_get_project(self, record: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_project(record["tenant_id"], record["opportunity_id"])
        if existing:
            return existing
        pid = to_pg_uuid(record.get("id")) or str(uuid.uuid4())
        tid = to_pg_uuid(record["tenant_id"])
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.validation_projects (
                  id, tenant_id, opportunity_id, classification_id, title, consumer_problem,
                  target_segment, proposed_solution, product_category, industry_category,
                  opportunity_score, demand_stage, validation_status,
                  problem_validation, demand_validation, competitive_validation,
                  feasibility_validation, validation_thresholds,
                  is_demo, created_by, created_at, updated_at
                ) VALUES (
                  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                  %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb,
                  %s, %s, %s, %s
                )
                RETURNING *
                """,
                (
                    pid,
                    tid,
                    record["opportunity_id"],
                    record.get("classification_id"),
                    record["title"],
                    record["consumer_problem"],
                    record["target_segment"],
                    record["proposed_solution"],
                    record.get("product_category"),
                    record.get("industry_category"),
                    record.get("opportunity_score"),
                    record.get("demand_stage"),
                    record.get("validation_status", "UNVALIDATED"),
                    json.dumps(record.get("problem_validation", {})),
                    json.dumps(record.get("demand_validation", {})),
                    json.dumps(record.get("competitive_validation", {})),
                    json.dumps(record.get("feasibility_validation", {})),
                    json.dumps(record.get("validation_thresholds", {})),
                    bool(record.get("is_demo", False)),
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
            row = dict(cur.fetchone())
            conn.commit()
        return self._hydrate_project(row)

    def list_projects(
        self,
        tenant_id: str,
        *,
        status: str | None = None,
        include_archived: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if status and status != "all":
            clauses.append("validation_status = %s")
            params.append(status)
        params.extend([limit, offset])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.validation_projects WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC LIMIT %s OFFSET %s",
                params,
            )
            return [self._hydrate_project(dict(r)) for r in cur.fetchall()]

    def get_project(self, tenant_id: str, project_id_or_opp_id: str) -> dict[str, Any] | None:
        tid = to_pg_uuid(tenant_id)
        try:
            as_uuid = str(uuid.UUID(project_id_or_opp_id))
        except ValueError:
            as_uuid = to_pg_uuid(project_id_or_opp_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM public.validation_projects
                WHERE tenant_id = %s AND (id = %s OR opportunity_id = %s)
                LIMIT 1
                """,
                (tid, as_uuid, project_id_or_opp_id),
            )
            row = cur.fetchone()
        return self._hydrate_project(dict(row)) if row else None

    def update_project(self, tenant_id: str, project_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_project(tenant_id, project_id)
        if not existing:
            return None
        json_cols = {
            "problem_validation", "demand_validation", "competitive_validation",
            "feasibility_validation", "validation_thresholds",
        }
        scalar_cols = {
            "title", "consumer_problem", "target_segment", "proposed_solution",
            "product_category", "industry_category", "opportunity_score", "demand_stage", "validation_status",
        }
        sets = ["updated_at = %s"]
        params: list[Any] = [utc_now_iso()]
        for k, v in updates.items():
            if v is None:
                continue
            if k in json_cols:
                sets.append(f"{k} = %s::jsonb")
                params.append(json.dumps(v))
            elif k in scalar_cols:
                sets.append(f"{k} = %s")
                params.append(v)
        params.extend([to_pg_uuid(tenant_id), to_pg_uuid(existing["id"])])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"UPDATE public.validation_projects SET {', '.join(sets)} WHERE tenant_id = %s AND id = %s RETURNING *",
                params,
            )
            row = cur.fetchone()
            conn.commit()
        return self._hydrate_project(dict(row)) if row else None

    def archive_project(self, tenant_id: str, project_id: str) -> bool:
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE public.validation_projects SET archived_at = %s, updated_at = %s WHERE tenant_id = %s AND (id = %s OR opportunity_id = %s) AND archived_at IS NULL",
                (now, now, to_pg_uuid(tenant_id), to_pg_uuid(project_id), project_id),
            )
            ok = cur.rowcount > 0
            conn.commit()
        return ok

    # ------------------------------------------------------------------
    # Hypotheses
    # ------------------------------------------------------------------
    def _hydrate_hypothesis(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "project_id": str(r["project_id"]),
            "concept_name": r["concept_name"],
            "proposed_solution": r["proposed_solution"],
            "core_value_proposition": r["core_value_proposition"],
            "differentiation": r["differentiation"],
            "target_customer": r["target_customer"],
            "expected_outcome": r["expected_outcome"],
            "main_assumptions": list(r.get("main_assumptions") or []),
            "rejection_reasons": list(r.get("rejection_reasons") or []),
            "evidence_type": r["evidence_type"],
            "status": r["status"],
            "archived_at": _iso(r.get("archived_at")),
            "created_by": r["created_by"],
            "created_at": _iso(r.get("created_at")),
            "updated_at": _iso(r.get("updated_at")),
        }

    def create_hypothesis(self, record: dict[str, Any]) -> dict[str, Any]:
        hid = to_pg_uuid(record.get("id")) or str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.validation_hypotheses (
                  id, tenant_id, project_id, concept_name, proposed_solution,
                  core_value_proposition, differentiation, target_customer, expected_outcome,
                  main_assumptions, rejection_reasons, evidence_type, status,
                  created_by, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    hid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["project_id"]),
                    record["concept_name"],
                    record["proposed_solution"],
                    record["core_value_proposition"],
                    record["differentiation"],
                    record["target_customer"],
                    record["expected_outcome"],
                    record.get("main_assumptions", []),
                    record.get("rejection_reasons", []),
                    record.get("evidence_type", "HYPOTHESIS"),
                    record.get("status", "active"),
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
            row = dict(cur.fetchone())
            conn.commit()
        return self._hydrate_hypothesis(row)

    def list_hypotheses(self, tenant_id: str, project_id: str, *, include_archived: bool = False) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s", "project_id = %s"]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.validation_hypotheses WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
                (to_pg_uuid(tenant_id), to_pg_uuid(project_id)),
            )
            return [self._hydrate_hypothesis(dict(r)) for r in cur.fetchall()]

    def update_hypothesis(self, tenant_id: str, hypothesis_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        allowed = {"concept_name", "proposed_solution", "core_value_proposition", "differentiation", "target_customer", "expected_outcome", "main_assumptions", "rejection_reasons", "status"}
        sets = ["updated_at = %s"]
        params: list[Any] = [utc_now_iso()]
        for k, v in updates.items():
            if k in allowed and v is not None:
                sets.append(f"{k} = %s")
                params.append(v)
        params.extend([to_pg_uuid(tenant_id), to_pg_uuid(hypothesis_id)])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"UPDATE public.validation_hypotheses SET {', '.join(sets)} WHERE tenant_id = %s AND id = %s RETURNING *",
                params,
            )
            row = cur.fetchone()
            conn.commit()
        return self._hydrate_hypothesis(dict(row)) if row else None

    def archive_hypothesis(self, tenant_id: str, hypothesis_id: str) -> bool:
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE public.validation_hypotheses SET archived_at = %s, status = 'archived', updated_at = %s WHERE tenant_id = %s AND id = %s AND archived_at IS NULL",
                (now, now, to_pg_uuid(tenant_id), to_pg_uuid(hypothesis_id)),
            )
            ok = cur.rowcount > 0
            conn.commit()
        return ok

    # ------------------------------------------------------------------
    # Experiments & Results
    # ------------------------------------------------------------------
    def _hydrate_exp(self, r: dict[str, Any], results: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "project_id": str(r["project_id"]),
            "hypothesis_id": str(r["hypothesis_id"]) if r.get("hypothesis_id") else None,
            "name": r["name"],
            "experiment_type": r["experiment_type"],
            "objective": r["objective"],
            "hypothesis": r["hypothesis"],
            "target_segment": r["target_segment"],
            "method": r["method"],
            "sample_size_target": int(r["sample_size_target"]),
            "success_criteria": r["success_criteria"],
            "failure_criteria": r["failure_criteria"],
            "start_date": _iso(r.get("start_date")),
            "end_date": _iso(r.get("end_date")),
            "status": r["status"],
            "interpretation": r.get("interpretation"),
            "next_steps": r.get("next_steps"),
            "is_demo": bool(r.get("is_demo", False)),
            "archived_at": _iso(r.get("archived_at")),
            "created_by": r["created_by"],
            "created_at": _iso(r.get("created_at")),
            "updated_at": _iso(r.get("updated_at")),
            "results": results if results is not None else [],
        }

    def _hydrate_exp_res(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "experiment_id": str(r["experiment_id"]),
            "project_id": str(r["project_id"]),
            "sample_size_actual": int(r["sample_size_actual"]),
            "positive_signals": int(r["positive_signals"]),
            "negative_signals": int(r["negative_signals"]),
            "neutral_signals": int(r["neutral_signals"]),
            "outcome_summary": r["outcome_summary"],
            "metrics": _jl(r.get("metrics"), {}),
            "supporting_evidence_ids": list(r.get("supporting_evidence_ids") or []),
            "evidence_type": r["evidence_type"],
            "passed_success_criteria": r.get("passed_success_criteria"),
            "interpretation": r.get("interpretation"),
            "recorded_by": r["recorded_by"],
            "recorded_at": _iso(r.get("recorded_at")),
        }

    def create_experiment(self, record: dict[str, Any]) -> dict[str, Any]:
        eid = to_pg_uuid(record.get("id")) or str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.val_experiments (
                  id, tenant_id, project_id, hypothesis_id, name, experiment_type,
                  objective, hypothesis, target_segment, method, sample_size_target,
                  success_criteria, failure_criteria, start_date, end_date, status,
                  interpretation, next_steps, is_demo, created_by, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    eid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["project_id"]),
                    to_pg_uuid(record.get("hypothesis_id")),
                    record["name"],
                    record["experiment_type"],
                    record["objective"],
                    record["hypothesis"],
                    record["target_segment"],
                    record["method"],
                    record.get("sample_size_target", 15),
                    record["success_criteria"],
                    record["failure_criteria"],
                    record.get("start_date"),
                    record.get("end_date"),
                    record.get("status", "DRAFT"),
                    record.get("interpretation"),
                    record.get("next_steps"),
                    bool(record.get("is_demo", False)),
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
            row = dict(cur.fetchone())
            conn.commit()
        return self._hydrate_exp(row, [])

    def list_experiments(
        self,
        tenant_id: str,
        project_id: str | None = None,
        *,
        status: str | None = None,
        include_archived: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        tid = to_pg_uuid(tenant_id)
        clauses = ["tenant_id = %s"]
        params: list[Any] = [tid]
        if project_id:
            clauses.append("project_id = %s")
            params.append(to_pg_uuid(project_id))
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if status and status != "all":
            clauses.append("status = %s")
            params.append(status)
        params.extend([limit, offset])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.val_experiments WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT %s OFFSET %s",
                params,
            )
            exps = [dict(r) for r in cur.fetchall()]
            out = []
            for r in exps:
                cur.execute(
                    "SELECT * FROM public.val_experiment_results WHERE tenant_id = %s AND experiment_id = %s ORDER BY recorded_at DESC",
                    (tid, r["id"]),
                )
                res = [self._hydrate_exp_res(dict(rr)) for rr in cur.fetchall()]
                out.append(self._hydrate_exp(r, res))
        return out

    def get_experiment(self, tenant_id: str, experiment_id: str) -> dict[str, Any] | None:
        tid = to_pg_uuid(tenant_id)
        eid = to_pg_uuid(experiment_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM public.val_experiments WHERE tenant_id = %s AND id = %s", (tid, eid))
            r = cur.fetchone()
            if not r:
                return None
            cur.execute(
                "SELECT * FROM public.val_experiment_results WHERE tenant_id = %s AND experiment_id = %s ORDER BY recorded_at DESC",
                (tid, eid),
            )
            res = [self._hydrate_exp_res(dict(rr)) for rr in cur.fetchall()]
        return self._hydrate_exp(dict(r), res)

    def update_experiment(self, tenant_id: str, experiment_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        editable = {
            "name", "experiment_type", "objective", "hypothesis", "target_segment",
            "method", "sample_size_target", "success_criteria", "failure_criteria",
            "start_date", "end_date", "status", "interpretation", "next_steps", "hypothesis_id",
        }
        sets = ["updated_at = %s"]
        params: list[Any] = [utc_now_iso()]
        for k, v in updates.items():
            if k in editable and v is not None:
                sets.append(f"{k} = %s")
                params.append(to_pg_uuid(v) if k == "hypothesis_id" else v)
        params.extend([to_pg_uuid(tenant_id), to_pg_uuid(experiment_id)])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"UPDATE public.val_experiments SET {', '.join(sets)} WHERE tenant_id = %s AND id = %s",
                params,
            )
            ok = cur.rowcount > 0
            conn.commit()
        return self.get_experiment(tenant_id, experiment_id) if ok else None

    def duplicate_experiment(self, tenant_id: str, experiment_id: str, actor_id: str) -> dict[str, Any] | None:
        orig = self.get_experiment(tenant_id, experiment_id)
        if not orig:
            return None
        return self.create_experiment({**orig, "id": None, "name": f"{orig['name']} (Copy)", "status": "DRAFT", "created_by": actor_id})

    def archive_experiment(self, tenant_id: str, experiment_id: str) -> bool:
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE public.val_experiments SET archived_at = %s, updated_at = %s WHERE tenant_id = %s AND id = %s AND archived_at IS NULL",
                (now, now, to_pg_uuid(tenant_id), to_pg_uuid(experiment_id)),
            )
            ok = cur.rowcount > 0
            conn.commit()
        return ok

    def record_experiment_result(self, record: dict[str, Any]) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.val_experiment_results (
                  id, tenant_id, experiment_id, project_id, sample_size_actual,
                  positive_signals, negative_signals, neutral_signals, outcome_summary,
                  metrics, supporting_evidence_ids, evidence_type,
                  passed_success_criteria, interpretation, recorded_by, recorded_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    rid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["experiment_id"]),
                    to_pg_uuid(record["project_id"]),
                    record.get("sample_size_actual", 0),
                    record.get("positive_signals", 0),
                    record.get("negative_signals", 0),
                    record.get("neutral_signals", 0),
                    record["outcome_summary"],
                    json.dumps(record.get("metrics", {})),
                    record.get("supporting_evidence_ids", []),
                    record.get("evidence_type", "EXPERIMENTAL"),
                    record.get("passed_success_criteria"),
                    record.get("interpretation"),
                    record.get("recorded_by", "system"),
                    now,
                ),
            )
            row = dict(cur.fetchone())
            conn.commit()
        return self._hydrate_exp_res(row)

    def list_experiment_results(self, tenant_id: str, project_id: str, experiment_id: str | None = None) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s", "project_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id), to_pg_uuid(project_id)]
        if experiment_id:
            clauses.append("experiment_id = %s")
            params.append(to_pg_uuid(experiment_id))
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.val_experiment_results WHERE {' AND '.join(clauses)} ORDER BY recorded_at DESC",
                params,
            )
            return [self._hydrate_exp_res(dict(r)) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # Interviews & Participants
    # ------------------------------------------------------------------
    def upsert_participant(self, record: dict[str, Any]) -> dict[str, Any]:
        pid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.interview_participants (
                  id, tenant_id, project_id, participant_code, display_alias,
                  segment, geography, acquisition_channel, is_repeat_participant, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, false, %s)
                ON CONFLICT (tenant_id, project_id, participant_code) DO UPDATE SET
                  is_repeat_participant = true
                RETURNING *
                """,
                (
                    pid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["project_id"]),
                    record["participant_code"],
                    record.get("display_alias") or record["participant_code"],
                    record["segment"],
                    record.get("geography", "Unspecified"),
                    record.get("acquisition_channel"),
                    now,
                ),
            )
            row = dict(cur.fetchone())
            conn.commit()
        return {
            "id": str(row["id"]),
            "tenant_id": str(row["tenant_id"]),
            "project_id": str(row["project_id"]),
            "participant_code": row["participant_code"],
            "display_alias": row["display_alias"],
            "segment": row["segment"],
            "geography": row.get("geography"),
            "acquisition_channel": row.get("acquisition_channel"),
            "is_repeat_participant": bool(row.get("is_repeat_participant", False)),
            "created_at": _iso(row.get("created_at")),
        }

    def list_participants(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.interview_participants WHERE tenant_id = %s AND project_id = %s ORDER BY created_at DESC",
                (to_pg_uuid(tenant_id), to_pg_uuid(project_id)),
            )
            return [
                {
                    "id": str(r["id"]),
                    "tenant_id": str(r["tenant_id"]),
                    "project_id": str(r["project_id"]),
                    "participant_code": r["participant_code"],
                    "display_alias": r["display_alias"],
                    "segment": r["segment"],
                    "geography": r.get("geography"),
                    "acquisition_channel": r.get("acquisition_channel"),
                    "is_repeat_participant": bool(r.get("is_repeat_participant", False)),
                    "created_at": _iso(r.get("created_at")),
                }
                for r in cur.fetchall()
            ]

    def create_interview(self, record: dict[str, Any], qa_responses: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        iid = str(uuid.uuid4())
        tid = to_pg_uuid(record["tenant_id"])
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.customer_interviews (
                  id, tenant_id, project_id, experiment_id, participant_id, interview_date,
                  objective, notes, pain_points, existing_solutions, unmet_needs,
                  purchase_behaviour, explicit_wtp_statement, wtp_amount, wtp_currency,
                  contradicts_hypothesis, follow_up_required, follow_up_notes,
                  evidence_type, recorded_by, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    iid,
                    tid,
                    to_pg_uuid(record["project_id"]),
                    to_pg_uuid(record.get("experiment_id")),
                    to_pg_uuid(record["participant_id"]),
                    record.get("interview_date") or now,
                    record["objective"],
                    record.get("notes", ""),
                    record.get("pain_points", []),
                    record.get("existing_solutions", []),
                    record.get("unmet_needs", []),
                    record.get("purchase_behaviour"),
                    record.get("explicit_wtp_statement"),
                    record.get("wtp_amount"),
                    record.get("wtp_currency", "USD"),
                    bool(record.get("contradicts_hypothesis", False)),
                    bool(record.get("follow_up_required", False)),
                    record.get("follow_up_notes"),
                    record.get("evidence_type", "USER_SUBMITTED"),
                    record.get("recorded_by", "system"),
                    now,
                ),
            )
            for qa in qa_responses or []:
                cur.execute(
                    """
                    INSERT INTO public.interview_responses (
                      id, tenant_id, interview_id, question_text, response_text, is_leading_flagged, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (str(uuid.uuid4()), tid, iid, qa["question_text"], qa["response_text"], bool(qa.get("is_leading_flagged", False)), now),
                )
            conn.commit()
        items = [i for i in self.list_interviews(record["tenant_id"], record["project_id"]) if i["id"] == iid]
        return items[0] if items else {"id": iid, **record, "responses": qa_responses or [], "created_at": now}

    def list_interviews(self, tenant_id: str, project_id: str, *, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        tid = to_pg_uuid(tenant_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT ci.*, p.participant_code, p.display_alias, p.segment AS participant_segment,
                       p.geography AS participant_geography, p.is_repeat_participant
                FROM public.customer_interviews ci
                JOIN public.interview_participants p ON p.id = ci.participant_id
                WHERE ci.tenant_id = %s AND ci.project_id = %s
                ORDER BY ci.interview_date DESC, ci.created_at DESC
                LIMIT %s OFFSET %s
                """,
                (tid, to_pg_uuid(project_id), limit, offset),
            )
            rows = [dict(r) for r in cur.fetchall()]
            out = []
            for r in rows:
                cur.execute(
                    "SELECT * FROM public.interview_responses WHERE tenant_id = %s AND interview_id = %s ORDER BY created_at ASC",
                    (tid, r["id"]),
                )
                qas = [
                    {
                        "id": str(q["id"]),
                        "question_text": q["question_text"],
                        "response_text": q["response_text"],
                        "is_leading_flagged": bool(q.get("is_leading_flagged", False)),
                    }
                    for q in cur.fetchall()
                ]
                out.append(
                    {
                        "id": str(r["id"]),
                        "tenant_id": str(r["tenant_id"]),
                        "project_id": str(r["project_id"]),
                        "experiment_id": str(r["experiment_id"]) if r.get("experiment_id") else None,
                        "participant_id": str(r["participant_id"]),
                        "participant_code": r["participant_code"],
                        "participant_alias": r["display_alias"],
                        "participant_segment": r["participant_segment"],
                        "participant_geography": r.get("participant_geography"),
                        "is_repeat_participant": bool(r.get("is_repeat_participant", False)),
                        "interview_date": _iso(r.get("interview_date")),
                        "objective": r["objective"],
                        "notes": r.get("notes", ""),
                        "pain_points": list(r.get("pain_points") or []),
                        "existing_solutions": list(r.get("existing_solutions") or []),
                        "unmet_needs": list(r.get("unmet_needs") or []),
                        "purchase_behaviour": r.get("purchase_behaviour"),
                        "explicit_wtp_statement": r.get("explicit_wtp_statement"),
                        "wtp_amount": float(r["wtp_amount"]) if r.get("wtp_amount") is not None else None,
                        "wtp_currency": r.get("wtp_currency", "USD"),
                        "contradicts_hypothesis": bool(r.get("contradicts_hypothesis", False)),
                        "follow_up_required": bool(r.get("follow_up_required", False)),
                        "follow_up_notes": r.get("follow_up_notes"),
                        "evidence_type": r["evidence_type"],
                        "recorded_by": r["recorded_by"],
                        "responses": qas,
                        "created_at": _iso(r.get("created_at")),
                    }
                )
        return out

    # ------------------------------------------------------------------
    # Surveys (Tenant + Public)
    # ------------------------------------------------------------------
    def _hydrate_survey(self, r: dict[str, Any], qs: list[dict[str, Any]], resp_count: int) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "project_id": str(r["project_id"]),
            "experiment_id": str(r["experiment_id"]) if r.get("experiment_id") else None,
            "public_slug": r["public_slug"],
            "title": r["title"],
            "description": r.get("description", ""),
            "target_segment": r["target_segment"],
            "status": r["status"],
            "target_responses": int(r["target_responses"]),
            "allow_multiple_per_device": bool(r.get("allow_multiple_per_device", False)),
            "response_count": resp_count,
            "questions": [
                {
                    "id": str(q["id"]),
                    "position": int(q["position"]),
                    "question_type": q["question_type"],
                    "prompt": q["prompt"],
                    "options": _jl(q.get("options"), []),
                    "required": bool(q.get("required", True)),
                    "config": _jl(q.get("config"), {}),
                }
                for q in qs
            ],
            "created_by": r["created_by"],
            "published_at": _iso(r.get("published_at")),
            "closed_at": _iso(r.get("closed_at")),
            "created_at": _iso(r.get("created_at")),
            "updated_at": _iso(r.get("updated_at")),
        }

    def create_survey(self, record: dict[str, Any], questions: list[dict[str, Any]]) -> dict[str, Any]:
        sid = str(uuid.uuid4())
        tid = to_pg_uuid(record["tenant_id"])
        slug = record.get("public_slug") or f"sv-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        status = record.get("status", "DRAFT")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.validation_surveys (
                  id, tenant_id, project_id, experiment_id, public_slug, title, description,
                  target_segment, status, target_responses, allow_multiple_per_device,
                  created_by, published_at, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    sid,
                    tid,
                    to_pg_uuid(record["project_id"]),
                    to_pg_uuid(record.get("experiment_id")),
                    slug,
                    record["title"],
                    record.get("description", ""),
                    record["target_segment"],
                    status,
                    record.get("target_responses", 30),
                    bool(record.get("allow_multiple_per_device", False)),
                    record.get("created_by", "system"),
                    now if status == "PUBLISHED" else None,
                    now,
                    now,
                ),
            )
            for idx, q in enumerate(questions):
                cur.execute(
                    """
                    INSERT INTO public.survey_questions (
                      id, tenant_id, survey_id, position, question_type, prompt,
                      options, required, config, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s::jsonb, %s)
                    """,
                    (
                        str(uuid.uuid4()),
                        tid,
                        sid,
                        q.get("position", idx),
                        q["question_type"],
                        q["prompt"],
                        json.dumps(q.get("options", [])),
                        bool(q.get("required", True)),
                        json.dumps(q.get("config", {})),
                        now,
                    ),
                )
            conn.commit()
        return self.get_survey(record["tenant_id"], sid)  # type: ignore[return-value]

    def list_surveys(self, tenant_id: str, project_id: str, *, include_archived: bool = False) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s", "project_id = %s"]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.validation_surveys WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
                (to_pg_uuid(tenant_id), to_pg_uuid(project_id)),
            )
            rows = [dict(r) for r in cur.fetchall()]
            out = []
            for r in rows:
                cur.execute("SELECT * FROM public.survey_questions WHERE survey_id = %s ORDER BY position ASC", (r["id"],))
                qs = [dict(q) for q in cur.fetchall()]
                cur.execute("SELECT COUNT(*) AS cnt FROM public.survey_responses WHERE survey_id = %s", (r["id"],))
                cnt = int((cur.fetchone() or {}).get("cnt", 0))
                out.append(self._hydrate_survey(r, qs, cnt))
        return out

    def get_survey(self, tenant_id: str, survey_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.validation_surveys WHERE tenant_id = %s AND id = %s",
                (to_pg_uuid(tenant_id), to_pg_uuid(survey_id)),
            )
            r = cur.fetchone()
            if not r:
                return None
            r = dict(r)
            cur.execute("SELECT * FROM public.survey_questions WHERE survey_id = %s ORDER BY position ASC", (r["id"],))
            qs = [dict(q) for q in cur.fetchall()]
            cur.execute("SELECT COUNT(*) AS cnt FROM public.survey_responses WHERE survey_id = %s", (r["id"],))
            cnt = int((cur.fetchone() or {}).get("cnt", 0))
        return self._hydrate_survey(r, qs, cnt)

    def get_public_survey_by_slug(self, public_slug: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.validation_surveys WHERE public_slug = %s AND archived_at IS NULL",
                (public_slug,),
            )
            r = cur.fetchone()
            if not r:
                return None
            r = dict(r)
            cur.execute("SELECT * FROM public.survey_questions WHERE survey_id = %s ORDER BY position ASC", (r["id"],))
            qs = [dict(q) for q in cur.fetchall()]
        return self._hydrate_survey(r, qs, 0)

    def update_survey_status(self, tenant_id: str, survey_id: str, status: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.validation_surveys
                SET status = %s,
                    published_at = CASE WHEN %s = 'PUBLISHED' THEN COALESCE(published_at, %s) ELSE published_at END,
                    closed_at = CASE WHEN %s = 'CLOSED' THEN %s ELSE closed_at END,
                    updated_at = %s
                WHERE tenant_id = %s AND id = %s
                """,
                (status, status, now, status, now, now, to_pg_uuid(tenant_id), to_pg_uuid(survey_id)),
            )
            ok = cur.rowcount > 0
            conn.commit()
        return self.get_survey(tenant_id, survey_id) if ok else None

    def submit_survey_response(self, record: dict[str, Any]) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.survey_responses (
                  id, tenant_id, survey_id, respondent_hash, segment, answers,
                  completed, is_demo, evidence_type, submitted_at
                ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s)
                """,
                (
                    rid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["survey_id"]),
                    record["respondent_hash"],
                    record.get("segment"),
                    json.dumps(record.get("answers", {})),
                    bool(record.get("completed", True)),
                    bool(record.get("is_demo", False)),
                    record.get("evidence_type", "USER_SUBMITTED"),
                    now,
                ),
            )
            conn.commit()
        return {"id": rid, "survey_id": record["survey_id"], "submitted_at": now}

    def list_survey_responses(self, tenant_id: str, survey_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.survey_responses WHERE tenant_id = %s AND survey_id = %s ORDER BY submitted_at DESC",
                (to_pg_uuid(tenant_id), to_pg_uuid(survey_id)),
            )
            return [
                {
                    "id": str(r["id"]),
                    "survey_id": str(r["survey_id"]),
                    "respondent_hash": r["respondent_hash"],
                    "segment": r.get("segment"),
                    "answers": _jl(r.get("answers"), {}),
                    "completed": bool(r.get("completed", True)),
                    "is_demo": bool(r.get("is_demo", False)),
                    "evidence_type": r["evidence_type"],
                    "submitted_at": _iso(r.get("submitted_at")),
                }
                for r in cur.fetchall()
            ]

    # ------------------------------------------------------------------
    # Landing Pages, Events & Waitlist
    # ------------------------------------------------------------------
    def _hydrate_lp(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "project_id": str(r["project_id"]),
            "experiment_id": str(r["experiment_id"]) if r.get("experiment_id") else None,
            "public_slug": r["public_slug"],
            "product_concept": r["product_concept"],
            "headline": r["headline"],
            "value_proposition": r["value_proposition"],
            "target_audience": r["target_audience"],
            "primary_cta": r["primary_cta"],
            "price_display": r.get("price_display"),
            "duration_days": int(r["duration_days"]),
            "success_criteria": r["success_criteria"],
            "status": r["status"],
            "is_demo": bool(r.get("is_demo", False)),
            "created_by": r["created_by"],
            "created_at": _iso(r.get("created_at")),
            "updated_at": _iso(r.get("updated_at")),
        }

    def create_landing_page(self, record: dict[str, Any]) -> dict[str, Any]:
        lid = str(uuid.uuid4())
        slug = record.get("public_slug") or f"lp-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.landing_page_experiments (
                  id, tenant_id, project_id, experiment_id, public_slug, product_concept,
                  headline, value_proposition, target_audience, primary_cta, price_display,
                  duration_days, success_criteria, status, is_demo, created_by, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    lid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["project_id"]),
                    to_pg_uuid(record.get("experiment_id")),
                    slug,
                    record["product_concept"],
                    record["headline"],
                    record["value_proposition"],
                    record["target_audience"],
                    record.get("primary_cta", "Join Early-Access Waitlist"),
                    record.get("price_display"),
                    record.get("duration_days", 14),
                    record["success_criteria"],
                    record.get("status", "PUBLISHED"),
                    bool(record.get("is_demo", False)),
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
            row = dict(cur.fetchone())
            conn.commit()
        item = self._hydrate_lp(row)
        item["stats"] = self.get_landing_page_stats(record["tenant_id"], lid)
        return item

    def list_landing_pages(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.landing_page_experiments WHERE tenant_id = %s AND project_id = %s AND archived_at IS NULL ORDER BY created_at DESC",
                (to_pg_uuid(tenant_id), to_pg_uuid(project_id)),
            )
            rows = [dict(r) for r in cur.fetchall()]
        out = []
        for r in rows:
            item = self._hydrate_lp(r)
            item["stats"] = self.get_landing_page_stats(tenant_id, item["id"])
            out.append(item)
        return out

    def get_public_landing_page_by_slug(self, public_slug: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.landing_page_experiments WHERE public_slug = %s AND archived_at IS NULL",
                (public_slug,),
            )
            r = cur.fetchone()
        return self._hydrate_lp(dict(r)) if r else None

    def update_landing_page_status(self, tenant_id: str, landing_page_id: str, status: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE public.landing_page_experiments SET status = %s, updated_at = %s WHERE tenant_id = %s AND id = %s RETURNING *",
                (status, now, to_pg_uuid(tenant_id), to_pg_uuid(landing_page_id)),
            )
            r = cur.fetchone()
            conn.commit()
        if not r:
            return None
        item = self._hydrate_lp(dict(r))
        item["stats"] = self.get_landing_page_stats(tenant_id, item["id"])
        return item

    def record_landing_page_event(self, record: dict[str, Any]) -> dict[str, Any]:
        eid = str(uuid.uuid4())
        now = record.get("occurred_at") or utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.landing_page_events (
                  id, tenant_id, landing_page_id, event_type, visitor_hash,
                  traffic_source, is_demo, metadata, occurred_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                """,
                (
                    eid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["landing_page_id"]),
                    record["event_type"],
                    record["visitor_hash"],
                    record.get("traffic_source", "direct"),
                    bool(record.get("is_demo", False)),
                    json.dumps(record.get("metadata", {})),
                    now,
                ),
            )
            conn.commit()
        return {"id": eid, "event_type": record["event_type"], "occurred_at": now}

    def register_waitlist(self, record: dict[str, Any]) -> dict[str, Any]:
        wid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.waitlist_registrations (
                  id, tenant_id, landing_page_id, contact_hash, contact_label,
                  segment, traffic_source, stated_note, is_demo, evidence_type, registered_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (landing_page_id, contact_hash) DO NOTHING
                """,
                (
                    wid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["landing_page_id"]),
                    record["contact_hash"],
                    record["contact_label"],
                    record.get("segment"),
                    record.get("traffic_source", "direct"),
                    record.get("stated_note"),
                    bool(record.get("is_demo", False)),
                    record.get("evidence_type", "EXPERIMENTAL"),
                    now,
                ),
            )
            dedup = cur.rowcount == 0
            conn.commit()
        return {"id": wid, "deduplicated": dedup, "registered_at": now}

    def get_landing_page_stats(self, tenant_id: str, landing_page_id: str) -> dict[str, Any]:
        tid = to_pg_uuid(tenant_id)
        lid = to_pg_uuid(landing_page_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT event_type, visitor_hash, traffic_source, is_demo FROM public.landing_page_events WHERE tenant_id = %s AND landing_page_id = %s",
                (tid, lid),
            )
            ev_rows = [dict(r) for r in cur.fetchall()]
            cur.execute(
                "SELECT is_demo, traffic_source FROM public.waitlist_registrations WHERE tenant_id = %s AND landing_page_id = %s",
                (tid, lid),
            )
            wl_rows = [dict(r) for r in cur.fetchall()]

        real_visits = [r for r in ev_rows if r["event_type"] == "page_visit" and not r["is_demo"]]
        demo_visits = [r for r in ev_rows if r["event_type"] == "page_visit" and r["is_demo"]]
        real_clicks = [r for r in ev_rows if r["event_type"] == "cta_click" and not r["is_demo"]]
        real_wl = [r for r in wl_rows if not r["is_demo"]]
        demo_wl = [r for r in wl_rows if r["is_demo"]]
        unique_visitors = len({r["visitor_hash"] for r in real_visits})
        sources: dict[str, int] = {}
        for r in real_visits:
            src = r.get("traffic_source") or "direct"
            sources[src] = sources.get(src, 0) + 1
        conv_rate = round((len(real_wl) / unique_visitors) * 100.0, 2) if unique_visitors > 0 else 0.0
        return {
            "page_visits": len(real_visits),
            "unique_visitors": unique_visitors,
            "cta_clicks": len(real_clicks),
            "waitlist_registrations": len(real_wl),
            "conversion_rate_pct": conv_rate,
            "traffic_sources": sources,
            "demo_visits": len(demo_visits),
            "demo_waitlist_registrations": len(demo_wl),
        }

    # ------------------------------------------------------------------
    # Pricing / Willingness-to-Pay
    # ------------------------------------------------------------------
    def create_pricing_experiment(self, record: dict[str, Any]) -> dict[str, Any]:
        pid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.pricing_experiments (
                  id, tenant_id, project_id, experiment_id, name, method, proposed_price,
                  currency, pricing_model, target_segment, test_price_points,
                  evidence_source, status, created_by, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    pid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["project_id"]),
                    to_pg_uuid(record.get("experiment_id")),
                    record["name"],
                    record["method"],
                    record["proposed_price"],
                    record.get("currency", "USD"),
                    record.get("pricing_model", "one_time"),
                    record["target_segment"],
                    record.get("test_price_points", []),
                    record.get("evidence_source", "direct_research"),
                    record.get("status", "ACTIVE"),
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
            r = dict(cur.fetchone())
            conn.commit()
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "project_id": str(r["project_id"]),
            "experiment_id": str(r["experiment_id"]) if r.get("experiment_id") else None,
            "name": r["name"],
            "method": r["method"],
            "proposed_price": float(r["proposed_price"]),
            "currency": r["currency"],
            "pricing_model": r["pricing_model"],
            "target_segment": r["target_segment"],
            "test_price_points": [float(x) for x in (r.get("test_price_points") or [])],
            "evidence_source": r["evidence_source"],
            "status": r["status"],
            "created_by": r["created_by"],
            "created_at": _iso(r.get("created_at")),
        }

    def list_pricing_experiments(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.pricing_experiments WHERE tenant_id = %s AND project_id = %s AND archived_at IS NULL ORDER BY created_at DESC",
                (to_pg_uuid(tenant_id), to_pg_uuid(project_id)),
            )
            return [
                {
                    "id": str(r["id"]),
                    "tenant_id": str(r["tenant_id"]),
                    "project_id": str(r["project_id"]),
                    "experiment_id": str(r["experiment_id"]) if r.get("experiment_id") else None,
                    "name": r["name"],
                    "method": r["method"],
                    "proposed_price": float(r["proposed_price"]),
                    "currency": r["currency"],
                    "pricing_model": r["pricing_model"],
                    "target_segment": r["target_segment"],
                    "test_price_points": [float(x) for x in (r.get("test_price_points") or [])],
                    "evidence_source": r["evidence_source"],
                    "status": r["status"],
                    "created_by": r["created_by"],
                    "created_at": _iso(r.get("created_at")),
                }
                for r in cur.fetchall()
            ]

    def record_pricing_response(self, record: dict[str, Any]) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.pricing_responses (
                  id, tenant_id, pricing_experiment_id, respondent_code, segment,
                  behaviour_type, tested_price, would_buy, actual_amount_paid,
                  vw_too_cheap, vw_bargain, vw_expensive, vw_too_expensive,
                  evidence_source, notes, recorded_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    rid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["pricing_experiment_id"]),
                    record["respondent_code"],
                    record.get("segment"),
                    record["behaviour_type"],
                    record.get("tested_price"),
                    record.get("would_buy"),
                    record.get("actual_amount_paid"),
                    record.get("vw_too_cheap"),
                    record.get("vw_bargain"),
                    record.get("vw_expensive"),
                    record.get("vw_too_expensive"),
                    record.get("evidence_source", "user_entry"),
                    record.get("notes"),
                    now,
                ),
            )
            r = dict(cur.fetchone())
            conn.commit()
        return {
            "id": str(r["id"]),
            "pricing_experiment_id": str(r["pricing_experiment_id"]),
            "respondent_code": r["respondent_code"],
            "segment": r.get("segment"),
            "behaviour_type": r["behaviour_type"],
            "tested_price": float(r["tested_price"]) if r.get("tested_price") is not None else None,
            "would_buy": r.get("would_buy"),
            "actual_amount_paid": float(r["actual_amount_paid"]) if r.get("actual_amount_paid") is not None else None,
            "vw_too_cheap": float(r["vw_too_cheap"]) if r.get("vw_too_cheap") is not None else None,
            "vw_bargain": float(r["vw_bargain"]) if r.get("vw_bargain") is not None else None,
            "vw_expensive": float(r["vw_expensive"]) if r.get("vw_expensive") is not None else None,
            "vw_too_expensive": float(r["vw_too_expensive"]) if r.get("vw_too_expensive") is not None else None,
            "evidence_source": r["evidence_source"],
            "notes": r.get("notes"),
            "recorded_at": _iso(r.get("recorded_at")),
        }

    def list_pricing_responses(self, tenant_id: str, pricing_experiment_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.pricing_responses WHERE tenant_id = %s AND pricing_experiment_id = %s ORDER BY recorded_at DESC",
                (to_pg_uuid(tenant_id), to_pg_uuid(pricing_experiment_id)),
            )
            return [
                {
                    "id": str(r["id"]),
                    "pricing_experiment_id": str(r["pricing_experiment_id"]),
                    "respondent_code": r["respondent_code"],
                    "segment": r.get("segment"),
                    "behaviour_type": r["behaviour_type"],
                    "tested_price": float(r["tested_price"]) if r.get("tested_price") is not None else None,
                    "would_buy": r.get("would_buy"),
                    "actual_amount_paid": float(r["actual_amount_paid"]) if r.get("actual_amount_paid") is not None else None,
                    "vw_too_cheap": float(r["vw_too_cheap"]) if r.get("vw_too_cheap") is not None else None,
                    "vw_bargain": float(r["vw_bargain"]) if r.get("vw_bargain") is not None else None,
                    "vw_expensive": float(r["vw_expensive"]) if r.get("vw_expensive") is not None else None,
                    "vw_too_expensive": float(r["vw_too_expensive"]) if r.get("vw_too_expensive") is not None else None,
                    "evidence_source": r["evidence_source"],
                    "notes": r.get("notes"),
                    "recorded_at": _iso(r.get("recorded_at")),
                }
                for r in cur.fetchall()
            ]

    # ------------------------------------------------------------------
    # Evidence Links, Assessments, Decisions & Audits
    # ------------------------------------------------------------------
    def _hydrate_ev_link(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "project_id": str(r["project_id"]),
            "source_kind": r["source_kind"],
            "source_ref_id": r.get("source_ref_id"),
            "source_label": r["source_label"],
            "collection_method": r["collection_method"],
            "collection_date": _iso(r.get("collection_date")),
            "excerpt": r["excerpt"],
            "stance": r["stance"],
            "evidence_type": r["evidence_type"],
            "is_independent": bool(r.get("is_independent", True)),
            "is_user_submitted": bool(r.get("is_user_submitted", False)),
            "is_inferred": bool(r.get("is_inferred", False)),
            "is_critical_contradiction": bool(r.get("is_critical_contradiction", False)),
            "resolved": bool(r.get("resolved", False)),
            "resolution_note": r.get("resolution_note"),
            "created_by": r["created_by"],
            "created_at": _iso(r.get("created_at")),
        }

    def add_evidence_link(self, record: dict[str, Any]) -> dict[str, Any]:
        lid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.validation_evidence_links (
                  id, tenant_id, project_id, source_kind, source_ref_id, source_label,
                  collection_method, collection_date, excerpt, stance, evidence_type,
                  is_independent, is_user_submitted, is_inferred, is_critical_contradiction,
                  resolved, resolution_note, created_by, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, false, NULL, %s, %s)
                RETURNING *
                """,
                (
                    lid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["project_id"]),
                    record["source_kind"],
                    record.get("source_ref_id"),
                    record["source_label"],
                    record["collection_method"],
                    record.get("collection_date") or now,
                    record["excerpt"],
                    record["stance"],
                    record["evidence_type"],
                    bool(record.get("is_independent", True)),
                    bool(record.get("is_user_submitted", False)),
                    bool(record.get("is_inferred", False)),
                    bool(record.get("is_critical_contradiction", False)),
                    record.get("created_by", "system"),
                    now,
                ),
            )
            r = dict(cur.fetchone())
            conn.commit()
        return self._hydrate_ev_link(r)

    def list_evidence_links(self, tenant_id: str, project_id: str, *, stance: str | None = None) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s", "project_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id), to_pg_uuid(project_id)]
        if stance and stance != "all":
            clauses.append("stance = %s")
            params.append(stance)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.validation_evidence_links WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
                params,
            )
            return [self._hydrate_ev_link(dict(r)) for r in cur.fetchall()]

    def resolve_contradiction(self, tenant_id: str, link_id: str, resolution_note: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE public.validation_evidence_links SET resolved = true, resolution_note = %s WHERE tenant_id = %s AND id = %s RETURNING *",
                (resolution_note, to_pg_uuid(tenant_id), to_pg_uuid(link_id)),
            )
            r = cur.fetchone()
            conn.commit()
        return self._hydrate_ev_link(dict(r)) if r else None

    def save_assessment(self, record: dict[str, Any]) -> dict[str, Any]:
        aid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.validation_assessments (
                  id, tenant_id, project_id, total_score, confidence_label, recommended_status,
                  dimensions, contradictions_summary, score_delta, change_explanation,
                  evidence_counts, assessed_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s::jsonb, %s)
                RETURNING *
                """,
                (
                    aid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["project_id"]),
                    record.get("total_score"),
                    record["confidence_label"],
                    record["recommended_status"],
                    json.dumps(record.get("dimensions", {})),
                    json.dumps(record.get("contradictions_summary", {})),
                    record.get("score_delta"),
                    record["change_explanation"],
                    json.dumps(record.get("evidence_counts", {})),
                    now,
                ),
            )
            r = dict(cur.fetchone())
            conn.commit()
        return {
            "id": str(r["id"]),
            "project_id": str(r["project_id"]),
            "total_score": float(r["total_score"]) if r.get("total_score") is not None else None,
            "confidence_label": r["confidence_label"],
            "recommended_status": r["recommended_status"],
            "dimensions": _jl(r.get("dimensions"), {}),
            "contradictions_summary": _jl(r.get("contradictions_summary"), {}),
            "score_delta": float(r["score_delta"]) if r.get("score_delta") is not None else None,
            "change_explanation": r["change_explanation"],
            "evidence_counts": _jl(r.get("evidence_counts"), {}),
            "assessed_at": _iso(r.get("assessed_at")),
        }

    def list_assessments(self, tenant_id: str, project_id: str, *, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.validation_assessments WHERE tenant_id = %s AND project_id = %s ORDER BY assessed_at DESC LIMIT %s",
                (to_pg_uuid(tenant_id), to_pg_uuid(project_id), limit),
            )
            return [
                {
                    "id": str(r["id"]),
                    "project_id": str(r["project_id"]),
                    "total_score": float(r["total_score"]) if r.get("total_score") is not None else None,
                    "confidence_label": r["confidence_label"],
                    "recommended_status": r["recommended_status"],
                    "dimensions": _jl(r.get("dimensions"), {}),
                    "contradictions_summary": _jl(r.get("contradictions_summary"), {}),
                    "score_delta": float(r["score_delta"]) if r.get("score_delta") is not None else None,
                    "change_explanation": r["change_explanation"],
                    "evidence_counts": _jl(r.get("evidence_counts"), {}),
                    "assessed_at": _iso(r.get("assessed_at")),
                }
                for r in cur.fetchall()
            ]

    def record_decision(self, record: dict[str, Any]) -> dict[str, Any]:
        did = str(uuid.uuid4())
        tid = to_pg_uuid(record["tenant_id"])
        pid = to_pg_uuid(record["project_id"])
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.validation_decisions (
                  id, tenant_id, project_id, previous_status, new_status, actor_id,
                  actor_type, reason, evidence_considered, threshold_check, decided_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s)
                RETURNING *
                """,
                (
                    did,
                    tid,
                    pid,
                    record["previous_status"],
                    record["new_status"],
                    record["actor_id"],
                    record.get("actor_type", "user"),
                    record["reason"],
                    json.dumps(record.get("evidence_considered", {})),
                    json.dumps(record.get("threshold_check", {})),
                    now,
                ),
            )
            r = dict(cur.fetchone())
            cur.execute(
                "UPDATE public.validation_projects SET validation_status = %s, updated_at = %s WHERE tenant_id = %s AND id = %s",
                (record["new_status"], now, tid, pid),
            )
            conn.commit()
        return {
            "id": str(r["id"]),
            "project_id": str(r["project_id"]),
            "previous_status": r["previous_status"],
            "new_status": r["new_status"],
            "actor_id": r["actor_id"],
            "actor_type": r["actor_type"],
            "reason": r["reason"],
            "evidence_considered": _jl(r.get("evidence_considered"), {}),
            "threshold_check": _jl(r.get("threshold_check"), {}),
            "decided_at": _iso(r.get("decided_at")),
        }

    def list_decisions(self, tenant_id: str, project_id: str | None = None, *, limit: int = 50) -> list[dict[str, Any]]:
        clauses = ["d.tenant_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if project_id:
            clauses.append("d.project_id = %s")
            params.append(to_pg_uuid(project_id))
        params.append(limit)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT d.*, p.title AS project_title, p.opportunity_id
                FROM public.validation_decisions d
                LEFT JOIN public.validation_projects p ON p.id = d.project_id
                WHERE {' AND '.join(clauses)}
                ORDER BY d.decided_at DESC LIMIT %s
                """,
                params,
            )
            return [
                {
                    "id": str(r["id"]),
                    "project_id": str(r["project_id"]),
                    "project_title": r.get("project_title"),
                    "opportunity_id": r.get("opportunity_id"),
                    "previous_status": r["previous_status"],
                    "new_status": r["new_status"],
                    "actor_id": r["actor_id"],
                    "actor_type": r["actor_type"],
                    "reason": r["reason"],
                    "evidence_considered": _jl(r.get("evidence_considered"), {}),
                    "threshold_check": _jl(r.get("threshold_check"), {}),
                    "decided_at": _iso(r.get("decided_at")),
                }
                for r in cur.fetchall()
            ]

    def write_validation_audit(
        self,
        tenant_id: str,
        project_id: str | None,
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str | None,
        details: dict[str, Any] | None = None,
    ) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.validation_audit_logs (
                  id, tenant_id, project_id, actor_id, action, resource_type, resource_id, details, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                """,
                (
                    str(uuid.uuid4()),
                    to_pg_uuid(tenant_id),
                    to_pg_uuid(project_id) if project_id else None,
                    actor_id,
                    action,
                    resource_type,
                    resource_id,
                    json.dumps(details or {}),
                    utc_now_iso(),
                ),
            )
            conn.commit()

    def list_validation_audits(self, tenant_id: str, project_id: str | None = None, *, limit: int = 100) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if project_id:
            clauses.append("project_id = %s")
            params.append(to_pg_uuid(project_id))
        params.append(limit)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.validation_audit_logs WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT %s",
                params,
            )
            return [
                {
                    "id": str(r["id"]),
                    "project_id": str(r["project_id"]) if r.get("project_id") else None,
                    "actor_id": r["actor_id"],
                    "action": r["action"],
                    "resource_type": r["resource_type"],
                    "resource_id": r.get("resource_id"),
                    "details": _jl(r.get("details"), {}),
                    "created_at": _iso(r.get("created_at")),
                }
                for r in cur.fetchall()
            ]
