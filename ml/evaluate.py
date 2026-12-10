"""Evaluation utilities for AnastoSense synthetic-data ML models."""
from __future__ import annotations

from typing import Any
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)


def evaluate_binary_classifier(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Compute synthetic-data evaluation metrics and curve coordinates."""
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = [int(x) for x in cm.ravel()]

    sensitivity = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
    specificity = round(tn / (tn + fp), 4) if (tn + fp) > 0 else 0.0

    auroc = round(float(roc_auc_score(y_true, y_prob)), 4)
    pr_auc = round(float(average_precision_score(y_true, y_prob)), 4)
    brier = round(float(brier_score_loss(y_true, y_prob)), 4)

    fpr, tpr, _ = roc_curve(y_true, y_prob)
    prec, rec, _ = precision_recall_curve(y_true, y_prob)
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=8, strategy="uniform")

    return {
        "evaluation_scope": "synthetic_data_evaluation_only",
        "clinical_performance_claim": False,
        "test_samples": int(len(y_true)),
        "positive_events": int(np.sum(y_true)),
        "threshold": threshold,
        "auroc": auroc,
        "pr_auc": pr_auc,
        "brier_score": brier,
        "sensitivity": sensitivity,
        "specificity": specificity,
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "roc_curve": {
            "fpr": [round(float(x), 4) for x in fpr[::max(1, len(fpr) // 25)]],
            "tpr": [round(float(x), 4) for x in tpr[::max(1, len(tpr) // 25)]],
        },
        "pr_curve": {
            "recall": [round(float(x), 4) for x in rec[::max(1, len(rec) // 25)]],
            "precision": [round(float(x), 4) for x in prec[::max(1, len(prec) // 25)]],
        },
        "calibration_plot": {
            "mean_predicted_probability": [round(float(x), 4) for x in prob_pred],
            "fraction_of_positives": [round(float(x), 4) for x in prob_true],
        },
    }
