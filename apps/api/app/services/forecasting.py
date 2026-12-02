"""Forecast Ledger — Reproducible Baselines, Immutable Snapshots & Outcome Evaluation (Section 9)."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from app.core.config import get_settings
from app.services.repositories.base import Phase3Repository
from app.services.storage import utc_now_iso

ForecastModel = Literal["moving_average", "exponential_smoothing", "linear_trend", "seasonal_naive"]


def _moving_average(values: list[float], window: int = 3) -> float:
    tail = values[-min(window, len(values)) :]
    return round(sum(tail) / len(tail), 4)


def _exponential_smoothing(values: list[float], alpha: float = 0.5) -> tuple[float, list[float]]:
    fitted = [values[0]]
    level = values[0]
    for v in values[1:]:
        level = alpha * v + (1.0 - alpha) * level
        fitted.append(level)
    return round(level, 4), fitted


def _linear_trend(values: list[float]) -> tuple[float, list[float]]:
    n = len(values)
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(values) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return round(mean_y, 4), [mean_y] * n
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values)) / denom
    intercept = mean_y - slope * mean_x
    fitted = [intercept + slope * x for x in xs]
    pred = max(0.0, intercept + slope * n)
    return round(pred, 4), fitted


def create_immutable_forecast(
    *,
    repo: Phase3Repository,
    tenant_id: str,
    target_type: str,
    subject_id: str,
    subject_title: str,
    product_category: str | None,
    historical_window: list[dict[str, Any]],
    horizon_days: int = 30,
    model_name: ForecastModel = "exponential_smoothing",
    assumptions: list[str] | None = None,
    evidence_references: list[str] | None = None,
    prediction_date_iso: str | None = None,
) -> dict[str, Any]:
    """Generate a reproducible, baseline-compared forecast and store an immutable snapshot before outcome."""
    settings = get_settings()
    min_pts = settings.forecast_min_history_points

    if len(historical_window) < min_pts:
        raise ValueError(
            f"Insufficient historical data for numerical forecasting: received {len(historical_window)} "
            f"period(s), require at least {min_pts}. Collect additional historical observations first."
        )

    values = [float(pt["value"]) for pt in historical_window]
    if any(v < 0 for v in values):
        raise ValueError("Historical observation values cannot be negative.")

    baseline_value = values[-1]
    baseline_pred = _moving_average(values, window=3)
    selected_model = model_name
    model_version = "cuepoint-forecast-v3.0"
    extra_limitation = ""

    if model_name == "seasonal_naive":
        if len(values) >= 6:
            predicted = round(values[-3], 4)
            fitted = values[:3] + values[:-3]
        else:
            selected_model = "exponential_smoothing"
            predicted, fitted = _exponential_smoothing(values)
            extra_limitation = " Seasonal-naive requested with < 6 periods; fell back transparently to exponential smoothing."
    elif model_name == "linear_trend":
        predicted, fitted = _linear_trend(values)
    elif model_name == "moving_average":
        predicted = baseline_pred
        fitted = [sum(values[max(0, i - 2) : i + 1]) / len(values[max(0, i - 2) : i + 1]) for i in range(len(values))]
    else:
        predicted, fitted = _exponential_smoothing(values)

    # Compute statistically supported 90% residual interval ONLY when >= 4 observations exist
    residuals = [abs(a - f) for a, f in zip(values[1:], fitted[1:])]
    if len(values) >= 4 and residuals:
        rmse_in = math.sqrt(sum((a - f) ** 2 for a, f in zip(values[1:], fitted[1:])) / len(residuals))
        margin = round(1.645 * max(0.5, rmse_in), 4)
        pred_lower: float | None = round(max(0.0, predicted - margin), 4)
        pred_upper: float | None = round(predicted + margin, 4)
        conf_explanation = (
            f"90% residual interval [{pred_lower:.2f}, {pred_upper:.2f}] derived from {len(values)} historical periods "
            f"(in-sample RMSE {rmse_in:.2f}). Separates model residual variance from external source-coverage shifts."
        )
    else:
        pred_lower = None
        pred_upper = None
        conf_explanation = (
            f"Qualitative confidence only (low): {len(values)} historical periods are insufficient for a statistically "
            "meaningful prediction interval. Evaluate against observed outcome before relying on magnitude."
        )

    delta = predicted - baseline_value
    rel_change = delta / max(1.0, baseline_value)
    direction: Literal["up", "flat", "down"] = (
        "up" if rel_change > 0.05 else ("down" if rel_change < -0.05 else "flat")
    )

    pred_dt = (
        datetime.fromisoformat(prediction_date_iso.replace("Z", "+00:00"))
        if prediction_date_iso
        else datetime.now(timezone.utc)
    )
    target_dt = pred_dt + timedelta(days=horizon_days)

    forecast_record = {
        "tenant_id": tenant_id,
        "target_type": target_type,
        "subject_id": subject_id,
        "subject_title": subject_title,
        "product_category": product_category,
        "baseline_value": baseline_value,
        "horizon_days": horizon_days,
        "prediction_date": pred_dt.isoformat(),
        "target_date": target_dt.isoformat(),
        "predicted_value": predicted,
        "predicted_lower": pred_lower,
        "predicted_upper": pred_upper,
        "predicted_direction": direction,
        "historical_window": historical_window,
        "model_name": selected_model,
        "model_version": model_version,
        "baseline_model_name": "moving_average_3",
        "baseline_predicted_value": baseline_pred,
        "confidence_explanation": conf_explanation,
        "assumptions": assumptions
        or [
            "Assumes connector/source collection coverage remains comparable during the forecast horizon.",
            "Trained strictly on historical observations available on or before prediction_date (no future leakage).",
        ],
        "evidence_references": evidence_references or [],
        "limitations": (
            f"Forecast generated over {len(values)} historical periods using '{selected_model}' vs baseline 'moving_average_3' ({baseline_pred})."
            f"{extra_limitation} Not calibrated until sufficient out-of-sample evaluations accumulate."
        ),
        "evaluation_status": "PENDING_OUTCOME",
    }

    snapshot_hash = hashlib.sha256(
        json.dumps(forecast_record, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return repo.create_forecast(forecast_record, snapshot_hash=snapshot_hash)


def evaluate_forecast_outcome(
    *,
    repo: Phase3Repository,
    tenant_id: str,
    forecast_id: str,
    actual_value: float | None,
    coverage_changed_materially: bool = False,
    coverage_limitation_note: str | None = None,
) -> dict[str, Any]:
    """Evaluate a recorded forecast against observed actuals using MAE, RMSE, MASE & directional accuracy."""
    fct = repo.get_forecast(tenant_id, forecast_id)
    if not fct:
        raise KeyError("Forecast not found in tenant workspace.")

    if actual_value is None:
        return repo.record_forecast_evaluation(
            {
                "tenant_id": tenant_id,
                "forecast_id": forecast_id,
                "actual_value": None,
                "mae": None,
                "rmse": None,
                "mase": None,
                "directional_correct": None,
                "within_interval": None,
                "coverage_limitation_note": coverage_limitation_note
                or "Actual outcome data unavailable for the target horizon.",
                "evaluation_status": "INSUFFICIENT_OUTCOME_DATA",
            }
        )

    pred = float(fct["predicted_value"])
    base = float(fct["baseline_value"])
    err = abs(actual_value - pred)
    mae = round(err, 4)
    rmse = round(math.sqrt((actual_value - pred) ** 2), 4)

    # Scale-independent MASE using in-sample 1-step naive absolute differences (safe when actual == 0!)
    hist_vals = [float(pt["value"]) for pt in fct.get("historical_window", [])]
    naive_diffs = [abs(hist_vals[i] - hist_vals[i - 1]) for i in range(1, len(hist_vals))]
    mean_naive_err = (sum(naive_diffs) / len(naive_diffs)) if naive_diffs else 0.0
    mase = round(err / mean_naive_err, 4) if mean_naive_err > 1e-6 else None

    actual_delta = actual_value - base
    actual_rel = actual_delta / max(1.0, base)
    actual_dir = "up" if actual_rel > 0.05 else ("down" if actual_rel < -0.05 else "flat")
    directional_correct = actual_dir == fct["predicted_direction"]

    within_interval: bool | None = None
    if fct.get("predicted_lower") is not None and fct.get("predicted_upper") is not None:
        within_interval = float(fct["predicted_lower"]) <= actual_value <= float(fct["predicted_upper"])

    note = coverage_limitation_note
    if coverage_changed_materially:
        note = (note + " " if note else "") + (
            "WARNING: Source collection coverage changed materially during this horizon; "
            "error metrics must be interpreted with caution."
        )

    return repo.record_forecast_evaluation(
        {
            "tenant_id": tenant_id,
            "forecast_id": forecast_id,
            "actual_value": actual_value,
            "mae": mae,
            "rmse": rmse,
            "mase": mase,
            "directional_correct": directional_correct,
            "within_interval": within_interval,
            "coverage_limitation_note": note,
            "evaluation_status": "EVALUATED",
        }
    )


def compute_forecast_performance_summary(
    repo: Phase3Repository, tenant_id: str
) -> dict[str, Any]:
    """Summarize forecast accuracy & honest calibration status across all tenant forecasts."""
    settings = get_settings()
    forecasts = repo.list_forecasts(tenant_id)
    evaluated_latest = [
        f["evaluations"][0]
        for f in forecasts
        if f["evaluation_status"] == "EVALUATED" and f.get("evaluations")
    ]

    eval_count = len(evaluated_latest)
    min_cal = settings.forecast_calibration_min_evals
    is_calibrated = eval_count >= min_cal

    maes = [e["mae"] for e in evaluated_latest if e.get("mae") is not None]
    rmses = [e["rmse"] for e in evaluated_latest if e.get("rmse") is not None]
    mases = [e["mase"] for e in evaluated_latest if e.get("mase") is not None]
    dir_hits = [e["directional_correct"] for e in evaluated_latest if e.get("directional_correct") is not None]
    int_hits = [e["within_interval"] for e in evaluated_latest if e.get("within_interval") is not None]

    return {
        "total_forecasts": len(forecasts),
        "pending_outcome": sum(1 for f in forecasts if f["evaluation_status"] == "PENDING_OUTCOME"),
        "evaluated_count": eval_count,
        "insufficient_outcome_data": sum(
            1 for f in forecasts if f["evaluation_status"] == "INSUFFICIENT_OUTCOME_DATA"
        ),
        "mean_mae": round(sum(maes) / len(maes), 3) if maes else None,
        "mean_rmse": round(sum(rmses) / len(rmses), 3) if rmses else None,
        "mean_mase": round(sum(mases) / len(mases), 3) if mases else None,
        "directional_accuracy_pct": round((sum(1 for d in dir_hits if d) / len(dir_hits)) * 100.0, 1)
        if dir_hits
        else None,
        "interval_coverage_pct": round((sum(1 for x in int_hits if x) / len(int_hits)) * 100.0, 1)
        if int_hits
        else None,
        "calibration_status": "CALIBRATION_TRACKED" if is_calibrated else "INSUFFICIENT_EVALUATIONS_FOR_CALIBRATION",
        "calibration_note": (
            f"Based on {eval_count} evaluated forecasts."
            if is_calibrated
            else f"Model is NOT yet calibrated: {eval_count}/{min_cal} completed out-of-sample evaluations recorded."
        ),
        "computed_at": utc_now_iso(),
    }
