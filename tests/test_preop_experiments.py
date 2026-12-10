"""Automated tests verifying preoperative ML audit, baseline preservation, experimental artifact, plots, and comparison."""
from __future__ import annotations

import json
from pathlib import Path
import joblib
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
ML_DIR = ROOT_DIR / "ml"


def test_original_baseline_preserved():
    metrics = json.loads((ML_DIR / "models" / "preoperative_metrics.json").read_text(encoding="utf-8"))
    assert metrics["auroc"] == 0.6991
    assert metrics["pr_auc"] == 0.3677
    assert metrics["brier_score"] == 0.1558
    assert metrics["sensitivity"] == 0.0781
    assert metrics["specificity"] == 0.9703
    assert metrics["test_samples"] == 300
    assert metrics["positive_events"] == 64


def test_experimental_v2_artifact_and_backend_compatibility():
    v2_path = ML_DIR / "models" / "preoperative_experimental_v2.joblib"
    assert v2_path.exists()
    art = joblib.load(v2_path)
    assert art["clinical_use"] is False
    assert art["clinical_validation"] is False
    assert art["data_source"] == "synthetic"
    assert len(art["feature_cols"]) == 14

    # Ensure strictly preoperative features (no intraop/postop leakage)
    forbidden = {"duration_min", "intraop_complications", "transfusion_gt_2", "pod", "siri", "plr", "nlr"}
    assert forbidden.isdisjoint(set(art["feature_cols"]))

    # Backend-compatible inference check
    row = {
        "age": 65, "sex": "male", "bmi": 27.5, "smoking": "yes", "diabetes": "no",
        "cardiac_disease": "no", "ckd": "no", "asa_grade": "III",
        "albumin_g_dl": 3.4, "hb_g_dl": 11.2, "crp_mg_l": 18.0,
        "urgency": "elective", "location": "rectal", "radiotherapy": "yes",
    }
    df = pd.DataFrame([row])[art["feature_cols"]]
    prob = float(art["pipeline"].predict_proba(df)[0, 1])
    assert 0.0 <= prob <= 1.0


def test_benchmark_outputs_csv_and_plots_exist():
    bench = json.loads((ML_DIR / "models" / "preop_benchmark_results.json").read_text(encoding="utf-8"))
    assert bench["evaluation_scope"] == "synthetic_data_evaluation_only"
    assert bench["clinical_performance_claim"] is False
    assert set(bench["models"].keys()) == {"logreg_baseline", "logreg_balanced", "random_forest", "xgboost", "catboost"}
    assert set(bench["learning_curves"][next(iter(bench["learning_curves"]))][0].keys()) >= {"n_cases", "cv_auroc_mean", "test_auroc"}

    comp_df = pd.read_csv(ROOT_DIR / "model_comparison.csv")
    assert len(comp_df) == 10  # 5 models x (Uncalibrated, Platt-Calibrated)

    expected_plots = [
        "roc_comparison.png",
        "pr_comparison.png",
        "confusion_matrices.png",
        "calibration_curves.png",
        "threshold_tradeoff.png",
        "learning_curves.png",
        "feature_importance.png",
        "model_comparison_table.png",
    ]
    for fname in expected_plots:
        p = ML_DIR / "plots" / fname
        assert p.exists() and p.stat().st_size > 1024, f"Missing or empty plot: {p}"
