"""SQLite Phase 4 Validation Lab Repository mirroring 0007_phase4_validation_lab.sql."""
from __future__ import annotations

import json
import uuid
from typing import Any

from app.services.storage import SignalStore, utc_now_iso

PHASE4_SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS validation_projects (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  opportunity_id TEXT NOT NULL,
  classification_id TEXT,
  title TEXT NOT NULL,
  consumer_problem TEXT NOT NULL,
  target_segment TEXT NOT NULL,
  proposed_solution TEXT NOT NULL,
  product_category TEXT,
  industry_category TEXT,
  opportunity_score REAL,
  demand_stage TEXT,
  validation_status TEXT NOT NULL DEFAULT 'UNVALIDATED',
  problem_validation_json TEXT NOT NULL DEFAULT '{}',
  demand_validation_json TEXT NOT NULL DEFAULT '{}',
  competitive_validation_json TEXT NOT NULL DEFAULT '{}',
  feasibility_validation_json TEXT NOT NULL DEFAULT '{}',
  validation_thresholds_json TEXT NOT NULL DEFAULT '{}',
  is_demo INTEGER NOT NULL DEFAULT 0,
  archived_at TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (tenant_id, opportunity_id)
);

CREATE TABLE IF NOT EXISTS validation_hypotheses (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  concept_name TEXT NOT NULL,
  proposed_solution TEXT NOT NULL,
  core_value_proposition TEXT NOT NULL,
  differentiation TEXT NOT NULL,
  target_customer TEXT NOT NULL,
  expected_outcome TEXT NOT NULL,
  main_assumptions_json TEXT NOT NULL DEFAULT '[]',
  rejection_reasons_json TEXT NOT NULL DEFAULT '[]',
  evidence_type TEXT NOT NULL DEFAULT 'HYPOTHESIS',
  status TEXT NOT NULL DEFAULT 'active',
  archived_at TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS val_experiments (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  hypothesis_id TEXT REFERENCES validation_hypotheses(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  experiment_type TEXT NOT NULL,
  objective TEXT NOT NULL,
  hypothesis TEXT NOT NULL,
  target_segment TEXT NOT NULL,
  method TEXT NOT NULL,
  sample_size_target INTEGER NOT NULL DEFAULT 15,
  success_criteria TEXT NOT NULL,
  failure_criteria TEXT NOT NULL,
  start_date TEXT,
  end_date TEXT,
  status TEXT NOT NULL DEFAULT 'DRAFT',
  interpretation TEXT,
  next_steps TEXT,
  is_demo INTEGER NOT NULL DEFAULT 0,
  archived_at TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS val_experiment_results (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  experiment_id TEXT NOT NULL REFERENCES val_experiments(id) ON DELETE CASCADE,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  sample_size_actual INTEGER NOT NULL DEFAULT 0,
  positive_signals INTEGER NOT NULL DEFAULT 0,
  negative_signals INTEGER NOT NULL DEFAULT 0,
  neutral_signals INTEGER NOT NULL DEFAULT 0,
  outcome_summary TEXT NOT NULL,
  metrics_json TEXT NOT NULL DEFAULT '{}',
  supporting_evidence_ids_json TEXT NOT NULL DEFAULT '[]',
  evidence_type TEXT NOT NULL DEFAULT 'EXPERIMENTAL',
  passed_success_criteria INTEGER,
  interpretation TEXT,
  recorded_by TEXT NOT NULL,
  recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interview_participants (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  participant_code TEXT NOT NULL,
  display_alias TEXT NOT NULL,
  segment TEXT NOT NULL,
  geography TEXT DEFAULT 'Unspecified',
  acquisition_channel TEXT,
  is_repeat_participant INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  UNIQUE (tenant_id, project_id, participant_code)
);

CREATE TABLE IF NOT EXISTS customer_interviews (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  experiment_id TEXT REFERENCES val_experiments(id) ON DELETE SET NULL,
  participant_id TEXT NOT NULL REFERENCES interview_participants(id) ON DELETE CASCADE,
  interview_date TEXT NOT NULL,
  objective TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  pain_points_json TEXT NOT NULL DEFAULT '[]',
  existing_solutions_json TEXT NOT NULL DEFAULT '[]',
  unmet_needs_json TEXT NOT NULL DEFAULT '[]',
  purchase_behaviour TEXT,
  explicit_wtp_statement TEXT,
  wtp_amount REAL,
  wtp_currency TEXT DEFAULT 'USD',
  contradicts_hypothesis INTEGER NOT NULL DEFAULT 0,
  follow_up_required INTEGER NOT NULL DEFAULT 0,
  follow_up_notes TEXT,
  evidence_type TEXT NOT NULL DEFAULT 'USER_SUBMITTED',
  recorded_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interview_responses (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  interview_id TEXT NOT NULL REFERENCES customer_interviews(id) ON DELETE CASCADE,
  question_text TEXT NOT NULL,
  response_text TEXT NOT NULL,
  is_leading_flagged INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS validation_surveys (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  experiment_id TEXT REFERENCES val_experiments(id) ON DELETE SET NULL,
  public_slug TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  target_segment TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'DRAFT',
  target_responses INTEGER NOT NULL DEFAULT 30,
  allow_multiple_per_device INTEGER NOT NULL DEFAULT 0,
  archived_at TEXT,
  created_by TEXT NOT NULL,
  published_at TEXT,
  closed_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS survey_questions (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  survey_id TEXT NOT NULL REFERENCES validation_surveys(id) ON DELETE CASCADE,
  position INTEGER NOT NULL DEFAULT 0,
  question_type TEXT NOT NULL,
  prompt TEXT NOT NULL,
  options_json TEXT NOT NULL DEFAULT '[]',
  required INTEGER NOT NULL DEFAULT 1,
  config_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS survey_responses (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  survey_id TEXT NOT NULL REFERENCES validation_surveys(id) ON DELETE CASCADE,
  respondent_hash TEXT NOT NULL,
  segment TEXT,
  answers_json TEXT NOT NULL DEFAULT '{}',
  completed INTEGER NOT NULL DEFAULT 1,
  is_demo INTEGER NOT NULL DEFAULT 0,
  evidence_type TEXT NOT NULL DEFAULT 'USER_SUBMITTED',
  submitted_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS landing_page_experiments (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  experiment_id TEXT REFERENCES val_experiments(id) ON DELETE SET NULL,
  public_slug TEXT NOT NULL UNIQUE,
  product_concept TEXT NOT NULL,
  headline TEXT NOT NULL,
  value_proposition TEXT NOT NULL,
  target_audience TEXT NOT NULL,
  primary_cta TEXT NOT NULL DEFAULT 'Join Early-Access Waitlist',
  price_display TEXT,
  duration_days INTEGER NOT NULL DEFAULT 14,
  success_criteria TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'DRAFT',
  is_demo INTEGER NOT NULL DEFAULT 0,
  archived_at TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS landing_page_events (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  landing_page_id TEXT NOT NULL REFERENCES landing_page_experiments(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  visitor_hash TEXT NOT NULL,
  traffic_source TEXT DEFAULT 'direct',
  is_demo INTEGER NOT NULL DEFAULT 0,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  occurred_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS waitlist_registrations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  landing_page_id TEXT NOT NULL REFERENCES landing_page_experiments(id) ON DELETE CASCADE,
  contact_hash TEXT NOT NULL,
  contact_label TEXT NOT NULL,
  segment TEXT,
  traffic_source TEXT DEFAULT 'direct',
  stated_note TEXT,
  is_demo INTEGER NOT NULL DEFAULT 0,
  evidence_type TEXT NOT NULL DEFAULT 'EXPERIMENTAL',
  registered_at TEXT NOT NULL,
  UNIQUE (landing_page_id, contact_hash)
);

CREATE TABLE IF NOT EXISTS pricing_experiments (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  experiment_id TEXT REFERENCES val_experiments(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  method TEXT NOT NULL,
  proposed_price REAL NOT NULL,
  currency TEXT NOT NULL DEFAULT 'USD',
  pricing_model TEXT NOT NULL DEFAULT 'one_time',
  target_segment TEXT NOT NULL,
  test_price_points_json TEXT NOT NULL DEFAULT '[]',
  evidence_source TEXT NOT NULL DEFAULT 'direct_research',
  status TEXT NOT NULL DEFAULT 'ACTIVE',
  archived_at TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pricing_responses (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  pricing_experiment_id TEXT NOT NULL REFERENCES pricing_experiments(id) ON DELETE CASCADE,
  respondent_code TEXT NOT NULL,
  segment TEXT,
  behaviour_type TEXT NOT NULL,
  tested_price REAL,
  would_buy INTEGER,
  actual_amount_paid REAL,
  vw_too_cheap REAL,
  vw_bargain REAL,
  vw_expensive REAL,
  vw_too_expensive REAL,
  evidence_source TEXT NOT NULL DEFAULT 'user_entry',
  notes TEXT,
  recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS validation_evidence_links (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  source_kind TEXT NOT NULL,
  source_ref_id TEXT,
  source_label TEXT NOT NULL,
  collection_method TEXT NOT NULL,
  collection_date TEXT NOT NULL,
  excerpt TEXT NOT NULL,
  stance TEXT NOT NULL,
  evidence_type TEXT NOT NULL,
  is_independent INTEGER NOT NULL DEFAULT 1,
  is_user_submitted INTEGER NOT NULL DEFAULT 0,
  is_inferred INTEGER NOT NULL DEFAULT 0,
  is_critical_contradiction INTEGER NOT NULL DEFAULT 0,
  resolved INTEGER NOT NULL DEFAULT 0,
  resolution_note TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS validation_assessments (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  total_score REAL,
  confidence_label TEXT NOT NULL,
  recommended_status TEXT NOT NULL,
  dimensions_json TEXT NOT NULL DEFAULT '{}',
  contradictions_summary_json TEXT NOT NULL DEFAULT '{}',
  score_delta REAL,
  change_explanation TEXT NOT NULL,
  evidence_counts_json TEXT NOT NULL DEFAULT '{}',
  assessed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS validation_decisions (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT NOT NULL REFERENCES validation_projects(id) ON DELETE CASCADE,
  previous_status TEXT NOT NULL,
  new_status TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  actor_type TEXT NOT NULL DEFAULT 'user',
  reason TEXT NOT NULL,
  evidence_considered_json TEXT NOT NULL DEFAULT '{}',
  threshold_check_json TEXT NOT NULL DEFAULT '{}',
  decided_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS validation_audit_logs (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  project_id TEXT,
  actor_id TEXT NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  details_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
"""


class SqliteValidationRepository:
    """Transactional local SQLite persistence for Phase 4 Validation Lab."""

    def __init__(self, store: SignalStore) -> None:
        self.store = store
        with self.store.transaction() as conn:
            conn.executescript(PHASE4_SQLITE_SCHEMA)

    # ------------------------------------------------------------------
    # Validation Projects
    # ------------------------------------------------------------------
    def _hydrate_project(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "opportunity_id": r["opportunity_id"],
            "classification_id": r["classification_id"],
            "title": r["title"],
            "consumer_problem": r["consumer_problem"],
            "target_segment": r["target_segment"],
            "proposed_solution": r["proposed_solution"],
            "product_category": r["product_category"],
            "industry_category": r["industry_category"],
            "opportunity_score": r["opportunity_score"],
            "demand_stage": r["demand_stage"],
            "validation_status": r["validation_status"],
            "problem_validation": json.loads(r["problem_validation_json"]),
            "demand_validation": json.loads(r["demand_validation_json"]),
            "competitive_validation": json.loads(r["competitive_validation_json"]),
            "feasibility_validation": json.loads(r["feasibility_validation_json"]),
            "validation_thresholds": json.loads(r["validation_thresholds_json"]),
            "is_demo": bool(r["is_demo"]),
            "archived_at": r["archived_at"],
            "created_by": r["created_by"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_or_get_project(self, record: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_project(record["tenant_id"], record["opportunity_id"])
        if existing:
            return existing
        pid = record.get("id") or f"vprj-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO validation_projects (
                  id, tenant_id, opportunity_id, classification_id, title, consumer_problem,
                  target_segment, proposed_solution, product_category, industry_category,
                  opportunity_score, demand_stage, validation_status,
                  problem_validation_json, demand_validation_json, competitive_validation_json,
                  feasibility_validation_json, validation_thresholds_json,
                  is_demo, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    record["tenant_id"],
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
                    1 if record.get("is_demo") else 0,
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
        return self.get_project(record["tenant_id"], pid)  # type: ignore[return-value]

    def list_projects(
        self,
        tenant_id: str,
        *,
        status: str | None = None,
        include_archived: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if status and status != "all":
            clauses.append("validation_status = ?")
            params.append(status)
        params.extend([limit, offset])
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM validation_projects WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                params,
            ).fetchall()
        return [self._hydrate_project(r) for r in rows]

    def get_project(self, tenant_id: str, project_id_or_opp_id: str) -> dict[str, Any] | None:
        with self.store._lock:
            row = self.store._conn.execute(
                """
                SELECT * FROM validation_projects
                WHERE tenant_id = ? AND (id = ? OR opportunity_id = ?)
                LIMIT 1
                """,
                (tenant_id, project_id_or_opp_id, project_id_or_opp_id),
            ).fetchone()
        return self._hydrate_project(row) if row else None

    def update_project(self, tenant_id: str, project_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_project(tenant_id, project_id)
        if not existing:
            return None
        json_cols = {
            "problem_validation": "problem_validation_json",
            "demand_validation": "demand_validation_json",
            "competitive_validation": "competitive_validation_json",
            "feasibility_validation": "feasibility_validation_json",
            "validation_thresholds": "validation_thresholds_json",
        }
        scalar_cols = {
            "title", "consumer_problem", "target_segment", "proposed_solution",
            "product_category", "industry_category", "opportunity_score", "demand_stage", "validation_status",
        }
        sets = ["updated_at = ?"]
        params: list[Any] = [utc_now_iso()]
        for k, v in updates.items():
            if v is None:
                continue
            if k in json_cols:
                sets.append(f"{json_cols[k]} = ?")
                params.append(json.dumps(v))
            elif k in scalar_cols:
                sets.append(f"{k} = ?")
                params.append(v)
        params.extend([tenant_id, existing["id"]])
        with self.store.transaction() as conn:
            conn.execute(
                f"UPDATE validation_projects SET {', '.join(sets)} WHERE tenant_id = ? AND id = ?",
                params,
            )
        return self.get_project(tenant_id, existing["id"])

    def archive_project(self, tenant_id: str, project_id: str) -> bool:
        now = utc_now_iso()
        with self.store.transaction() as conn:
            cur = conn.execute(
                "UPDATE validation_projects SET archived_at = ?, updated_at = ? WHERE tenant_id = ? AND (id = ? OR opportunity_id = ?) AND archived_at IS NULL",
                (now, now, tenant_id, project_id, project_id),
            )
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Hypotheses
    # ------------------------------------------------------------------
    def _hydrate_hypothesis(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "project_id": r["project_id"],
            "concept_name": r["concept_name"],
            "proposed_solution": r["proposed_solution"],
            "core_value_proposition": r["core_value_proposition"],
            "differentiation": r["differentiation"],
            "target_customer": r["target_customer"],
            "expected_outcome": r["expected_outcome"],
            "main_assumptions": json.loads(r["main_assumptions_json"]),
            "rejection_reasons": json.loads(r["rejection_reasons_json"]),
            "evidence_type": r["evidence_type"],
            "status": r["status"],
            "archived_at": r["archived_at"],
            "created_by": r["created_by"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_hypothesis(self, record: dict[str, Any]) -> dict[str, Any]:
        hid = record.get("id") or f"vhyp-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO validation_hypotheses (
                  id, tenant_id, project_id, concept_name, proposed_solution,
                  core_value_proposition, differentiation, target_customer, expected_outcome,
                  main_assumptions_json, rejection_reasons_json, evidence_type, status,
                  created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hid,
                    record["tenant_id"],
                    record["project_id"],
                    record["concept_name"],
                    record["proposed_solution"],
                    record["core_value_proposition"],
                    record["differentiation"],
                    record["target_customer"],
                    record["expected_outcome"],
                    json.dumps(record.get("main_assumptions", [])),
                    json.dumps(record.get("rejection_reasons", [])),
                    record.get("evidence_type", "HYPOTHESIS"),
                    record.get("status", "active"),
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
        return [h for h in self.list_hypotheses(record["tenant_id"], record["project_id"], include_archived=True) if h["id"] == hid][0]

    def list_hypotheses(self, tenant_id: str, project_id: str, *, include_archived: bool = False) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?", "project_id = ?"]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM validation_hypotheses WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
                (tenant_id, project_id),
            ).fetchall()
        return [self._hydrate_hypothesis(r) for r in rows]

    def update_hypothesis(self, tenant_id: str, hypothesis_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        sets = ["updated_at = ?"]
        params: list[Any] = [utc_now_iso()]
        list_cols = {"main_assumptions": "main_assumptions_json", "rejection_reasons": "rejection_reasons_json"}
        scalar_cols = {"concept_name", "proposed_solution", "core_value_proposition", "differentiation", "target_customer", "expected_outcome", "status"}
        for k, v in updates.items():
            if v is None:
                continue
            if k in list_cols:
                sets.append(f"{list_cols[k]} = ?")
                params.append(json.dumps(v))
            elif k in scalar_cols:
                sets.append(f"{k} = ?")
                params.append(v)
        params.extend([tenant_id, hypothesis_id])
        with self.store.transaction() as conn:
            cur = conn.execute(
                f"UPDATE validation_hypotheses SET {', '.join(sets)} WHERE tenant_id = ? AND id = ?",
                params,
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM validation_hypotheses WHERE tenant_id = ? AND id = ?", (tenant_id, hypothesis_id)).fetchone()
        return self._hydrate_hypothesis(row) if row else None

    def archive_hypothesis(self, tenant_id: str, hypothesis_id: str) -> bool:
        now = utc_now_iso()
        with self.store.transaction() as conn:
            cur = conn.execute(
                "UPDATE validation_hypotheses SET archived_at = ?, status = 'archived', updated_at = ? WHERE tenant_id = ? AND id = ? AND archived_at IS NULL",
                (now, now, tenant_id, hypothesis_id),
            )
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Experiments & Results
    # ------------------------------------------------------------------
    def _hydrate_experiment(self, r: Any, results: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "project_id": r["project_id"],
            "hypothesis_id": r["hypothesis_id"],
            "name": r["name"],
            "experiment_type": r["experiment_type"],
            "objective": r["objective"],
            "hypothesis": r["hypothesis"],
            "target_segment": r["target_segment"],
            "method": r["method"],
            "sample_size_target": r["sample_size_target"],
            "success_criteria": r["success_criteria"],
            "failure_criteria": r["failure_criteria"],
            "start_date": r["start_date"],
            "end_date": r["end_date"],
            "status": r["status"],
            "interpretation": r["interpretation"],
            "next_steps": r["next_steps"],
            "is_demo": bool(r["is_demo"]),
            "archived_at": r["archived_at"],
            "created_by": r["created_by"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "results": results if results is not None else [],
        }

    def _hydrate_exp_result(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "experiment_id": r["experiment_id"],
            "project_id": r["project_id"],
            "sample_size_actual": r["sample_size_actual"],
            "positive_signals": r["positive_signals"],
            "negative_signals": r["negative_signals"],
            "neutral_signals": r["neutral_signals"],
            "outcome_summary": r["outcome_summary"],
            "metrics": json.loads(r["metrics_json"]),
            "supporting_evidence_ids": json.loads(r["supporting_evidence_ids_json"]),
            "evidence_type": r["evidence_type"],
            "passed_success_criteria": None if r["passed_success_criteria"] is None else bool(r["passed_success_criteria"]),
            "interpretation": r["interpretation"],
            "recorded_by": r["recorded_by"],
            "recorded_at": r["recorded_at"],
        }

    def create_experiment(self, record: dict[str, Any]) -> dict[str, Any]:
        eid = record.get("id") or f"vexp-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO val_experiments (
                  id, tenant_id, project_id, hypothesis_id, name, experiment_type,
                  objective, hypothesis, target_segment, method, sample_size_target,
                  success_criteria, failure_criteria, start_date, end_date, status,
                  interpretation, next_steps, is_demo, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    record["tenant_id"],
                    record["project_id"],
                    record.get("hypothesis_id"),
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
                    1 if record.get("is_demo") else 0,
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
        return self.get_experiment(record["tenant_id"], eid)  # type: ignore[return-value]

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
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if status and status != "all":
            clauses.append("status = ?")
            params.append(status)
        params.extend([limit, offset])
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM val_experiments WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                params,
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                res_rows = self.store._conn.execute(
                    "SELECT * FROM val_experiment_results WHERE tenant_id = ? AND experiment_id = ? ORDER BY recorded_at DESC",
                    (tenant_id, r["id"]),
                ).fetchall()
                out.append(self._hydrate_experiment(r, [self._hydrate_exp_result(rr) for rr in res_rows]))
        return out

    def get_experiment(self, tenant_id: str, experiment_id: str) -> dict[str, Any] | None:
        with self.store._lock:
            row = self.store._conn.execute(
                "SELECT * FROM val_experiments WHERE tenant_id = ? AND id = ?",
                (tenant_id, experiment_id),
            ).fetchone()
            if not row:
                return None
            res_rows = self.store._conn.execute(
                "SELECT * FROM val_experiment_results WHERE tenant_id = ? AND experiment_id = ? ORDER BY recorded_at DESC",
                (tenant_id, experiment_id),
            ).fetchall()
        return self._hydrate_experiment(row, [self._hydrate_exp_result(rr) for rr in res_rows])

    def update_experiment(self, tenant_id: str, experiment_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        editable = {
            "name", "experiment_type", "objective", "hypothesis", "target_segment",
            "method", "sample_size_target", "success_criteria", "failure_criteria",
            "start_date", "end_date", "status", "interpretation", "next_steps", "hypothesis_id",
        }
        sets = ["updated_at = ?"]
        params: list[Any] = [utc_now_iso()]
        for k, v in updates.items():
            if k in editable and v is not None:
                sets.append(f"{k} = ?")
                params.append(v)
        params.extend([tenant_id, experiment_id])
        with self.store.transaction() as conn:
            cur = conn.execute(
                f"UPDATE val_experiments SET {', '.join(sets)} WHERE tenant_id = ? AND id = ?",
                params,
            )
            if cur.rowcount == 0:
                return None
        return self.get_experiment(tenant_id, experiment_id)

    def duplicate_experiment(self, tenant_id: str, experiment_id: str, actor_id: str) -> dict[str, Any] | None:
        orig = self.get_experiment(tenant_id, experiment_id)
        if not orig:
            return None
        return self.create_experiment(
            {
                **orig,
                "id": None,
                "name": f"{orig['name']} (Copy)",
                "status": "DRAFT",
                "interpretation": None,
                "created_by": actor_id,
            }
        )

    def archive_experiment(self, tenant_id: str, experiment_id: str) -> bool:
        now = utc_now_iso()
        with self.store.transaction() as conn:
            cur = conn.execute(
                "UPDATE val_experiments SET archived_at = ?, updated_at = ? WHERE tenant_id = ? AND id = ? AND archived_at IS NULL",
                (now, now, tenant_id, experiment_id),
            )
        return cur.rowcount > 0

    def record_experiment_result(self, record: dict[str, Any]) -> dict[str, Any]:
        rid = record.get("id") or f"vres-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        passed = record.get("passed_success_criteria")
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO val_experiment_results (
                  id, tenant_id, experiment_id, project_id, sample_size_actual,
                  positive_signals, negative_signals, neutral_signals, outcome_summary,
                  metrics_json, supporting_evidence_ids_json, evidence_type,
                  passed_success_criteria, interpretation, recorded_by, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rid,
                    record["tenant_id"],
                    record["experiment_id"],
                    record["project_id"],
                    record.get("sample_size_actual", 0),
                    record.get("positive_signals", 0),
                    record.get("negative_signals", 0),
                    record.get("neutral_signals", 0),
                    record["outcome_summary"],
                    json.dumps(record.get("metrics", {})),
                    json.dumps(record.get("supporting_evidence_ids", [])),
                    record.get("evidence_type", "EXPERIMENTAL"),
                    None if passed is None else (1 if passed else 0),
                    record.get("interpretation"),
                    record.get("recorded_by", "system"),
                    now,
                ),
            )
        return [r for r in self.list_experiment_results(record["tenant_id"], record["project_id"], record["experiment_id"]) if r["id"] == rid][0]

    def list_experiment_results(
        self, tenant_id: str, project_id: str, experiment_id: str | None = None
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?", "project_id = ?"]
        params: list[Any] = [tenant_id, project_id]
        if experiment_id:
            clauses.append("experiment_id = ?")
            params.append(experiment_id)
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM val_experiment_results WHERE {' AND '.join(clauses)} ORDER BY recorded_at DESC",
                params,
            ).fetchall()
        return [self._hydrate_exp_result(r) for r in rows]

    # ------------------------------------------------------------------
    # Customer Interviews & Participants
    # ------------------------------------------------------------------
    def upsert_participant(self, record: dict[str, Any]) -> dict[str, Any]:
        with self.store.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM interview_participants WHERE tenant_id = ? AND project_id = ? AND participant_code = ?",
                (record["tenant_id"], record["project_id"], record["participant_code"]),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE interview_participants SET is_repeat_participant = 1 WHERE id = ?",
                    (existing["id"],),
                )
                row = conn.execute("SELECT * FROM interview_participants WHERE id = ?", (existing["id"],)).fetchone()
            else:
                pid = f"part-{uuid.uuid4().hex[:12]}"
                now = utc_now_iso()
                conn.execute(
                    """
                    INSERT INTO interview_participants (
                      id, tenant_id, project_id, participant_code, display_alias,
                      segment, geography, acquisition_channel, is_repeat_participant, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        pid,
                        record["tenant_id"],
                        record["project_id"],
                        record["participant_code"],
                        record.get("display_alias") or record["participant_code"],
                        record["segment"],
                        record.get("geography", "Unspecified"),
                        record.get("acquisition_channel"),
                        now,
                    ),
                )
                row = conn.execute("SELECT * FROM interview_participants WHERE id = ?", (pid,)).fetchone()
        return {
            "id": row["id"],
            "tenant_id": row["tenant_id"],
            "project_id": row["project_id"],
            "participant_code": row["participant_code"],
            "display_alias": row["display_alias"],
            "segment": row["segment"],
            "geography": row["geography"],
            "acquisition_channel": row["acquisition_channel"],
            "is_repeat_participant": bool(row["is_repeat_participant"]),
            "created_at": row["created_at"],
        }

    def list_participants(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                "SELECT * FROM interview_participants WHERE tenant_id = ? AND project_id = ? ORDER BY created_at DESC",
                (tenant_id, project_id),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "project_id": r["project_id"],
                "participant_code": r["participant_code"],
                "display_alias": r["display_alias"],
                "segment": r["segment"],
                "geography": r["geography"],
                "acquisition_channel": r["acquisition_channel"],
                "is_repeat_participant": bool(r["is_repeat_participant"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def create_interview(
        self, record: dict[str, Any], qa_responses: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        iid = record.get("id") or f"intv-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO customer_interviews (
                  id, tenant_id, project_id, experiment_id, participant_id, interview_date,
                  objective, notes, pain_points_json, existing_solutions_json, unmet_needs_json,
                  purchase_behaviour, explicit_wtp_statement, wtp_amount, wtp_currency,
                  contradicts_hypothesis, follow_up_required, follow_up_notes,
                  evidence_type, recorded_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    iid,
                    record["tenant_id"],
                    record["project_id"],
                    record.get("experiment_id"),
                    record["participant_id"],
                    record.get("interview_date") or now,
                    record["objective"],
                    record.get("notes", ""),
                    json.dumps(record.get("pain_points", [])),
                    json.dumps(record.get("existing_solutions", [])),
                    json.dumps(record.get("unmet_needs", [])),
                    record.get("purchase_behaviour"),
                    record.get("explicit_wtp_statement"),
                    record.get("wtp_amount"),
                    record.get("wtp_currency", "USD"),
                    1 if record.get("contradicts_hypothesis") else 0,
                    1 if record.get("follow_up_required") else 0,
                    record.get("follow_up_notes"),
                    record.get("evidence_type", "USER_SUBMITTED"),
                    record.get("recorded_by", "system"),
                    now,
                ),
            )
            for qa in qa_responses or []:
                conn.execute(
                    """
                    INSERT INTO interview_responses (
                      id, tenant_id, interview_id, question_text, response_text, is_leading_flagged, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"iqa-{uuid.uuid4().hex[:12]}",
                        record["tenant_id"],
                        iid,
                        qa["question_text"],
                        qa["response_text"],
                        1 if qa.get("is_leading_flagged") else 0,
                        now,
                    ),
                )
        return [i for i in self.list_interviews(record["tenant_id"], record["project_id"]) if i["id"] == iid][0]

    def list_interviews(
        self, tenant_id: str, project_id: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                """
                SELECT ci.*, p.participant_code, p.display_alias, p.segment AS participant_segment,
                       p.geography AS participant_geography, p.is_repeat_participant
                FROM customer_interviews ci
                JOIN interview_participants p ON p.id = ci.participant_id
                WHERE ci.tenant_id = ? AND ci.project_id = ?
                ORDER BY ci.interview_date DESC, ci.created_at DESC
                LIMIT ? OFFSET ?
                """,
                (tenant_id, project_id, limit, offset),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                qas = self.store._conn.execute(
                    "SELECT * FROM interview_responses WHERE tenant_id = ? AND interview_id = ? ORDER BY created_at ASC",
                    (tenant_id, r["id"]),
                ).fetchall()
                out.append(
                    {
                        "id": r["id"],
                        "tenant_id": r["tenant_id"],
                        "project_id": r["project_id"],
                        "experiment_id": r["experiment_id"],
                        "participant_id": r["participant_id"],
                        "participant_code": r["participant_code"],
                        "participant_alias": r["display_alias"],
                        "participant_segment": r["participant_segment"],
                        "participant_geography": r["participant_geography"],
                        "is_repeat_participant": bool(r["is_repeat_participant"]),
                        "interview_date": r["interview_date"],
                        "objective": r["objective"],
                        "notes": r["notes"],
                        "pain_points": json.loads(r["pain_points_json"]),
                        "existing_solutions": json.loads(r["existing_solutions_json"]),
                        "unmet_needs": json.loads(r["unmet_needs_json"]),
                        "purchase_behaviour": r["purchase_behaviour"],
                        "explicit_wtp_statement": r["explicit_wtp_statement"],
                        "wtp_amount": r["wtp_amount"],
                        "wtp_currency": r["wtp_currency"],
                        "contradicts_hypothesis": bool(r["contradicts_hypothesis"]),
                        "follow_up_required": bool(r["follow_up_required"]),
                        "follow_up_notes": r["follow_up_notes"],
                        "evidence_type": r["evidence_type"],
                        "recorded_by": r["recorded_by"],
                        "responses": [
                            {
                                "id": q["id"],
                                "question_text": q["question_text"],
                                "response_text": q["response_text"],
                                "is_leading_flagged": bool(q["is_leading_flagged"]),
                            }
                            for q in qas
                        ],
                        "created_at": r["created_at"],
                    }
                )
        return out

    # ------------------------------------------------------------------
    # Surveys (Tenant + Public)
    # ------------------------------------------------------------------
    def _hydrate_survey(self, r: Any, questions: list[Any], response_count: int = 0) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "project_id": r["project_id"],
            "experiment_id": r["experiment_id"],
            "public_slug": r["public_slug"],
            "title": r["title"],
            "description": r["description"],
            "target_segment": r["target_segment"],
            "status": r["status"],
            "target_responses": r["target_responses"],
            "allow_multiple_per_device": bool(r["allow_multiple_per_device"]),
            "response_count": response_count,
            "questions": [
                {
                    "id": q["id"],
                    "position": q["position"],
                    "question_type": q["question_type"],
                    "prompt": q["prompt"],
                    "options": json.loads(q["options_json"]),
                    "required": bool(q["required"]),
                    "config": json.loads(q["config_json"]),
                }
                for q in questions
            ],
            "created_by": r["created_by"],
            "published_at": r["published_at"],
            "closed_at": r["closed_at"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_survey(self, record: dict[str, Any], questions: list[dict[str, Any]]) -> dict[str, Any]:
        sid = record.get("id") or f"srv-{uuid.uuid4().hex[:12]}"
        slug = record.get("public_slug") or f"sv-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        status = record.get("status", "DRAFT")
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO validation_surveys (
                  id, tenant_id, project_id, experiment_id, public_slug, title, description,
                  target_segment, status, target_responses, allow_multiple_per_device,
                  created_by, published_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    record["tenant_id"],
                    record["project_id"],
                    record.get("experiment_id"),
                    slug,
                    record["title"],
                    record.get("description", ""),
                    record["target_segment"],
                    status,
                    record.get("target_responses", 30),
                    1 if record.get("allow_multiple_per_device") else 0,
                    record.get("created_by", "system"),
                    now if status == "PUBLISHED" else None,
                    now,
                    now,
                ),
            )
            for idx, q in enumerate(questions):
                conn.execute(
                    """
                    INSERT INTO survey_questions (
                      id, tenant_id, survey_id, position, question_type, prompt,
                      options_json, required, config_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"sq-{uuid.uuid4().hex[:12]}",
                        record["tenant_id"],
                        sid,
                        q.get("position", idx),
                        q["question_type"],
                        q["prompt"],
                        json.dumps(q.get("options", [])),
                        1 if q.get("required", True) else 0,
                        json.dumps(q.get("config", {})),
                        now,
                    ),
                )
        return self.get_survey(record["tenant_id"], sid)  # type: ignore[return-value]

    def list_surveys(self, tenant_id: str, project_id: str, *, include_archived: bool = False) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?", "project_id = ?"]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM validation_surveys WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
                (tenant_id, project_id),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                qs = self.store._conn.execute(
                    "SELECT * FROM survey_questions WHERE survey_id = ? ORDER BY position ASC", (r["id"],)
                ).fetchall()
                cnt = self.store._conn.execute(
                    "SELECT COUNT(*) FROM survey_responses WHERE survey_id = ?", (r["id"],)
                ).fetchone()[0]
                out.append(self._hydrate_survey(r, qs, int(cnt)))
        return out

    def get_survey(self, tenant_id: str, survey_id: str) -> dict[str, Any] | None:
        with self.store._lock:
            r = self.store._conn.execute(
                "SELECT * FROM validation_surveys WHERE tenant_id = ? AND id = ?",
                (tenant_id, survey_id),
            ).fetchone()
            if not r:
                return None
            qs = self.store._conn.execute(
                "SELECT * FROM survey_questions WHERE survey_id = ? ORDER BY position ASC", (r["id"],)
            ).fetchall()
            cnt = self.store._conn.execute(
                "SELECT COUNT(*) FROM survey_responses WHERE survey_id = ?", (r["id"],)
            ).fetchone()[0]
        return self._hydrate_survey(r, qs, int(cnt))

    def get_public_survey_by_slug(self, public_slug: str) -> dict[str, Any] | None:
        with self.store._lock:
            r = self.store._conn.execute(
                "SELECT * FROM validation_surveys WHERE public_slug = ? AND archived_at IS NULL",
                (public_slug,),
            ).fetchone()
            if not r:
                return None
            qs = self.store._conn.execute(
                "SELECT * FROM survey_questions WHERE survey_id = ? ORDER BY position ASC", (r["id"],)
            ).fetchall()
        return self._hydrate_survey(r, qs, 0)

    def update_survey_status(self, tenant_id: str, survey_id: str, status: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        extra = ""
        if status == "PUBLISHED":
            extra = ", published_at = COALESCE(published_at, ?)"
        elif status == "CLOSED":
            extra = ", closed_at = ?"
        params: list[Any] = [status, now]
        if extra:
            params.append(now)
        params.extend([tenant_id, survey_id])
        with self.store.transaction() as conn:
            cur = conn.execute(
                f"UPDATE validation_surveys SET status = ?, updated_at = ?{extra} WHERE tenant_id = ? AND id = ?",
                params,
            )
            if cur.rowcount == 0:
                return None
        return self.get_survey(tenant_id, survey_id)

    def submit_survey_response(self, record: dict[str, Any]) -> dict[str, Any]:
        rid = f"sresp-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO survey_responses (
                  id, tenant_id, survey_id, respondent_hash, segment, answers_json,
                  completed, is_demo, evidence_type, submitted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rid,
                    record["tenant_id"],
                    record["survey_id"],
                    record["respondent_hash"],
                    record.get("segment"),
                    json.dumps(record.get("answers", {})),
                    1 if record.get("completed", True) else 0,
                    1 if record.get("is_demo") else 0,
                    record.get("evidence_type", "USER_SUBMITTED"),
                    now,
                ),
            )
        return {
            "id": rid,
            "survey_id": record["survey_id"],
            "respondent_hash": record["respondent_hash"],
            "segment": record.get("segment"),
            "answers": record.get("answers", {}),
            "completed": bool(record.get("completed", True)),
            "is_demo": bool(record.get("is_demo", False)),
            "evidence_type": record.get("evidence_type", "USER_SUBMITTED"),
            "submitted_at": now,
        }

    def list_survey_responses(self, tenant_id: str, survey_id: str) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                "SELECT * FROM survey_responses WHERE tenant_id = ? AND survey_id = ? ORDER BY submitted_at DESC",
                (tenant_id, survey_id),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "survey_id": r["survey_id"],
                "respondent_hash": r["respondent_hash"],
                "segment": r["segment"],
                "answers": json.loads(r["answers_json"]),
                "completed": bool(r["completed"]),
                "is_demo": bool(r["is_demo"]),
                "evidence_type": r["evidence_type"],
                "submitted_at": r["submitted_at"],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Landing Pages, Events & Waitlist
    # ------------------------------------------------------------------
    def _hydrate_lp(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "project_id": r["project_id"],
            "experiment_id": r["experiment_id"],
            "public_slug": r["public_slug"],
            "product_concept": r["product_concept"],
            "headline": r["headline"],
            "value_proposition": r["value_proposition"],
            "target_audience": r["target_audience"],
            "primary_cta": r["primary_cta"],
            "price_display": r["price_display"],
            "duration_days": r["duration_days"],
            "success_criteria": r["success_criteria"],
            "status": r["status"],
            "is_demo": bool(r["is_demo"]),
            "created_by": r["created_by"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_landing_page(self, record: dict[str, Any]) -> dict[str, Any]:
        lid = record.get("id") or f"vlp-{uuid.uuid4().hex[:12]}"
        slug = record.get("public_slug") or f"lp-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO landing_page_experiments (
                  id, tenant_id, project_id, experiment_id, public_slug, product_concept,
                  headline, value_proposition, target_audience, primary_cta, price_display,
                  duration_days, success_criteria, status, is_demo, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lid,
                    record["tenant_id"],
                    record["project_id"],
                    record.get("experiment_id"),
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
                    1 if record.get("is_demo") else 0,
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
        return [p for p in self.list_landing_pages(record["tenant_id"], record["project_id"]) if p["id"] == lid][0]

    def list_landing_pages(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                "SELECT * FROM landing_page_experiments WHERE tenant_id = ? AND project_id = ? AND archived_at IS NULL ORDER BY created_at DESC",
                (tenant_id, project_id),
            ).fetchall()
        out = []
        for r in rows:
            item = self._hydrate_lp(r)
            item["stats"] = self.get_landing_page_stats(tenant_id, r["id"])
            out.append(item)
        return out

    def get_public_landing_page_by_slug(self, public_slug: str) -> dict[str, Any] | None:
        with self.store._lock:
            r = self.store._conn.execute(
                "SELECT * FROM landing_page_experiments WHERE public_slug = ? AND archived_at IS NULL",
                (public_slug,),
            ).fetchone()
        return self._hydrate_lp(r) if r else None

    def update_landing_page_status(self, tenant_id: str, landing_page_id: str, status: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self.store.transaction() as conn:
            cur = conn.execute(
                "UPDATE landing_page_experiments SET status = ?, updated_at = ? WHERE tenant_id = ? AND id = ?",
                (status, now, tenant_id, landing_page_id),
            )
            if cur.rowcount == 0:
                return None
            r = conn.execute(
                "SELECT * FROM landing_page_experiments WHERE tenant_id = ? AND id = ?", (tenant_id, landing_page_id)
            ).fetchone()
        item = self._hydrate_lp(r)
        item["stats"] = self.get_landing_page_stats(tenant_id, landing_page_id)
        return item

    def record_landing_page_event(self, record: dict[str, Any]) -> dict[str, Any]:
        eid = f"lpe-{uuid.uuid4().hex[:12]}"
        now = record.get("occurred_at") or utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO landing_page_events (
                  id, tenant_id, landing_page_id, event_type, visitor_hash,
                  traffic_source, is_demo, metadata_json, occurred_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    record["tenant_id"],
                    record["landing_page_id"],
                    record["event_type"],
                    record["visitor_hash"],
                    record.get("traffic_source", "direct"),
                    1 if record.get("is_demo") else 0,
                    json.dumps(record.get("metadata", {})),
                    now,
                ),
            )
        return {"id": eid, "event_type": record["event_type"], "occurred_at": now}

    def register_waitlist(self, record: dict[str, Any]) -> dict[str, Any]:
        wid = f"wl-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM waitlist_registrations WHERE landing_page_id = ? AND contact_hash = ?",
                (record["landing_page_id"], record["contact_hash"]),
            ).fetchone()
            if existing:
                return {"id": existing["id"], "deduplicated": True, "registered_at": now}
            conn.execute(
                """
                INSERT INTO waitlist_registrations (
                  id, tenant_id, landing_page_id, contact_hash, contact_label,
                  segment, traffic_source, stated_note, is_demo, evidence_type, registered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    wid,
                    record["tenant_id"],
                    record["landing_page_id"],
                    record["contact_hash"],
                    record["contact_label"],
                    record.get("segment"),
                    record.get("traffic_source", "direct"),
                    record.get("stated_note"),
                    1 if record.get("is_demo") else 0,
                    record.get("evidence_type", "EXPERIMENTAL"),
                    now,
                ),
            )
        return {"id": wid, "deduplicated": False, "registered_at": now}

    def get_landing_page_stats(self, tenant_id: str, landing_page_id: str) -> dict[str, Any]:
        with self.store._lock:
            ev_rows = self.store._conn.execute(
                "SELECT event_type, visitor_hash, traffic_source, is_demo FROM landing_page_events WHERE tenant_id = ? AND landing_page_id = ?",
                (tenant_id, landing_page_id),
            ).fetchall()
            wl_rows = self.store._conn.execute(
                "SELECT is_demo, traffic_source FROM waitlist_registrations WHERE tenant_id = ? AND landing_page_id = ?",
                (tenant_id, landing_page_id),
            ).fetchall()

        real_visits = [r for r in ev_rows if r["event_type"] == "page_visit" and not r["is_demo"]]
        demo_visits = [r for r in ev_rows if r["event_type"] == "page_visit" and r["is_demo"]]
        real_clicks = [r for r in ev_rows if r["event_type"] == "cta_click" and not r["is_demo"]]
        real_wl = [r for r in wl_rows if not r["is_demo"]]
        demo_wl = [r for r in wl_rows if r["is_demo"]]
        unique_visitors = len({r["visitor_hash"] for r in real_visits})
        sources: dict[str, int] = {}
        for r in real_visits:
            src = r["traffic_source"] or "direct"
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
        pid = record.get("id") or f"vprc-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO pricing_experiments (
                  id, tenant_id, project_id, experiment_id, name, method, proposed_price,
                  currency, pricing_model, target_segment, test_price_points_json,
                  evidence_source, status, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    record["tenant_id"],
                    record["project_id"],
                    record.get("experiment_id"),
                    record["name"],
                    record["method"],
                    record["proposed_price"],
                    record.get("currency", "USD"),
                    record.get("pricing_model", "one_time"),
                    record["target_segment"],
                    json.dumps(record.get("test_price_points", [])),
                    record.get("evidence_source", "direct_research"),
                    record.get("status", "ACTIVE"),
                    record.get("created_by", "system"),
                    now,
                    now,
                ),
            )
        return [p for p in self.list_pricing_experiments(record["tenant_id"], record["project_id"]) if p["id"] == pid][0]

    def list_pricing_experiments(self, tenant_id: str, project_id: str) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                "SELECT * FROM pricing_experiments WHERE tenant_id = ? AND project_id = ? AND archived_at IS NULL ORDER BY created_at DESC",
                (tenant_id, project_id),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "project_id": r["project_id"],
                "experiment_id": r["experiment_id"],
                "name": r["name"],
                "method": r["method"],
                "proposed_price": r["proposed_price"],
                "currency": r["currency"],
                "pricing_model": r["pricing_model"],
                "target_segment": r["target_segment"],
                "test_price_points": json.loads(r["test_price_points_json"]),
                "evidence_source": r["evidence_source"],
                "status": r["status"],
                "created_by": r["created_by"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def record_pricing_response(self, record: dict[str, Any]) -> dict[str, Any]:
        rid = f"prsp-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        wb = record.get("would_buy")
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO pricing_responses (
                  id, tenant_id, pricing_experiment_id, respondent_code, segment,
                  behaviour_type, tested_price, would_buy, actual_amount_paid,
                  vw_too_cheap, vw_bargain, vw_expensive, vw_too_expensive,
                  evidence_source, notes, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rid,
                    record["tenant_id"],
                    record["pricing_experiment_id"],
                    record["respondent_code"],
                    record.get("segment"),
                    record["behaviour_type"],
                    record.get("tested_price"),
                    None if wb is None else (1 if wb else 0),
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
        return [r for r in self.list_pricing_responses(record["tenant_id"], record["pricing_experiment_id"]) if r["id"] == rid][0]

    def list_pricing_responses(self, tenant_id: str, pricing_experiment_id: str) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                "SELECT * FROM pricing_responses WHERE tenant_id = ? AND pricing_experiment_id = ? ORDER BY recorded_at DESC",
                (tenant_id, pricing_experiment_id),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "pricing_experiment_id": r["pricing_experiment_id"],
                "respondent_code": r["respondent_code"],
                "segment": r["segment"],
                "behaviour_type": r["behaviour_type"],
                "tested_price": r["tested_price"],
                "would_buy": None if r["would_buy"] is None else bool(r["would_buy"]),
                "actual_amount_paid": r["actual_amount_paid"],
                "vw_too_cheap": r["vw_too_cheap"],
                "vw_bargain": r["vw_bargain"],
                "vw_expensive": r["vw_expensive"],
                "vw_too_expensive": r["vw_too_expensive"],
                "evidence_source": r["evidence_source"],
                "notes": r["notes"],
                "recorded_at": r["recorded_at"],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Supporting & Contradicting Evidence Links
    # ------------------------------------------------------------------
    def _hydrate_ev_link(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "project_id": r["project_id"],
            "source_kind": r["source_kind"],
            "source_ref_id": r["source_ref_id"],
            "source_label": r["source_label"],
            "collection_method": r["collection_method"],
            "collection_date": r["collection_date"],
            "excerpt": r["excerpt"],
            "stance": r["stance"],
            "evidence_type": r["evidence_type"],
            "is_independent": bool(r["is_independent"]),
            "is_user_submitted": bool(r["is_user_submitted"]),
            "is_inferred": bool(r["is_inferred"]),
            "is_critical_contradiction": bool(r["is_critical_contradiction"]),
            "resolved": bool(r["resolved"]),
            "resolution_note": r["resolution_note"],
            "created_by": r["created_by"],
            "created_at": r["created_at"],
        }

    def add_evidence_link(self, record: dict[str, Any]) -> dict[str, Any]:
        lid = f"vev-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO validation_evidence_links (
                  id, tenant_id, project_id, source_kind, source_ref_id, source_label,
                  collection_method, collection_date, excerpt, stance, evidence_type,
                  is_independent, is_user_submitted, is_inferred, is_critical_contradiction,
                  resolved, resolution_note, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, ?, ?)
                """,
                (
                    lid,
                    record["tenant_id"],
                    record["project_id"],
                    record["source_kind"],
                    record.get("source_ref_id"),
                    record["source_label"],
                    record["collection_method"],
                    record.get("collection_date") or now,
                    record["excerpt"],
                    record["stance"],
                    record["evidence_type"],
                    1 if record.get("is_independent", True) else 0,
                    1 if record.get("is_user_submitted", False) else 0,
                    1 if record.get("is_inferred", False) else 0,
                    1 if record.get("is_critical_contradiction", False) else 0,
                    record.get("created_by", "system"),
                    now,
                ),
            )
        return [e for e in self.list_evidence_links(record["tenant_id"], record["project_id"]) if e["id"] == lid][0]

    def list_evidence_links(
        self, tenant_id: str, project_id: str, *, stance: str | None = None
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?", "project_id = ?"]
        params: list[Any] = [tenant_id, project_id]
        if stance and stance != "all":
            clauses.append("stance = ?")
            params.append(stance)
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM validation_evidence_links WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
                params,
            ).fetchall()
        return [self._hydrate_ev_link(r) for r in rows]

    def resolve_contradiction(self, tenant_id: str, link_id: str, resolution_note: str) -> dict[str, Any] | None:
        with self.store.transaction() as conn:
            cur = conn.execute(
                "UPDATE validation_evidence_links SET resolved = 1, resolution_note = ? WHERE tenant_id = ? AND id = ?",
                (resolution_note, tenant_id, link_id),
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM validation_evidence_links WHERE tenant_id = ? AND id = ?", (tenant_id, link_id)).fetchone()
        return self._hydrate_ev_link(row) if row else None

    # ------------------------------------------------------------------
    # Assessments, Immutable Decisions & Audit Logs
    # ------------------------------------------------------------------
    def save_assessment(self, record: dict[str, Any]) -> dict[str, Any]:
        aid = f"vass-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO validation_assessments (
                  id, tenant_id, project_id, total_score, confidence_label, recommended_status,
                  dimensions_json, contradictions_summary_json, score_delta, change_explanation,
                  evidence_counts_json, assessed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid,
                    record["tenant_id"],
                    record["project_id"],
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
        return self.list_assessments(record["tenant_id"], record["project_id"], limit=1)[0]

    def list_assessments(self, tenant_id: str, project_id: str, *, limit: int = 25) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                "SELECT * FROM validation_assessments WHERE tenant_id = ? AND project_id = ? ORDER BY assessed_at DESC LIMIT ?",
                (tenant_id, project_id, limit),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "project_id": r["project_id"],
                "total_score": r["total_score"],
                "confidence_label": r["confidence_label"],
                "recommended_status": r["recommended_status"],
                "dimensions": json.loads(r["dimensions_json"]),
                "contradictions_summary": json.loads(r["contradictions_summary_json"]),
                "score_delta": r["score_delta"],
                "change_explanation": r["change_explanation"],
                "evidence_counts": json.loads(r["evidence_counts_json"]),
                "assessed_at": r["assessed_at"],
            }
            for r in rows
        ]

    def record_decision(self, record: dict[str, Any]) -> dict[str, Any]:
        did = f"vdec-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO validation_decisions (
                  id, tenant_id, project_id, previous_status, new_status, actor_id,
                  actor_type, reason, evidence_considered_json, threshold_check_json, decided_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    did,
                    record["tenant_id"],
                    record["project_id"],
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
            conn.execute(
                "UPDATE validation_projects SET validation_status = ?, updated_at = ? WHERE tenant_id = ? AND id = ?",
                (record["new_status"], now, record["tenant_id"], record["project_id"]),
            )
        return self.list_decisions(record["tenant_id"], record["project_id"], limit=1)[0]

    def list_decisions(
        self, tenant_id: str, project_id: str | None = None, *, limit: int = 50
    ) -> list[dict[str, Any]]:
        clauses = ["d.tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if project_id:
            clauses.append("d.project_id = ?")
            params.append(project_id)
        params.append(limit)
        with self.store._lock:
            rows = self.store._conn.execute(
                f"""
                SELECT d.*, p.title AS project_title, p.opportunity_id
                FROM validation_decisions d
                LEFT JOIN validation_projects p ON p.id = d.project_id
                WHERE {' AND '.join(clauses)}
                ORDER BY d.decided_at DESC LIMIT ?
                """,
                params,
            ).fetchall()
        return [
            {
                "id": r["id"],
                "project_id": r["project_id"],
                "project_title": r["project_title"],
                "opportunity_id": r["opportunity_id"],
                "previous_status": r["previous_status"],
                "new_status": r["new_status"],
                "actor_id": r["actor_id"],
                "actor_type": r["actor_type"],
                "reason": r["reason"],
                "evidence_considered": json.loads(r["evidence_considered_json"]),
                "threshold_check": json.loads(r["threshold_check_json"]),
                "decided_at": r["decided_at"],
            }
            for r in rows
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
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO validation_audit_logs (
                  id, tenant_id, project_id, actor_id, action, resource_type,
                  resource_id, details_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"vaud-{uuid.uuid4().hex[:12]}",
                    tenant_id,
                    project_id,
                    actor_id,
                    action,
                    resource_type,
                    resource_id,
                    json.dumps(details or {}),
                    utc_now_iso(),
                ),
            )

    def list_validation_audits(
        self, tenant_id: str, project_id: str | None = None, *, limit: int = 100
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        params.append(limit)
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM validation_audit_logs WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
        return [
            {
                "id": r["id"],
                "project_id": r["project_id"],
                "actor_id": r["actor_id"],
                "action": r["action"],
                "resource_type": r["resource_type"],
                "resource_id": r["resource_id"],
                "details": json.loads(r["details_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
