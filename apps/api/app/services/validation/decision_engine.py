"""Gated Validation Decision Engine with Configurable Thresholds & Immutable Audit History.

Key Invariants:
  - A high AI opportunity score NEVER automatically promotes an opportunity to VALIDATED.
  - Promotion to VALIDATED checks ALL configurable gates:
      1. Minimum independent evidence volume
      2. Minimum Evidence Quality score
      3. Independent supporting observations
      4. Problem Evidence score
      5. Demand Evidence score
      6. Solution Interest score
      7. Willingness-to-Pay score (and real behavioural WTP when required)
      8. Zero unresolved critical contradictions
  - Supports explicit downgrades when new contradictory evidence appears.
  - Every status change writes an immutable validation_decisions row and audit log.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

ValidationStatus = Literal[
    "UNVALIDATED",
    "VALIDATING",
    "WEAK_EVIDENCE",
    "PROMISING",
    "VALIDATED",
    "REJECTED",
    "NEEDS_MORE_EVIDENCE",
]

VALID_STATUSES: set[str] = {
    "UNVALIDATED",
    "VALIDATING",
    "WEAK_EVIDENCE",
    "PROMISING",
    "VALIDATED",
    "REJECTED",
    "NEEDS_MORE_EVIDENCE",
}


@dataclass(frozen=True)
class ValidationThresholds:
    min_independent_observations: int = 3
    min_unique_interviews: int = 3
    min_total_evidence_units: int = 10
    min_problem_score: float = 55.0
    min_demand_score: float = 45.0
    min_solution_score: float = 45.0
    min_wtp_score: float = 50.0
    min_evidence_quality_score: float = 50.0
    require_real_wtp_behaviour: bool = True
    max_unresolved_critical_contradictions: int = 0

    @classmethod
    def from_overrides(cls, overrides: dict[str, Any] | None) -> "ValidationThresholds":
        if not overrides:
            return cls()
        defaults = cls()
        return cls(
            min_independent_observations=int(overrides.get("min_independent_observations", defaults.min_independent_observations)),
            min_unique_interviews=int(overrides.get("min_unique_interviews", defaults.min_unique_interviews)),
            min_total_evidence_units=int(overrides.get("min_total_evidence_units", defaults.min_total_evidence_units)),
            min_problem_score=float(overrides.get("min_problem_score", defaults.min_problem_score)),
            min_demand_score=float(overrides.get("min_demand_score", defaults.min_demand_score)),
            min_solution_score=float(overrides.get("min_solution_score", defaults.min_solution_score)),
            min_wtp_score=float(overrides.get("min_wtp_score", defaults.min_wtp_score)),
            min_evidence_quality_score=float(overrides.get("min_evidence_quality_score", defaults.min_evidence_quality_score)),
            require_real_wtp_behaviour=bool(overrides.get("require_real_wtp_behaviour", defaults.require_real_wtp_behaviour)),
            max_unresolved_critical_contradictions=int(
                overrides.get("max_unresolved_critical_contradictions", defaults.max_unresolved_critical_contradictions)
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "min_independent_observations": self.min_independent_observations,
            "min_unique_interviews": self.min_unique_interviews,
            "min_total_evidence_units": self.min_total_evidence_units,
            "min_problem_score": self.min_problem_score,
            "min_demand_score": self.min_demand_score,
            "min_solution_score": self.min_solution_score,
            "min_wtp_score": self.min_wtp_score,
            "min_evidence_quality_score": self.min_evidence_quality_score,
            "require_real_wtp_behaviour": self.require_real_wtp_behaviour,
            "max_unresolved_critical_contradictions": self.max_unresolved_critical_contradictions,
        }


def evaluate_promotion_gates(
    assessment: dict[str, Any], thresholds: ValidationThresholds
) -> dict[str, Any]:
    """Check whether current evidence meets every gate required for promotion to VALIDATED."""
    dims = assessment.get("dimensions") or {}
    counts = assessment.get("evidence_counts") or {}

    def _score(name: str) -> float:
        val = (dims.get(name) or {}).get("score")
        return float(val) if val is not None else -1.0

    total_units = (
        int(counts.get("independent_observations", 0))
        + int(counts.get("unique_interview_participants", 0))
        + int(counts.get("real_survey_responses", 0))
        + int(counts.get("real_waitlist_signups", 0))
        + int(counts.get("deposits_or_preorders", 0))
        + int(counts.get("verified_purchases", 0))
    )
    real_wtp_count = int(counts.get("deposits_or_preorders", 0)) + int(counts.get("verified_purchases", 0))
    unresolved_crit = int(counts.get("unresolved_critical_contradictions", 0))

    checks = [
        {
            "gate": "independent_observations",
            "passed": int(counts.get("independent_observations", 0)) >= thresholds.min_independent_observations,
            "actual": int(counts.get("independent_observations", 0)),
            "required": thresholds.min_independent_observations,
        },
        {
            "gate": "unique_interviews",
            "passed": int(counts.get("unique_interview_participants", 0)) >= thresholds.min_unique_interviews,
            "actual": int(counts.get("unique_interview_participants", 0)),
            "required": thresholds.min_unique_interviews,
        },
        {
            "gate": "minimum_evidence_volume",
            "passed": total_units >= thresholds.min_total_evidence_units,
            "actual": total_units,
            "required": thresholds.min_total_evidence_units,
        },
        {
            "gate": "problem_validation",
            "passed": _score("problem_evidence") >= thresholds.min_problem_score,
            "actual": (dims.get("problem_evidence") or {}).get("score"),
            "required": thresholds.min_problem_score,
        },
        {
            "gate": "demand_validation",
            "passed": _score("demand_evidence") >= thresholds.min_demand_score,
            "actual": (dims.get("demand_evidence") or {}).get("score"),
            "required": thresholds.min_demand_score,
        },
        {
            "gate": "solution_interest",
            "passed": _score("solution_interest") >= thresholds.min_solution_score,
            "actual": (dims.get("solution_interest") or {}).get("score"),
            "required": thresholds.min_solution_score,
        },
        {
            "gate": "willingness_to_pay",
            "passed": _score("willingness_to_pay") >= thresholds.min_wtp_score
            and (not thresholds.require_real_wtp_behaviour or real_wtp_count >= 1),
            "actual": {
                "score": (dims.get("willingness_to_pay") or {}).get("score"),
                "real_wtp_behaviour_count": real_wtp_count,
            },
            "required": {
                "min_score": thresholds.min_wtp_score,
                "require_real_wtp_behaviour": thresholds.require_real_wtp_behaviour,
            },
        },
        {
            "gate": "evidence_quality",
            "passed": _score("evidence_quality") >= thresholds.min_evidence_quality_score,
            "actual": (dims.get("evidence_quality") or {}).get("score"),
            "required": thresholds.min_evidence_quality_score,
        },
        {
            "gate": "no_unresolved_critical_contradictions",
            "passed": unresolved_crit <= thresholds.max_unresolved_critical_contradictions,
            "actual": unresolved_crit,
            "required": f"<= {thresholds.max_unresolved_critical_contradictions}",
        },
    ]

    failed_gates = [c["gate"] for c in checks if not c["passed"]]
    return {
        "eligible_for_validated": len(failed_gates) == 0,
        "failed_gates": failed_gates,
        "checks": checks,
        "thresholds": thresholds.to_dict(),
    }


def validate_status_transition(
    *,
    current_status: str,
    target_status: str,
    assessment: dict[str, Any],
    thresholds: ValidationThresholds,
    reason: str,
) -> dict[str, Any]:
    """Validate whether transitioning to target_status is allowed; raise ValueError with unmet gates if blocked."""
    if target_status not in VALID_STATUSES:
        raise ValueError(f"Invalid validation status '{target_status}'.")
    if not (reason or "").strip() or len(reason.strip()) < 5:
        raise ValueError("Every validation status decision requires an explicit reason (at least 5 characters).")

    gate_eval = evaluate_promotion_gates(assessment, thresholds)
    if target_status == "VALIDATED" and not gate_eval["eligible_for_validated"]:
        raise ValueError(
            "Cannot promote opportunity to VALIDATED. Unmet validation gates: "
            + ", ".join(gate_eval["failed_gates"])
            + ". A high AI opportunity score never bypasses commercial validation evidence."
        )
    return gate_eval
