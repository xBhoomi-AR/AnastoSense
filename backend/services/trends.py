"""Longitudinal trend calculations and POD1 reference comparisons."""
from __future__ import annotations

import math
import statistics
from datetime import datetime
from typing import Any

from backend.services.quality import evaluate_packet_freshness


def _parse_iso(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def compute_metric_trend(
    metric_name: str,
    unit: str,
    series: list[dict[str, Any]],
    reference_value: float | None = None,
    reference_status: str = "pending",
    reference_unit: str | None = None,
    reference_source: str | None = None,
    current_source: str | None = None,
    stale_after_sec: int = 120,
) -> dict[str, Any]:
    """Compute descriptive change, rate, persistence, moving average, and variability.

    Never divides by zero, never compares incompatible units, and keeps POD1 reference
    explicitly separate from continuous reset.
    """
    valid_points = [
        p for p in series
        if p.get("value") is not None and isinstance(p["value"], (int, float)) and math.isfinite(float(p["value"]))
    ]
    if not valid_points:
        return {
            "metric": metric_name,
            "unit": unit,
            "status": "unavailable",
            "current": None,
            "reference": reference_value,
            "reference_status": reference_status,
            "absolute_change": None,
            "percentage_change": None,
            "direction": "unavailable",
            "rate_per_hour": None,
            "persistence_count": 0,
            "moving_average": None,
            "variability_sd": None,
            "freshness": "unavailable",
            "latest_timestamp": None,
            "note": "No finite observations available.",
        }

    vals = [float(p["value"]) for p in valid_points]
    latest = valid_points[-1]
    current = vals[-1]
    latest_ts = latest.get("timestamp")
    freshness_info = evaluate_packet_freshness(latest_ts, stale_after_sec=stale_after_sec)

    # Validate reference compatibility
    can_compare_ref = (
        reference_status == "available"
        and reference_value is not None
        and math.isfinite(float(reference_value))
        and (reference_unit is None or reference_unit == unit)
    )

    abs_change: float | None = None
    pct_change: float | None = None
    if can_compare_ref:
        ref_f = float(reference_value)  # type: ignore[arg-type]
        abs_change = round(current - ref_f, 3)
        if abs(ref_f) > 1e-9:
            pct_change = round(((current - ref_f) / ref_f) * 100.0, 2)
        else:
            pct_change = None  # Zero denominator guarded

    # Direction & rate over available points
    direction = "stable"
    rate_per_hour: float | None = None
    if len(valid_points) >= 2:
        prev_val = vals[-2]
        delta = current - prev_val
        tol = max(0.01, abs(prev_val) * 0.02)
        if delta > tol:
            direction = "rising"
        elif delta < -tol:
            direction = "falling"
        else:
            direction = "stable"

        t1 = _parse_iso(str(valid_points[-2].get("timestamp", "")))
        t2 = _parse_iso(str(latest_ts or ""))
        if t1 and t2:
            dt_hours = (t2 - t1).total_seconds() / 3600.0
            if dt_hours > 1e-6:
                rate_per_hour = round(delta / dt_hours, 3)

    # Persistence count: consecutive latest points moving or staying shifted in same direction from reference
    persistence_count = 0
    if can_compare_ref and abs_change is not None and abs(abs_change) > 1e-6:
        sign = 1 if abs_change > 0 else -1
        ref_f = float(reference_value)  # type: ignore[arg-type]
        for v in reversed(vals):
            if (v - ref_f) * sign > 0:
                persistence_count += 1
            else:
                break

    window = vals[-min(5, len(vals)):]
    moving_avg = round(statistics.mean(window), 3)
    variability_sd = round(statistics.stdev(vals), 3) if len(vals) >= 2 else 0.0

    note = None
    if reference_source and current_source and reference_source != current_source:
        note = f"Source changed ({reference_source} -> {current_source}); interpret reference delta cautiously."
    if can_compare_ref and pct_change is None:
        note = "Percentage change unavailable because POD1 reference equals zero."

    return {
        "metric": metric_name,
        "unit": unit,
        "status": "available",
        "current": round(current, 3),
        "reference": round(float(reference_value), 3) if reference_value is not None else None,
        "reference_status": reference_status,
        "absolute_change": abs_change,
        "percentage_change": pct_change,
        "direction": direction,
        "rate_per_hour": rate_per_hour,
        "persistence_count": persistence_count,
        "moving_average": moving_avg,
        "variability_sd": variability_sd,
        "freshness": freshness_info["freshness"],
        "age_seconds": freshness_info["age_seconds"],
        "latest_timestamp": latest_ts,
        "note": note,
    }
