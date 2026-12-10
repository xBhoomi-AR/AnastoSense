"""Publication-quality matplotlib evaluation visualizations for AnastoSense preoperative ML."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ML_DIR = Path(__file__).resolve().parent
MODELS_DIR = ML_DIR / "models"
PLOTS_DIR = ML_DIR / "plots"

MODEL_ORDER = [
    ("logreg_baseline", "L2 LogReg (Baseline)", "#64748B"),
    ("logreg_balanced", "Class-Balanced LogReg", "#0D9488"),
    ("random_forest", "Random Forest", "#2563EB"),
    ("xgboost", "XGBoost", "#D97706"),
    ("catboost", "CatBoost", "#7C3AED"),
]


def _setup_style() -> None:
    plt.rcParams.update({
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "font.size": 10,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "grid.linestyle": "--",
    })


def generate_all_plots(results_path: Path | None = None) -> list[str]:
    _setup_style()
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    res_file = results_path or (MODELS_DIR / "preop_benchmark_results.json")
    data: dict[str, Any] = json.loads(res_file.read_text(encoding="utf-8"))
    models = data["models"]
    lc = data["learning_curves"]
    generated: list[str] = []

    # 1. ROC Comparison Curves (Untouched Test Cohort)
    fig, ax = plt.subplots(figsize=(7.2, 5.6))
    for key, label, color in MODEL_ORDER:
        tm = models[key]["untouched_test_uncalibrated"]
        roc = tm["roc_curve"]
        ax.plot(roc["fpr"], roc["tpr"], label=f"{label} (AUROC = {tm['auroc']:.4f})", color=color, linewidth=2.1)
    ax.plot([0, 1], [0, 1], "k--", alpha=0.5, label="Random Chance (0.5000)")
    ax.set_xlabel("False Positive Rate (1 - Specificity)")
    ax.set_ylabel("True Positive Rate (Sensitivity)")
    ax.set_title("Preoperative ROC Curves (Untouched Synthetic Test Cohort, n=300)")
    ax.legend(loc="lower right", fontsize=8.5, frameon=True)
    fig.tight_layout()
    p1 = PLOTS_DIR / "roc_comparison.png"
    fig.savefig(p1)
    plt.close(fig)
    generated.append(str(p1))

    # 2. Precision-Recall Comparison Curves
    fig, ax = plt.subplots(figsize=(7.2, 5.6))
    for key, label, color in MODEL_ORDER:
        tm = models[key]["untouched_test_uncalibrated"]
        pr = tm["pr_curve"]
        ax.plot(pr["recall"], pr["precision"], label=f"{label} (PR-AUC = {tm['pr_auc']:.4f})", color=color, linewidth=2.1)
    ax.axhline(64 / 300, color="#0F172A", linestyle=":", linewidth=1.4, label="Cohort Prevalence (0.2133)")
    ax.set_xlabel("Recall (Sensitivity)")
    ax.set_ylabel("Precision (PPV)")
    ax.set_title("Preoperative Precision-Recall Curves (Synthetic Test Cohort, n=300)")
    ax.legend(loc="upper right", fontsize=8.5, frameon=True)
    fig.tight_layout()
    p2 = PLOTS_DIR / "pr_comparison.png"
    fig.savefig(p2)
    plt.close(fig)
    generated.append(str(p2))

    # 3. Confusion Matrices (at threshold 0.50, Uncalibrated)
    fig, axes = plt.subplots(1, 5, figsize=(16.5, 3.6))
    for ax, (key, label, _) in zip(axes, MODEL_ORDER):
        cm = models[key]["untouched_test_uncalibrated"]["confusion_matrix"]
        mat = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
        im = ax.imshow(mat, cmap="Blues", vmin=0, vmax=240)
        ax.set_xticks([0, 1], ["Pred 0", "Pred 1"])
        ax.set_yticks([0, 1], ["True 0", "True 1"])
        ax.set_title(label.replace(" (", "\n("), fontsize=9.5)
        for i in range(2):
            for j in range(2):
                val = mat[i, j]
                txt_col = "white" if val > 120 else "#0F172A"
                ax.text(j, i, f"{val}", ha="center", va="center", color=txt_col, fontsize=11, fontweight="bold")
    fig.suptitle("Confusion Matrices at Threshold = 0.50 (Untouched Synthetic Test Cohort, n=300)", fontweight="bold", y=1.03)
    fig.tight_layout()
    p3 = PLOTS_DIR / "confusion_matrices.png"
    fig.savefig(p3, bbox_inches="tight")
    plt.close(fig)
    generated.append(str(p3))

    # 4. Calibration Curves (Uncalibrated vs Platt-Calibrated on Untouched Test Cohort)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), sharey=True)
    for ax, variant, title_suffix in [
        (ax1, "untouched_test_uncalibrated", "Uncalibrated Models"),
        (ax2, "untouched_test_platt", "Platt-Calibrated Models (5-Fold Sigmoid)"),
    ]:
        ax.plot([0, 1], [0, 1], "k--", alpha=0.55, label="Perfect Calibration")
        for key, label, color in MODEL_ORDER:
            cal = models[key][variant]["calibration"]
            brier = models[key][variant]["brier_score"]
            ece = cal["ece_10bin"]
            ax.plot(
                cal["curve"]["mean_predicted"],
                cal["curve"]["fraction_positive"],
                marker="o",
                linewidth=1.9,
                color=color,
                label=f"{label} (Brier={brier:.3f}, ECE={ece:.3f})",
            )
        ax.set_xlabel("Mean Predicted Probability")
        ax.set_title(title_suffix)
        ax.legend(loc="upper left", fontsize=7.8, frameon=True)
    ax1.set_ylabel("Observed Event Fraction")
    fig.suptitle("Probability Calibration Comparison (Synthetic Test Cohort, n=300)", fontweight="bold")
    fig.tight_layout()
    p4 = PLOTS_DIR / "calibration_curves.png"
    fig.savefig(p4)
    plt.close(fig)
    generated.append(str(p4))

    # 5. Threshold Sensitivity / Trade-off Plots (OOF Validation Data ONLY)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.2))
    # Left: Sens vs Spec across thresholds for Baseline vs Balanced LogReg vs Best Experimental
    for key, label, color in [
        ("logreg_baseline", "L2 LogReg (Baseline)", "#64748B"),
        ("logreg_balanced", "Class-Balanced LogReg", "#0D9488"),
        ("catboost", "CatBoost", "#7C3AED"),
    ]:
        sw = models[key]["threshold_sweep_oof"]
        thrs = [r["threshold"] for r in sw]
        sens = [r["sensitivity"] for r in sw]
        spec = [r["specificity"] for r in sw]
        prec = [r["precision"] for r in sw]
        ax1.plot(thrs, sens, color=color, linewidth=2.0, linestyle="-", label=f"{label} Sensitivity")
        ax1.plot(thrs, spec, color=color, linewidth=1.7, linestyle="--", label=f"{label} Specificity")
        ax2.plot(thrs, prec, color=color, linewidth=2.0, linestyle="-", label=f"{label} Precision")
        ax2.plot(thrs, sens, color=color, linewidth=1.7, linestyle=":", label=f"{label} Recall")
    ax1.axvline(0.50, color="#B91C1C", linestyle=":", linewidth=1.5, label="Default Threshold (0.50)")
    ax2.axvline(0.50, color="#B91C1C", linestyle=":", linewidth=1.5, label="Default Threshold (0.50)")
    ax1.set_xlabel("Classification Threshold")
    ax1.set_ylabel("Score")
    ax1.set_title("Sensitivity vs Specificity (OOF Validation, n=900)")
    ax1.legend(loc="center right", fontsize=7.5)
    ax2.set_xlabel("Classification Threshold")
    ax2.set_ylabel("Score")
    ax2.set_title("Precision vs Recall Trade-Off (OOF Validation, n=900)")
    ax2.legend(loc="upper right", fontsize=7.5)
    fig.suptitle("Threshold Behaviour Analysis on Validation Data (No Clinical Threshold Selected)", fontweight="bold")
    fig.tight_layout()
    p5 = PLOTS_DIR / "threshold_tradeoff.png"
    fig.savefig(p5)
    plt.close(fig)
    generated.append(str(p5))

    # 6. Learning Curves (1,200 vs 5,000 vs 10,000 synthetic cohorts)
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.6))
    ns = [1200, 5000, 10000]
    for key, label, color in MODEL_ORDER:
        pts = lc[key]
        axes[0].plot(ns, [p["cv_auroc_mean"] for p in pts], marker="o", color=color, linewidth=2.0, label=label)
        axes[1].plot(ns, [p["cv_pr_auc_mean"] for p in pts], marker="s", color=color, linewidth=2.0, label=label)
        axes[2].plot(ns, [p["cv_brier_mean"] for p in pts], marker="^", color=color, linewidth=2.0, label=label)
    axes[0].axhline(0.7168, color="#0F172A", linestyle="--", linewidth=1.3, label="Bayes Ceiling (0.7168)")
    axes[0].set_title("5-Fold CV AUROC vs Cohort Size")
    axes[0].set_ylabel("AUROC")
    axes[1].set_title("5-Fold CV PR-AUC vs Cohort Size")
    axes[1].set_ylabel("PR-AUC")
    axes[2].set_title("5-Fold CV Brier Score vs Cohort Size")
    axes[2].set_ylabel("Brier Score (lower better)")
    for ax in axes:
        ax.set_xticks(ns)
        ax.set_xlabel("Synthetic Cohort Size (N)")
        ax.legend(fontsize=7.5)
    fig.suptitle("Preoperative Learning Curves (Unmodified Outcome-Generation Process)", fontweight="bold")
    fig.tight_layout()
    p6 = PLOTS_DIR / "learning_curves.png"
    fig.savefig(p6)
    plt.close(fig)
    generated.append(str(p6))

    # 7. Feature Importance Plots (Permutation Importance on Training Set: LogReg vs Tree)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4))
    for ax, key, title in [
        (ax1, "logreg_baseline", "L2 Logistic Regression — Top Permutation Importance (AUROC drop)"),
        (ax2, data["selected_experimental_key"], f"Selected ({models[data['selected_experimental_key']]['display_name']}) — Importance"),
    ]:
        imp = models[key]["permutation_importance_train"][:10][::-1]
        feats = [r["feature"] for r in imp]
        vals = [r["importance_mean"] for r in imp]
        errs = [r["importance_std"] for r in imp]
        ax.barh(feats, vals, xerr=errs, color="#0D9488", alpha=0.88, capsize=3)
        ax.set_xlabel("Mean AUROC Decrease on Permutation")
        ax.set_title(title, fontsize=10)
    fig.tight_layout()
    p7 = PLOTS_DIR / "feature_importance.png"
    fig.savefig(p7)
    plt.close(fig)
    generated.append(str(p7))

    # 8. Model Comparison Table Graphic
    fig, ax = plt.subplots(figsize=(16.0, 4.4))
    ax.axis("off")
    col_labels = ["Model", "Cal", "CV AUROC (±SD)", "Test AUROC", "PR-AUC", "Sens", "Spec", "Prec", "NPV", "F1", "Bal Acc", "Brier", "ECE"]
    col_widths = [0.20, 0.05, 0.12, 0.07, 0.065, 0.055, 0.055, 0.055, 0.055, 0.055, 0.06, 0.06, 0.06]
    rows_tbl = []
    for key, label, _ in MODEL_ORDER:
        for cal_lbl, t_key, cv_key in [
            ("Uncal", "untouched_test_uncalibrated", "cv_5fold_uncalibrated"),
            ("Platt", "untouched_test_platt", "cv_5fold_platt_calibrated"),
        ]:
            tm = models[key][t_key]
            cvm = models[key][cv_key]
            rows_tbl.append([
                label, cal_lbl,
                f"{cvm['auroc']['mean']:.4f}±{cvm['auroc']['std']:.4f}",
                f"{tm['auroc']:.4f}", f"{tm['pr_auc']:.4f}",
                f"{tm['sensitivity']:.3f}", f"{tm['specificity']:.3f}",
                f"{tm['precision']:.3f}", f"{tm['npv']:.3f}",
                f"{tm['f1_score']:.3f}", f"{tm['balanced_accuracy']:.3f}",
                f"{tm['brier_score']:.4f}", f"{tm['calibration']['ece_10bin']:.4f}",
            ])
    tbl = ax.table(cellText=rows_tbl, colLabels=col_labels, colWidths=col_widths, loc="center", cellLoc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.0)
    tbl.scale(1.0, 1.38)
    for (r, c), cell in tbl.get_celld().items():
        if r == 0:
            cell.set_facecolor("#0F172A")
            cell.set_text_props(color="white", fontweight="bold")
        elif r % 2 == 0:
            cell.set_facecolor("#F8FAFC")
    ax.set_title("Preoperative Synthetic-Data Model Comparison (Untouched Test Cohort, n=300; Threshold=0.50)", fontweight="bold", pad=12)
    fig.tight_layout()
    p8 = PLOTS_DIR / "model_comparison_table.png"
    fig.savefig(p8, bbox_inches="tight")
    plt.close(fig)
    generated.append(str(p8))

    return generated


if __name__ == "__main__":
    paths = generate_all_plots()
    print("Generated plots:", json.dumps(paths, indent=2))
