"""Data quality, freshness, and derived haematological index validation."""
from __future__ import annotations

import math
from datetime import datetime, timezone, timedelta
from typing import Any


def _now_ist() -> datetime:
    return datetime.now(timezone(timedelta(hours=5, minutes=30)))


def _is_valid_positive(val: float | None, allow_zero: bool = True) -> bool:
    if val is None:
        return False
    if not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        return False
    return val >= 0 if allow_zero else val > 0


def compute_derived_indices(
    neutrophils: float | None,
    lymphocytes: float | None,
    monocytes: float | None,
    platelets: float | None,
    cell_count_unit: str = "10^9/L",
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Compute SIRI, PLR, and NLR strictly from consistent absolute counts (10^9/L)."""
    ts = timestamp or _now_ist().isoformat(timespec="seconds")

    def _unavailable(name: str, formula: str, inputs: dict[str, Any], reason: str) -> dict[str, Any]:
        return {
            "name": name,
            "status": "unavailable",
            "value": None,
            "formula": formula,
            "unit": "10^9/L" if name == "SIRI" else "ratio",
            "inputs": inputs,
            "reason": reason,
            "timestamp": ts,
        }

    unit_ok = cell_count_unit == "10^9/L"
    inputs_all = {
        "neutrophils_10e9_l": neutrophils,
        "lymphocytes_10e9_l": lymphocytes,
        "monocytes_10e9_l": monocytes,
        "platelets_10e9_l": platelets,
        "cell_count_unit": cell_count_unit,
    }

    # SIRI = neutrophils * monocytes / lymphocytes
    siri_formula = "neutrophils * monocytes / lymphocytes"
    if not unit_ok:
        siri_obj = _unavailable("SIRI", siri_formula, inputs_all, f"Mismatched unit '{cell_count_unit}'; expected consistent '10^9/L' absolute counts.")
    elif not (_is_valid_positive(neutrophils) and _is_valid_positive(monocytes) and _is_valid_positive(lymphocytes, allow_zero=False)):
        reason = "Zero or invalid lymphocyte denominator" if lymphocytes == 0 else "Missing, negative, or non-finite absolute count input"
        siri_obj = _unavailable("SIRI", siri_formula, inputs_all, reason)
    else:
        siri_val = round((float(neutrophils) * float(monocytes)) / float(lymphocytes), 3)
        siri_obj = {
            "name": "SIRI",
            "status": "available",
            "value": siri_val,
            "formula": siri_formula,
            "unit": "10^9/L",
            "inputs": inputs_all,
            "reason": None,
            "timestamp": ts,
        }

    # PLR = platelets / lymphocytes
    plr_formula = "platelets / lymphocytes"
    if not unit_ok:
        plr_obj = _unavailable("PLR", plr_formula, inputs_all, f"Mismatched unit '{cell_count_unit}'; expected consistent '10^9/L' absolute counts.")
    elif not (_is_valid_positive(platelets) and _is_valid_positive(lymphocytes, allow_zero=False)):
        reason = "Zero or invalid lymphocyte denominator" if lymphocytes == 0 else "Missing, negative, or non-finite absolute count input"
        plr_obj = _unavailable("PLR", plr_formula, inputs_all, reason)
    else:
        plr_val = round(float(platelets) / float(lymphocytes), 2)
        plr_obj = {
            "name": "PLR",
            "status": "available",
            "value": plr_val,
            "formula": plr_formula,
            "unit": "ratio",
            "inputs": inputs_all,
            "reason": None,
            "timestamp": ts,
        }

    # NLR = neutrophils / lymphocytes
    nlr_formula = "neutrophils / lymphocytes"
    if not unit_ok:
        nlr_obj = _unavailable("NLR", nlr_formula, inputs_all, f"Mismatched unit '{cell_count_unit}'; expected consistent '10^9/L' absolute counts.")
    elif not (_is_valid_positive(neutrophils) and _is_valid_positive(lymphocytes, allow_zero=False)):
        reason = "Zero or invalid lymphocyte denominator" if lymphocytes == 0 else "Missing, negative, or non-finite absolute count input"
        nlr_obj = _unavailable("NLR", nlr_formula, inputs_all, reason)
    else:
        nlr_val = round(float(neutrophils) / float(lymphocytes), 2)
        nlr_obj = {
            "name": "NLR",
            "status": "available",
            "value": nlr_val,
            "formula": nlr_formula,
            "unit": "ratio",
            "inputs": inputs_all,
            "reason": None,
            "timestamp": ts,
        }

    return {"SIRI": siri_obj, "PLR": plr_obj, "NLR": nlr_obj}


def evaluate_packet_freshness(timestamp_str: str | None, stale_after_sec: int = 120) -> dict[str, Any]:
    """Classify packet age without pretending stale readings are live."""
    if not timestamp_str:
        return {"freshness": "unavailable", "age_seconds": None, "is_live": False}
    try:
        dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone(timedelta(hours=5, minutes=30)))
        age = (_now_ist() - dt).total_seconds()
        is_stale = age > stale_after_sec
        return {
            "freshness": "stale" if is_stale else "live",
            "age_seconds": round(max(0.0, age), 1),
            "is_live": not is_stale,
        }
    except ValueError:
        return {"freshness": "invalid_timestamp", "age_seconds": None, "is_live": False}
