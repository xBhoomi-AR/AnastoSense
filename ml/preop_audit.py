"""Comprehensive audit of AnastoSense preoperative synthetic dataset, baseline model, and theoretical ceiling.

Preserves all original baseline files untouched.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit


ML_DIR = Path(__file__).resolve().parent
PREOP_CSV = ML_DIR / "datasets" / "synthetic_preop.csv"
BASELINE_MODEL_PATH = ML_DIR / "models" / "preoperative_l2_logreg.joblib"
BASELINE_METRICS_PATH = ML_DIR / "models" / "preoperative_metrics.json"
SCHEMA_PATH = ML_DIR / "feature_schema.json"


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def cramers_v(x: pd.Series, y: pd.Series) -> float:
    confusion = pd.crosstab(x, y)
    chi2 = stats.chi2_contingency(confusion)[0]
    n = confusion.sum().sum()
    phi2 = chi2 / n
    r, k = confusion.shape
    phi2corr = max(0.0, phi2 - ((k - 1) * (r - 1)) / max(1, n - 1))
    rcorr = r - ((r - 1) ** 2) / max(1, n - 1)
    kcorr = k - ((k - 1) ** 2) / max(1, n - 1)
    denom = min(kcorr - 1, rcorr - 1)
    return float(np.sqrt(phi2corr / denom)) if denom > 0 else 0.0


def compute_theoretical_bayes_ceiling(seed: int = 999, n_samples: int = 100_000) -> dict[str, Any]:
    """Estimate theoretical Bayes-optimal preoperative ceiling under the exact unmodified generator."""
    rng = np.random.default_rng(seed)
    age = np.clip(rng.normal(63.0, 11.5, n_samples), 22, 90).round(0)
    sex = rng.choice(["male", "female"], size=n_samples, p=[0.56, 0.44])
    bmi = np.clip(rng.normal(25.8, 4.3, n_samples), 16.5, 44.0).round(2)
    smoking = rng.choice(["yes", "no"], size=n_samples, p=[0.24, 0.76])
    diabetes = rng.choice(["yes", "no"], size=n_samples, p=[0.20, 0.80])
    cardiac_disease = rng.choice(["yes", "no"], size=n_samples, p=[0.18, 0.82])
    ckd = rng.choice(["yes", "no"], size=n_samples, p=[0.10, 0.90])
    asa_grade = rng.choice(["I", "II", "III", "IV"], size=n_samples, p=[0.12, 0.50, 0.32, 0.06])
    urgency = rng.choice(["elective", "emergency"], size=n_samples, p=[0.84, 0.16])
    location = rng.choice(["colonic", "rectal"], size=n_samples, p=[0.54, 0.46])
    radiotherapy = np.where(
        location == "rectal",
        rng.choice(["yes", "no"], size=n_samples, p=[0.38, 0.62]),
        rng.choice(["yes", "no"], size=n_samples, p=[0.04, 0.96]),
    )
    preop_albumin = np.clip(rng.normal(3.85, 0.52, n_samples), 1.9, 5.1).round(2)
    preop_hb = np.clip(rng.normal(12.4, 1.8, n_samples), 7.2, 16.8).round(2)
    preop_crp = np.clip(rng.lognormal(2.1, 0.75, n_samples), 1.0, 140.0).round(1)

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
        rng.normal(165, 45, n_samples)
        + 35 * (location == "rectal")
        + 25 * (urgency == "emergency"),
        60,
        420,
    ).round(0)
    intraop_complications = rng.choice(["yes", "no"], size=n_samples, p=[0.16, 0.84])
    transfusion_gt_2 = rng.choice(["yes", "no"], size=n_samples, p=[0.10, 0.90])

    full_logit = (
        preop_logit
        + 0.005 * (duration_min - 160)
        + 0.72 * (intraop_complications == "yes")
        + 0.65 * (transfusion_gt_2 == "yes")
    )
    y_true = rng.binomial(1, _sigmoid(full_logit))

    # True preoperative posterior expectation E[sigmoid(full_logit) | X_preop] via Monte Carlo over intraop draws
    # Approximate marginalization cleanly using 16 independent intraop samples per patient
    mc_probs = np.zeros(n_samples, dtype=float)
    for _ in range(16):
        d_m = np.clip(rng.normal(165, 45, n_samples) + 35 * (location == "rectal") + 25 * (urgency == "emergency"), 60, 420)
        ic_m = rng.random(n_samples) < 0.16
        tr_m = rng.random(n_samples) < 0.10
        mc_probs += _sigmoid(preop_logit + 0.005 * (d_m - 160) + 0.72 * ic_m + 0.65 * tr_m)
    oracle_preop_prob = mc_probs / 16.0

    oracle_pred_05 = (oracle_preop_prob >= 0.5).astype(int)
    tp = int(np.sum((oracle_pred_05 == 1) & (y_true == 1)))
    fn = int(np.sum((oracle_pred_05 == 0) & (y_true == 1)))
    tn = int(np.sum((oracle_pred_05 == 0) & (y_true == 0)))
    fp = int(np.sum((oracle_pred_05 == 1) & (y_true == 0)))

    return {
        "n_samples": n_samples,
        "prevalence": round(float(y_true.mean()), 4),
        "oracle_preop_auroc": round(float(roc_auc_score(y_true, oracle_preop_prob)), 4),
        "oracle_preop_pr_auc": round(float(average_precision_score(y_true, oracle_preop_prob)), 4),
        "oracle_preop_brier": round(float(brier_score_loss(y_true, oracle_preop_prob)), 4),
        "oracle_sensitivity_at_0_5": round(tp / max(1, tp + fn), 4),
        "oracle_specificity_at_0_5": round(tn / max(1, tn + fp), 4),
        "oracle_prob_quantiles": {
            "p10": round(float(np.quantile(oracle_preop_prob, 0.10)), 4),
            "p25": round(float(np.quantile(oracle_preop_prob, 0.25)), 4),
            "p50": round(float(np.quantile(oracle_preop_prob, 0.50)), 4),
            "p75": round(float(np.quantile(oracle_preop_prob, 0.75)), 4),
            "p90": round(float(np.quantile(oracle_preop_prob, 0.90)), 4),
            "frac_ge_0_5": round(float(np.mean(oracle_preop_prob >= 0.5)), 4),
        },
        "full_oracle_with_intraop_auroc": round(float(roc_auc_score(y_true, _sigmoid(full_logit))), 4),
    }


def run_preop_audit() -> dict[str, Any]:
    df = pd.read_csv(PREOP_CSV)
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["preoperative"]
    baseline_metrics = json.loads(BASELINE_METRICS_PATH.read_text(encoding="utf-8"))
    baseline_artifact = joblib.load(BASELINE_MODEL_PATH)

    num_cols = schema["numeric_features"]
    cat_cols = schema["categorical_features"]
    target_col = schema["target"]

    # Split reproduction
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train_idx, test_idx = next(splitter.split(df, df[target_col], groups=df["patient_id"]))
    train_df = df.iloc[train_idx].copy()
    test_df = df.iloc[test_idx].copy()

    # Missingness audit with p-value vs target
    missingness = {}
    for col in num_cols + cat_cols:
        n_miss = int(df[col].isna().sum())
        if n_miss > 0:
            ct = pd.crosstab(df[col].isna(), df[target_col])
            p_val = float(stats.chi2_contingency(ct)[1])
            missingness[col] = {
                "missing_count": n_miss,
                "missing_pct": round(n_miss / len(df) * 100.0, 2),
                "event_rate_when_missing": round(float(df.loc[df[col].isna(), target_col].mean()), 4),
                "event_rate_when_present": round(float(df.loc[df[col].notna(), target_col].mean()), 4),
                "chi2_p_value_vs_target": round(p_val, 4),
            }

    # Numeric distributions & correlations
    numeric_stats = {}
    for col in num_cols:
        s = df[col].dropna()
        r_pearson, p_pearson = stats.pearsonr(s, df.loc[s.index, target_col])
        r_spearman, p_spearman = stats.spearmanr(s, df.loc[s.index, target_col])
        numeric_stats[col] = {
            "count": int(s.count()),
            "mean": round(float(s.mean()), 3),
            "std": round(float(s.std()), 3),
            "median": round(float(s.median()), 3),
            "iqr": round(float(s.quantile(0.75) - s.quantile(0.25)), 3),
            "skewness": round(float(s.skew()), 3),
            "pearson_r_target": round(float(r_pearson), 4),
            "pearson_p_target": round(float(p_pearson), 4),
            "spearman_rho_target": round(float(r_spearman), 4),
        }

    # Categorical association & collinearity (location vs radiotherapy)
    categorical_stats = {}
    for col in cat_cols:
        ct = pd.crosstab(df[col], df[target_col])
        chi2_p = float(stats.chi2_contingency(ct)[1])
        rates = df.groupby(col)[target_col].agg(["count", "mean"]).to_dict(orient="index")
        categorical_stats[col] = {
            "cramers_v_target": round(cramers_v(df[col], df[target_col]), 4),
            "chi2_p_value": round(chi2_p, 4),
            "levels": {k: {"count": int(v["count"]), "event_rate": round(float(v["mean"]), 4)} for k, v in rates.items()},
        }

    loc_rt_cramers_v = round(cramers_v(df["location"], df["radiotherapy"]), 4)
    num_corr_matrix = df[num_cols].corr().round(4).to_dict()

    # Check baseline predicted probability distribution on TRAIN split
    train_probs = baseline_artifact["pipeline"].predict_proba(train_df[num_cols + cat_cols])[:, 1]
    prob_diag = {
        "train_mean_prob": round(float(np.mean(train_probs)), 4),
        "train_median_prob": round(float(np.median(train_probs)), 4),
        "train_p90_prob": round(float(np.quantile(train_probs, 0.90)), 4),
        "train_max_prob": round(float(np.max(train_probs)), 4),
        "train_pct_ge_0_5": round(float(np.mean(train_probs >= 0.5) * 100.0), 2),
        "train_pct_ge_0_22": round(float(np.mean(train_probs >= 0.22) * 100.0), 2),
    }

    bayes_ceiling = compute_theoretical_bayes_ceiling()

    # Verify zero leakage columns
    forbidden_cols = {"duration_min", "intraop_complications", "transfusion_gt_2", "pod", "siri", "plr", "nlr", "pct_ng_ml", "lactate_mmol_l"}
    leaked_cols = sorted(forbidden_cols.intersection(set(df.columns)))

    audit = {
        "dataset_path": str(PREOP_CSV),
        "n_rows": int(len(df)),
        "unique_patients": int(df["patient_id"].nunique()),
        "positive_events": int(df[target_col].sum()),
        "negative_events": int((df[target_col] == 0).sum()),
        "prevalence": round(float(df[target_col].mean()), 4),
        "imbalance_ratio_neg_to_pos": round(float((df[target_col] == 0).sum() / df[target_col].sum()), 2),
        "original_split": {
            "train_n": int(len(train_df)),
            "train_pos": int(train_df[target_col].sum()),
            "train_prevalence": round(float(train_df[target_col].mean()), 4),
            "test_n": int(len(test_df)),
            "test_pos": int(test_df[target_col].sum()),
            "test_prevalence": round(float(test_df[target_col].mean()), 4),
            "patient_overlap": int(len(set(train_df["patient_id"]).intersection(set(test_df["patient_id"])))),
        },
        "leaked_columns_found": leaked_cols,
        "missingness": missingness,
        "numeric_stats": numeric_stats,
        "numeric_correlation_matrix": num_corr_matrix,
        "categorical_stats": categorical_stats,
        "notable_collinearity": {
            "location_vs_radiotherapy_cramers_v": loc_rt_cramers_v,
            "note": "In synthetic_generator.py, radiotherapy is 38% for rectal vs 4% for colonic, creating structured collinearity.",
        },
        "baseline_metrics": {k: baseline_metrics[k] for k in ["auroc", "pr_auc", "brier_score", "sensitivity", "specificity", "confusion_matrix", "threshold"]},
        "baseline_train_probability_diagnostics": prob_diag,
        "theoretical_bayes_ceiling": bayes_ceiling,
    }
    return audit


if __name__ == "__main__":
    res = run_preop_audit()
    out_path = ML_DIR / "models" / "preop_audit_summary.json"
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({
        "prevalence": res["prevalence"],
        "imbalance_ratio": res["imbalance_ratio_neg_to_pos"],
        "leaked_columns": res["leaked_columns_found"],
        "loc_rt_cramers_v": res["notable_collinearity"]["location_vs_radiotherapy_cramers_v"],
        "baseline_train_prob": res["baseline_train_probability_diagnostics"],
        "bayes_ceiling": res["theoretical_bayes_ceiling"],
    }, indent=2))
