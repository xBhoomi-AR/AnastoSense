"""Reproducible preoperative ML benchmark: stratified patient-level CV, tuning, calibration, thresholds, learning curves.

Strictly preserves original baseline files:
- ml/train_preoperative.py
- ml/synthetic_generator.py
- ml/evaluate.py
- ml/feature_schema.json
- ml/datasets/synthetic_preop.csv
- ml/models/preoperative_l2_logreg.joblib
- ml/models/preoperative_metrics.json
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
    precision_recall_curve,
)
from sklearn.model_selection import GridSearchCV, GroupShuffleSplit, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from xgboost import XGBClassifier
from catboost import CatBoostClassifier


ML_DIR = Path(__file__).resolve().parent
DATASETS_DIR = ML_DIR / "datasets"
PREOP_CSV = DATASETS_DIR / "synthetic_preop.csv"
MODELS_DIR = ML_DIR / "models"
ROOT_DIR = ML_DIR.parent
SCHEMA_PATH = ML_DIR / "feature_schema.json"


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def _inject_missing(arr: np.ndarray, rate: float, rng: np.random.Generator) -> np.ndarray:
    out = arr.astype(float, copy=True)
    mask = rng.random(len(out)) < rate
    out[mask] = np.nan
    return out


def generate_unmodified_preop_cohort(seed: int, n_patients: int) -> pd.DataFrame:
    """Generate a synthetic preoperative cohort using the EXACT unmodified outcome-generation logic of ml/synthetic_generator.py."""
    rng = np.random.default_rng(seed)
    patient_ids = [f"SYN-{seed}-{i:05d}" for i in range(1, n_patients + 1)]
    age = np.clip(rng.normal(63.0, 11.5, n_patients), 22, 90).round(0)
    sex = rng.choice(["male", "female"], size=n_patients, p=[0.56, 0.44])
    bmi = np.clip(rng.normal(25.8, 4.3, n_patients), 16.5, 44.0).round(2)
    smoking = rng.choice(["yes", "no"], size=n_patients, p=[0.24, 0.76])
    diabetes = rng.choice(["yes", "no"], size=n_patients, p=[0.20, 0.80])
    cardiac_disease = rng.choice(["yes", "no"], size=n_patients, p=[0.18, 0.82])
    ckd = rng.choice(["yes", "no"], size=n_patients, p=[0.10, 0.90])
    asa_grade = rng.choice(["I", "II", "III", "IV"], size=n_patients, p=[0.12, 0.50, 0.32, 0.06])
    urgency = rng.choice(["elective", "emergency"], size=n_patients, p=[0.84, 0.16])
    location = rng.choice(["colonic", "rectal"], size=n_patients, p=[0.54, 0.46])
    radiotherapy = np.where(
        location == "rectal",
        rng.choice(["yes", "no"], size=n_patients, p=[0.38, 0.62]),
        rng.choice(["yes", "no"], size=n_patients, p=[0.04, 0.96]),
    )
    preop_albumin = np.clip(rng.normal(3.85, 0.52, n_patients), 1.9, 5.1).round(2)
    preop_hb = np.clip(rng.normal(12.4, 1.8, n_patients), 7.2, 16.8).round(2)
    preop_crp = np.clip(rng.lognormal(2.1, 0.75, n_patients), 1.0, 140.0).round(1)

    preop_logit = (
        -3.1
        + 0.018 * (age - 60)
        + 0.42 * (sex == "male")
        + 0.045 * (bmi - 25)
        + 0.48 * (smoking == "yes")
        + 0.38 * (diabetes == "yes")
        + 0.40 * (cardiac_disease == "yes")
        + 0.35 * (ckd == "yes")
        + 0.45 * np.isin(asa_grade, ["III", "IV"])
        - 0.68 * (preop_albumin - 3.8)
        - 0.12 * (preop_hb - 12.5)
        + 0.008 * preop_crp
        + 0.55 * (urgency == "emergency")
        + 0.62 * (location == "rectal")
        + 0.42 * (radiotherapy == "yes")
    )

    duration_min = np.clip(
        rng.normal(165, 45, n_patients)
        + 35 * (location == "rectal")
        + 25 * (urgency == "emergency"),
        60,
        420,
    ).round(0)
    intraop_complications = rng.choice(["yes", "no"], size=n_patients, p=[0.16, 0.84])
    transfusion_gt_2 = rng.choice(["yes", "no"], size=n_patients, p=[0.10, 0.90])

    full_logit = (
        preop_logit
        + 0.005 * (duration_min - 160)
        + 0.72 * (intraop_complications == "yes")
        + 0.65 * (transfusion_gt_2 == "yes")
    )
    synthetic_al_event = rng.binomial(1, _sigmoid(full_logit))

    return pd.DataFrame(
        {
            "patient_id": patient_ids,
            "age": age,
            "sex": sex,
            "bmi": _inject_missing(bmi, 0.04, rng),
            "smoking": smoking,
            "diabetes": diabetes,
            "cardiac_disease": cardiac_disease,
            "ckd": ckd,
            "asa_grade": asa_grade,
            "albumin_g_dl": _inject_missing(preop_albumin, 0.08, rng),
            "hb_g_dl": _inject_missing(preop_hb, 0.05, rng),
            "crp_mg_l": _inject_missing(preop_crp, 0.12, rng),
            "urgency": urgency,
            "location": location,
            "radiotherapy": radiotherapy,
            "synthetic_al_event": synthetic_al_event,
        }
    )


def build_preprocessor(numeric_cols: list[str], categorical_cols: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]),
                numeric_cols,
            ),
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                categorical_cols,
            ),
        ]
    )


def compute_calibration_stats(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> dict[str, Any]:
    """Compute ECE (10-bin), calibration slope, intercept, and curve coordinates."""
    probs = np.clip(y_prob, 1e-6, 1.0 - 1e-6)
    logits = np.log(probs / (1.0 - probs)).reshape(-1, 1)

    # Logistic recalibration slope & intercept (Cox 1958)
    cal_lr = LogisticRegression(alpha=1e-6, max_iter=1000)
    cal_lr.fit(logits, y_true)
    slope = float(cal_lr.coef_[0, 0])
    intercept = float(cal_lr.intercept_[0])

    # Expected Calibration Error (ECE)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        if i == n_bins - 1:
            mask = (probs >= bins[i]) & (probs <= bins[i + 1])
        else:
            mask = (probs >= bins[i]) & (probs < bins[i + 1])
        if np.any(mask):
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(probs[mask]))
            ece += (np.sum(mask) / n) * abs(acc - conf)

    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=8, strategy="quantile")
    return {
        "ece_10bin": round(float(ece), 4),
        "calibration_slope": round(slope, 4),
        "calibration_intercept": round(intercept, 4),
        "curve": {
            "mean_predicted": [round(float(x), 4) for x in prob_pred],
            "fraction_positive": [round(float(x), 4) for x in prob_true],
        },
    }


def compute_full_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    """Compute all metrics required by TASK 8."""
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = [int(x) for x in cm.ravel()]

    sens = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    npv = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    f1 = (2 * prec * sens) / (prec + sens) if (prec + sens) > 0 else 0.0
    bal_acc = 0.5 * (sens + spec)

    cal = compute_calibration_stats(y_true, y_prob)
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    prec_c, rec_c, _ = precision_recall_curve(y_true, y_prob)

    return {
        "auroc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "sensitivity": round(float(sens), 4),
        "specificity": round(float(spec), 4),
        "precision": round(float(prec), 4),
        "npv": round(float(npv), 4),
        "f1_score": round(float(f1), 4),
        "balanced_accuracy": round(float(bal_acc), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "calibration": cal,
        "roc_curve": {"fpr": [round(float(x), 4) for x in fpr], "tpr": [round(float(x), 4) for x in tpr]},
        "pr_curve": {"recall": [round(float(x), 4) for x in rec_c], "precision": [round(float(x), 4) for x in prec_c]},
    }


def get_model_specs(numeric_cols: list[str], categorical_cols: list[str], seed: int = 42) -> list[dict[str, Any]]:
    """Define the 5 models and reproducible hyperparameter search spaces."""
    return [
        {
            "key": "logreg_baseline",
            "display_name": "L2 Logistic Regression (Baseline)",
            "factory": lambda: Pipeline([
                ("preprocess", build_preprocessor(numeric_cols, categorical_cols)),
                ("clf", LogisticRegression(max_iter=1000, random_state=seed)),
            ]),
            "param_grid": None,
        },
        {
            "key": "logreg_balanced",
            "display_name": "Class-Balanced Logistic Regression",
            "factory": lambda: Pipeline([
                ("preprocess", build_preprocessor(numeric_cols, categorical_cols)),
                ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=seed)),
            ]),
            "param_grid": {"clf__alpha": [0.5, 1.0, 2.0, 5.0, 10.0, 25.0, 50.0]},
        },
        {
            "key": "random_forest",
            "display_name": "Random Forest",
            "factory": lambda: Pipeline([
                ("preprocess", build_preprocessor(numeric_cols, categorical_cols)),
                ("clf", RandomForestClassifier(random_state=seed, n_jobs=1)),
            ]),
            "param_grid": {
                "clf__n_estimators": [200, 400],
                "clf__max_depth": [4, 6, 8],
                "clf__min_samples_leaf": [5, 12, 20],
                "clf__class_weight": [None, "balanced"],
            },
        },
        {
            "key": "xgboost",
            "display_name": "XGBoost",
            "factory": lambda: Pipeline([
                ("preprocess", build_preprocessor(numeric_cols, categorical_cols)),
                ("clf", XGBClassifier(random_state=seed, eval_metric="logloss", n_jobs=1)),
            ]),
            "param_grid": {
                "clf__n_estimators": [100, 200],
                "clf__max_depth": [2, 3],
                "clf__learning_rate": [0.03, 0.06],
                "clf__subsample": [0.85],
                "clf__reg_lambda": [1.0, 5.0],
                "clf__scale_pos_weight": [1.0, 3.6],
            },
        },
        {
            "key": "catboost",
            "display_name": "CatBoost",
            "factory": lambda: Pipeline([
                ("preprocess", build_preprocessor(numeric_cols, categorical_cols)),
                ("clf", CatBoostClassifier(random_seed=seed, verbose=0, thread_count=1)),
            ]),
            "param_grid": {
                "clf__iterations": [150, 300],
                "clf__depth": [3, 4],
                "clf__learning_rate": [0.03, 0.06],
                "clf__l2_leaf_reg": [3.0, 8.0],
                "clf__auto_class_weights": [None, "Balanced"],
            },
        },
    ]


def evaluate_threshold_sweep(y_true: np.ndarray, y_prob: np.ndarray) -> list[dict[str, float]]:
    """Sweep thresholds strictly on OOF validation data (never the final test cohort)."""
    rows = []
    for thr in np.round(np.arange(0.05, 0.951, 0.025), 3):
        y_pred = (y_prob >= thr).astype(int)
        cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
        tn, fp, fn, tp = [int(x) for x in cm.ravel()]
        sens = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        npv = tn / (tn + fn) if (tn + fn) > 0 else 0.0
        f1 = (2 * prec * sens) / (prec + sens) if (prec + sens) > 0 else 0.0
        bal_acc = 0.5 * (sens + spec)
        rows.append({
            "threshold": float(thr),
            "sensitivity": round(float(sens), 4),
            "specificity": round(float(spec), 4),
            "precision": round(float(prec), 4),
            "npv": round(float(npv), 4),
            "f1_score": round(float(f1), 4),
            "balanced_accuracy": round(float(bal_acc), 4),
        })
    return rows


def run_all_experiments(seed: int = 42) -> dict[str, Any]:
    t0 = time.time()
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["preoperative"]
    num_cols = schema["numeric_features"]
    cat_cols = schema["categorical_features"]
    feature_cols = num_cols + cat_cols
    target_col = schema["target"]

    df = pd.read_csv(PREOP_CSV)

    # Exact untouched test split from original baseline for apples-to-apples comparison
    outer_split = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
    train_idx, test_idx = next(outer_split.split(df, df[target_col], groups=df["patient_id"]))
    train_df = df.iloc[train_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)
    assert set(train_df["patient_id"]).isdisjoint(set(test_df["patient_id"]))

    X_train = train_df[feature_cols]
    y_train = train_df[target_col].to_numpy()
    groups_train = train_df["patient_id"].to_numpy()
    X_test = test_df[feature_cols]
    y_test = test_df[target_col].to_numpy()

    outer_cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    inner_cv = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=seed)

    specs = get_model_specs(num_cols, cat_cols, seed=seed)
    model_results: dict[str, Any] = {}
    csv_rows: list[dict[str, Any]] = []

    for spec in specs:
        key = spec["key"]
        name = spec["display_name"]
        print(f"[Benchmark] Running nested 5-fold StratifiedGroupKFold CV for {name}...")

        oof_probs_uncal = np.zeros(len(train_df), dtype=float)
        oof_probs_platt = np.zeros(len(train_df), dtype=float)
        oof_probs_iso = np.zeros(len(train_df), dtype=float)
        fold_metrics_uncal: list[dict[str, float]] = []
        fold_metrics_platt: list[dict[str, float]] = []

        for fold_id, (tr_i, val_i) in enumerate(outer_cv.split(X_train, y_train, groups_train)):
            X_tr_f, y_tr_f, g_tr_f = X_train.iloc[tr_i], y_train[tr_i], groups_train[tr_i]
            X_va_f, y_va_f = X_train.iloc[val_i], y_train[val_i]

            base_est = spec["factory"]()
            if spec["param_grid"]:
                gs = GridSearchCV(
                    estimator=base_est,
                    param_grid=spec["param_grid"],
                    scoring="roc_auc",
                    cv=inner_cv,
                    n_jobs=1,
                    refit=True,
                )
                gs.fit(X_tr_f, y_tr_f, groups=g_tr_f)
                best_est = gs.best_estimator_
            else:
                base_est.fit(X_tr_f, y_tr_f)
                best_est = base_est

            p_val = best_est.predict_proba(X_va_f)[:, 1]
            oof_probs_uncal[val_i] = p_val
            m_f = compute_full_metrics(y_va_f, p_val)
            fold_metrics_uncal.append({
                "auroc": m_f["auroc"],
                "pr_auc": m_f["pr_auc"],
                "brier_score": m_f["brier_score"],
                "sensitivity": m_f["sensitivity"],
                "specificity": m_f["specificity"],
                "ece_10bin": m_f["calibration"]["ece_10bin"],
            })

            # Inside-fold calibration comparison (Platt & Isotonic)
            cal_sig = CalibratedClassifierCV(best_est, method="sigmoid", cv=4)
            cal_sig.fit(X_tr_f, y_tr_f)
            p_val_sig = cal_sig.predict_proba(X_va_f)[:, 1]
            oof_probs_platt[val_i] = p_val_sig
            m_sig_f = compute_full_metrics(y_va_f, p_val_sig)
            fold_metrics_platt.append({
                "auroc": m_sig_f["auroc"],
                "pr_auc": m_sig_f["pr_auc"],
                "brier_score": m_sig_f["brier_score"],
                "sensitivity": m_sig_f["sensitivity"],
                "specificity": m_sig_f["specificity"],
                "ece_10bin": m_sig_f["calibration"]["ece_10bin"],
            })

            cal_iso = CalibratedClassifierCV(best_est, method="isotonic", cv=4)
            cal_iso.fit(X_tr_f, y_tr_f)
            oof_probs_iso[val_i] = cal_iso.predict_proba(X_va_f)[:, 1]

        # Summarize nested CV mean +- SD
        def _agg_cv(folds: list[dict[str, float]]) -> dict[str, dict[str, float]]:
            out = {}
            for metric_name in folds[0]:
                vals = [f[metric_name] for f in folds]
                out[metric_name] = {
                    "mean": round(float(np.mean(vals)), 4),
                    "std": round(float(np.std(vals, ddof=1)), 4),
                }
            return out

        cv_summary_uncal = _agg_cv(fold_metrics_uncal)
        cv_summary_platt = _agg_cv(fold_metrics_platt)

        # Fit tuned estimator on full 900-case training cohort -> evaluate ONCE on untouched 300-case test cohort
        full_est = spec["factory"]()
        best_params: dict[str, Any] = {}
        if spec["param_grid"]:
            gs_full = GridSearchCV(
                estimator=full_est,
                param_grid=spec["param_grid"],
                scoring="roc_auc",
                cv=outer_cv,
                n_jobs=1,
                refit=True,
            )
            gs_full.fit(X_train, y_train, groups=groups_train)
            fitted_uncal = gs_full.best_estimator_
            best_params = gs_full.best_params_
        else:
            full_est.fit(X_train, y_train)
            fitted_uncal = full_est

        fitted_platt = CalibratedClassifierCV(fitted_uncal, method="sigmoid", cv=5)
        fitted_platt.fit(X_train, y_train)

        fitted_iso = CalibratedClassifierCV(fitted_uncal, method="isotonic", cv=5)
        fitted_iso.fit(X_train, y_train)

        test_probs_uncal = fitted_uncal.predict_proba(X_test)[:, 1]
        test_probs_platt = fitted_platt.predict_proba(X_test)[:, 1]
        test_probs_iso = fitted_iso.predict_proba(X_test)[:, 1]

        test_metrics_uncal = compute_full_metrics(y_test, test_probs_uncal)
        test_metrics_platt = compute_full_metrics(y_test, test_probs_platt)
        test_metrics_iso = compute_full_metrics(y_test, test_probs_iso)

        oof_metrics_uncal = compute_full_metrics(y_train, oof_probs_uncal)
        oof_metrics_platt = compute_full_metrics(y_train, oof_probs_platt)
        oof_metrics_iso = compute_full_metrics(y_train, oof_probs_iso)

        # Permutation importance on OOF-fit estimator evaluated on training/validation fold or test?
        # Compute permutation importance strictly on the training set (or inside CV) to avoid test leakage!
        perm = permutation_importance(fitted_uncal, X_train, y_train, n_repeats=15, random_state=seed, scoring="roc_auc")
        feat_imp = sorted(
            [
                {"feature": col, "importance_mean": round(float(perm.importances_mean[i]), 5), "importance_std": round(float(perm.importances_std[i]), 5)}
                for i, col in enumerate(feature_cols)
            ],
            key=lambda x: abs(x["importance_mean"]),
            reverse=True,
        )

        threshold_sweep_oof = evaluate_threshold_sweep(y_train, oof_probs_uncal)

        model_results[key] = {
            "key": key,
            "display_name": name,
            "best_params": best_params,
            "cv_5fold_uncalibrated": cv_summary_uncal,
            "cv_5fold_platt_calibrated": cv_summary_platt,
            "oof_validation_uncalibrated": oof_metrics_uncal,
            "oof_validation_platt": oof_metrics_platt,
            "oof_validation_isotonic": oof_metrics_iso,
            "untouched_test_uncalibrated": test_metrics_uncal,
            "untouched_test_platt": test_metrics_platt,
            "untouched_test_isotonic": test_metrics_iso,
            "threshold_sweep_oof": threshold_sweep_oof,
            "permutation_importance_train": feat_imp,
            "_fitted_uncal": fitted_uncal,
            "_fitted_platt": fitted_platt,
        }

        for variant_label, tm, cvm in [
            ("Uncalibrated", test_metrics_uncal, cv_summary_uncal),
            ("Platt-Calibrated", test_metrics_platt, cv_summary_platt),
        ]:
            cm = tm["confusion_matrix"]
            csv_rows.append({
                "model_key": key,
                "model_name": name,
                "calibration_variant": variant_label,
                "cv_auroc_mean": cvm["auroc"]["mean"],
                "cv_auroc_std": cvm["auroc"]["std"],
                "cv_pr_auc_mean": cvm["pr_auc"]["mean"],
                "cv_pr_auc_std": cvm["pr_auc"]["std"],
                "cv_brier_mean": cvm["brier_score"]["mean"],
                "cv_brier_std": cvm["brier_score"]["std"],
                "test_auroc": tm["auroc"],
                "test_pr_auc": tm["pr_auc"],
                "test_sensitivity": tm["sensitivity"],
                "test_specificity": tm["specificity"],
                "test_precision": tm["precision"],
                "test_npv": tm["npv"],
                "test_f1": tm["f1_score"],
                "test_balanced_accuracy": tm["balanced_accuracy"],
                "test_brier_score": tm["brier_score"],
                "test_ece_10bin": tm["calibration"]["ece_10bin"],
                "test_cal_slope": tm["calibration"]["calibration_slope"],
                "test_cal_intercept": tm["calibration"]["calibration_intercept"],
                "tn": cm["tn"],
                "fp": cm["fp"],
                "fn": cm["fn"],
                "tp": cm["tp"],
            })

    # Save model_comparison.csv
    comp_df = pd.DataFrame(csv_rows)
    comp_df.to_csv(ROOT_DIR / "model_comparison.csv", index=False)
    comp_df.to_csv(MODELS_DIR / "model_comparison.csv", index=False)

    # Learning Curves (TASK 6) across 1,200, 5,000, and 10,000 synthetic cases
    print("[Benchmark] Running learning curves across N = 1200, 5000, 10000...")
    learning_curves: dict[str, list[dict[str, Any]]] = {s["key"]: [] for s in specs}
    cohort_defs = [
        (1200, df),
        (5000, generate_unmodified_preop_cohort(seed=1042, n_patients=5000)),
        (10000, generate_unmodified_preop_cohort(seed=2042, n_patients=10000)),
    ]
    for n_cases, cohort_df in cohort_defs:
        sp = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
        tr_i, te_i = next(sp.split(cohort_df, cohort_df[target_col], groups=cohort_df["patient_id"]))
        c_tr, c_te = cohort_df.iloc[tr_i], cohort_df.iloc[te_i]
        Xc_tr, yc_tr = c_tr[feature_cols], c_tr[target_col].to_numpy()
        Xc_te, yc_te = c_te[feature_cols], c_te[target_col].to_numpy()
        gc_tr = c_tr["patient_id"].to_numpy()

        cv_c = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
        for spec in specs:
            k = spec["key"]
            # Use best params found on 1,200 cohort (or baseline) to evaluate true sample-size scaling cleanly
            est = spec["factory"]()
            bp = model_results[k]["best_params"]
            if bp:
                est.set_params(**bp)

            fold_aucs, fold_prs, fold_briers = [], [], []
            for f_tr, f_va in cv_c.split(Xc_tr, yc_tr, gc_tr):
                est_f = spec["factory"]()
                if bp:
                    est_f.set_params(**bp)
                est_f.fit(Xc_tr.iloc[f_tr], yc_tr[f_tr])
                p_va = est_f.predict_proba(Xc_tr.iloc[f_va])[:, 1]
                fold_aucs.append(roc_auc_score(yc_tr[f_va], p_va))
                fold_prs.append(average_precision_score(yc_tr[f_va], p_va))
                fold_briers.append(brier_score_loss(yc_tr[f_va], p_va))

            est.fit(Xc_tr, yc_tr)
            p_te = est.predict_proba(Xc_te)[:, 1]
            learning_curves[k].append({
                "n_cases": n_cases,
                "train_n": int(len(c_tr)),
                "test_n": int(len(c_te)),
                "prevalence": round(float(cohort_df[target_col].mean()), 4),
                "cv_auroc_mean": round(float(np.mean(fold_aucs)), 4),
                "cv_auroc_std": round(float(np.std(fold_aucs, ddof=1)), 4),
                "cv_pr_auc_mean": round(float(np.mean(fold_prs)), 4),
                "cv_brier_mean": round(float(np.mean(fold_briers)), 4),
                "test_auroc": round(float(roc_auc_score(yc_te, p_te)), 4),
                "test_pr_auc": round(float(average_precision_score(yc_te, p_te)), 4),
                "test_brier": round(float(brier_score_loss(yc_te, p_te)), 4),
            })

    # Select best-supported experimental model strictly by CV AUROC + Brier/ECE calibration (never test-set peeking!)
    # Compare Platt-calibrated CV AUROC & CV Brier across the 4 candidate tuned/experimental models
    candidates = ["logreg_balanced", "random_forest", "xgboost", "catboost"]
    best_key = max(
        candidates,
        key=lambda k: (
            model_results[k]["cv_5fold_platt_calibrated"]["auroc"]["mean"],
            -model_results[k]["cv_5fold_platt_calibrated"]["brier_score"]["mean"],
        ),
    )
    # Check if tuned/calibrated candidate beats or matches baseline cleanly; save as separate versioned artifact
    best_entry = model_results[best_key]
    best_pipeline = best_entry["_fitted_platt"]
    best_test_metrics = best_entry["untouched_test_platt"]

    v2_metrics = {
        "evaluation_scope": "synthetic_data_evaluation_only",
        "clinical_performance_claim": False,
        "model_id": "preop_experimental_v2",
        "selected_family": best_entry["display_name"],
        "calibration_method": "sigmoid_platt_5fold",
        "selection_criterion": "Highest 5-fold StratifiedGroupKFold CV AUROC (tie-broken by lowest CV Brier score) inside 900-case training cohort; untouched 300-case test cohort evaluated once.",
        "seed": seed,
        "train_patients": int(len(train_df)),
        "test_patients": int(len(test_df)),
        "positive_events": int(np.sum(y_test)),
        "test_samples": int(len(y_test)),
        "feature_count": len(feature_cols),
        "threshold": 0.5,
        "best_hyperparameters": best_entry["best_params"],
        "cv_5fold": best_entry["cv_5fold_platt_calibrated"],
        **best_test_metrics,
        "label": f"Experimental versioned preoperative model ({best_entry['display_name']} + Platt calibration) — synthetic data only, not clinical performance",
    }

    v2_artifact = {
        "model_id": "preop_experimental_v2",
        "pipeline": best_pipeline,
        "feature_cols": feature_cols,
        "numeric_features": num_cols,
        "categorical_features": cat_cols,
        "metrics": v2_metrics,
        "data_source": "synthetic",
        "clinical_use": False,
        "clinical_validation": False,
    }
    joblib.dump(v2_artifact, MODELS_DIR / "preoperative_experimental_v2.joblib")
    (MODELS_DIR / "preoperative_experimental_v2_metrics.json").write_text(json.dumps(v2_metrics, indent=2), encoding="utf-8")

    # Strip non-JSON-serializable estimators before saving full summary
    serializable_models = {}
    for k, v in model_results.items():
        clean = {kk: vv for kk, vv in v.items() if not kk.startswith("_")}
        serializable_models[k] = clean

    full_summary = {
        "schema_version": "2.0.0",
        "evaluation_scope": "synthetic_data_evaluation_only",
        "clinical_performance_claim": False,
        "seed": seed,
        "selected_experimental_key": best_key,
        "elapsed_seconds": round(time.time() - t0, 2),
        "models": serializable_models,
        "learning_curves": learning_curves,
    }
    (MODELS_DIR / "preop_benchmark_results.json").write_text(json.dumps(full_summary, indent=2), encoding="utf-8")
    return full_summary


if __name__ == "__main__":
    summary = run_all_experiments(seed=42)
    print(f"Benchmark completed in {summary['elapsed_seconds']}s. Selected experimental model: {summary['selected_experimental_key']}")
