"""Synthetic-data ML demonstration inference service (never blended with checklist)."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any
import joblib
import pandas as pd

from backend.config import settings
from backend.schemas import PostopMLRequest, PreopMLRequest
from backend.services.quality import compute_derived_indices


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def get_model_analytics() -> dict[str, Any]:
    """Return actual on-disk synthetic ML evaluation summaries, curves, and comparisons."""
    models_dir = settings.ml_dir / "models"
    preop_baseline = _read_json_if_exists(models_dir / "preoperative_metrics.json")
    preop_exp_v2 = _read_json_if_exists(models_dir / "preoperative_experimental_v2_metrics.json")
    postop = _read_json_if_exists(models_dir / "postoperative_metrics.json")
    audit = _read_json_if_exists(models_dir / "preop_audit_summary.json")
    bench_raw = _read_json_if_exists(models_dir / "preop_benchmark_results.json")

    comparison_rows: list[dict[str, str]] = []
    cmp_path = models_dir / "model_comparison.csv"
    if cmp_path.is_file():
        with cmp_path.open("r", encoding="utf-8", newline="") as handle:
            comparison_rows = list(csv.DictReader(handle))

    benchmark_models: dict[str, Any] = {}
    if bench_raw and isinstance(bench_raw.get("models"), dict):
        for key, item in bench_raw["models"].items():
            benchmark_models[key] = {
                "key": item.get("key", key),
                "display_name": item.get("display_name", key),
                "best_params": item.get("best_params", {}),
                "cv_5fold_uncalibrated": item.get("cv_5fold_uncalibrated"),
                "cv_5fold_platt_calibrated": item.get("cv_5fold_platt_calibrated"),
                "untouched_test_uncalibrated": item.get("untouched_test_uncalibrated"),
                "untouched_test_platt": item.get("untouched_test_platt"),
                "threshold_sweep_oof": item.get("threshold_sweep_oof"),
                "permutation_importance_train": item.get("permutation_importance_train"),
            }

    return {
        "evaluation_scope": "synthetic_data_evaluation_only",
        "clinical_use": False,
        "clinical_performance_claim": False,
        "disclosure": "Synthetic-data experimental performance only; not clinically validated.",
        "preoperative_baseline": preop_baseline,
        "preoperative_experimental_v2": preop_exp_v2,
        "postoperative_baseline": postop,
        "audit_summary": audit,
        "comparison_table": comparison_rows,
        "benchmark": {
            "selected_experimental_key": bench_raw.get("selected_experimental_key") if bench_raw else None,
            "learning_curves": bench_raw.get("learning_curves") if bench_raw else None,
            "models": benchmark_models,
        } if bench_raw else None,
    }


def _load_artifact(filename: str) -> dict[str, Any] | None:
    path: Path = settings.ml_dir / "models" / filename
    if not path.exists():
        return None
    return joblib.load(path)


def predict_preoperative_demo(req: PreopMLRequest) -> dict[str, Any]:
    artifact = _load_artifact("preoperative_l2_logreg.joblib")
    if artifact is None:
        return {
            "available": False,
            "status": "model_unavailable",
            "model_id": "preop_l2_logreg_synthetic_v1",
            "data_source": "synthetic",
            "clinical_use": False,
            "synthetic_score": None,
            "disclosure": "Preoperative ML artifact unavailable (not trained). No clinical probability generated.",
        }

    row = {
        "age": req.age,
        "sex": req.sex,
        "bmi": req.bmi,
        "smoking": req.smoking,
        "diabetes": req.diabetes,
        "cardiac_disease": req.cardiac_disease,
        "ckd": req.ckd,
        "asa_grade": req.asa_grade,
        "albumin_g_dl": req.albumin_g_dl,
        "hb_g_dl": req.hb_g_dl,
        "crp_mg_l": req.crp_mg_l,
        "urgency": req.urgency,
        "location": req.location,
        "radiotherapy": req.radiotherapy,
    }
    df = pd.DataFrame([row])[artifact["feature_cols"]]
    prob = float(artifact["pipeline"].predict_proba(df)[0, 1])

    return {
        "available": True,
        "status": "synthetic_demo_ready",
        "model_id": artifact["model_id"],
        "data_source": "synthetic",
        "clinical_use": False,
        "synthetic_score": round(prob, 4),
        "label": "Synthetic-data model demonstration output (NOT a clinical patient probability)",
        "evaluation_metrics": artifact["metrics"],
    }


def predict_postoperative_demo(req: PostopMLRequest) -> dict[str, Any]:
    artifact = _load_artifact("postoperative_l2_logreg.joblib")
    if artifact is None:
        return {
            "available": False,
            "status": "model_unavailable",
            "model_id": "postop_l2_logreg_synthetic_v1",
            "data_source": "synthetic",
            "clinical_use": False,
            "synthetic_score": None,
            "disclosure": "Postoperative ML artifact unavailable (not trained). No clinical probability generated.",
        }

    derived = compute_derived_indices(
        neutrophils=req.neutrophils_10e9_l,
        lymphocytes=req.lymphocytes_10e9_l,
        monocytes=req.monocytes_10e9_l,
        platelets=req.platelets_10e9_l,
    )

    row = {
        "age": req.age,
        "sex": req.sex,
        "bmi": req.bmi,
        "smoking": req.smoking,
        "diabetes": req.diabetes,
        "cardiac_disease": req.cardiac_disease,
        "ckd": req.ckd,
        "asa_grade": req.asa_grade,
        "urgency": req.urgency,
        "actual_location": req.actual_location,
        "duration_min": req.duration_min,
        "intraop_complications": req.intraop_complications,
        "transfusion_gt_2": req.transfusion_gt_2,
        "pod": req.pod,
        "crp_mg_l": req.crp_mg_l,
        "wbc_10e9_l": req.wbc_10e9_l,
        "neutrophils_10e9_l": req.neutrophils_10e9_l,
        "lymphocytes_10e9_l": req.lymphocytes_10e9_l,
        "monocytes_10e9_l": req.monocytes_10e9_l,
        "platelets_10e9_l": req.platelets_10e9_l,
        "siri": derived["SIRI"]["value"],
        "plr": derived["PLR"]["value"],
        "nlr": derived["NLR"]["value"],
        "pct_ng_ml": req.pct_ng_ml,
        "lactate_mmol_l": req.lactate_mmol_l,
        "creatinine_mg_dl": req.creatinine_mg_dl,
        "albumin_g_dl": req.albumin_g_dl,
    }
    df = pd.DataFrame([row])[artifact["feature_cols"]]
    prob = float(artifact["pipeline"].predict_proba(df)[0, 1])

    return {
        "available": True,
        "status": "synthetic_demo_ready",
        "model_id": artifact["model_id"],
        "data_source": "synthetic",
        "clinical_use": False,
        "synthetic_score": round(prob, 4),
        "derived_indices": derived,
        "label": "Synthetic-data model demonstration output (NOT a clinical patient probability)",
        "evaluation_metrics": artifact["metrics"],
    }
