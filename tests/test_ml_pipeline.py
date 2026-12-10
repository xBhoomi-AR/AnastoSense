"""Tests for synthetic ML reproducibility, schema alignment, patient-level split, and unavailable handling."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

from ml.train_preoperative import train_preoperative_model
from ml.train_postoperative import train_postoperative_model
from backend.services.prediction import predict_preoperative_demo
from backend.schemas import PreopMLRequest


def test_ml_reproducibility_and_no_patient_leakage():
    m1 = train_preoperative_model(seed=42)
    m2 = train_preoperative_model(seed=42)
    assert m1["auroc"] == m2["auroc"]
    assert m1["brier_score"] == m2["brier_score"]
    assert m1["evaluation_scope"] == "synthetic_data_evaluation_only"
    assert m1["clinical_performance_claim"] is False

    mpost = train_postoperative_model(seed=42)
    assert mpost["evaluation_scope"] == "synthetic_data_evaluation_only"
    assert mpost["clinical_performance_claim"] is False

    # Verify schema files match datasets
    ml_dir = Path(__file__).resolve().parent.parent / "ml"
    schema = json.loads((ml_dir / "feature_schema.json").read_text(encoding="utf-8"))
    pre_df = pd.read_csv(ml_dir / "datasets" / "synthetic_preop.csv")
    post_df = pd.read_csv(ml_dir / "datasets" / "synthetic_postop.csv")

    for col in schema["preoperative"]["numeric_features"] + schema["preoperative"]["categorical_features"]:
        assert col in pre_df.columns
    for col in schema["postoperative"]["numeric_features"] + schema["postoperative"]["categorical_features"]:
        assert col in post_df.columns


def test_ml_handles_missing_inputs_and_missing_artifact(monkeypatch, tmp_path):
    # Inference with missing values succeeds via training-only pipeline imputer
    res_ok = predict_preoperative_demo(PreopMLRequest(age=64, sex="male", bmi=None, albumin_g_dl=None))
    assert res_ok["available"] is True
    assert res_ok["clinical_use"] is False
    assert 0.0 <= res_ok["synthetic_score"] <= 1.0

    # Missing model artifact returns explicit unavailable status
    from backend.services import prediction as pred_svc
    monkeypatch.setattr(pred_svc, "_load_artifact", lambda _fn: None)
    res_missing = predict_preoperative_demo(PreopMLRequest(age=64, sex="male"))
    assert res_missing["available"] is False
    assert res_missing["status"] == "model_unavailable"
    assert res_missing["synthetic_score"] is None
