# PREOP_MODEL_COMPARISON.md — Five-Model Preoperative Benchmark (Synthetic Data)

> **Scope:** All models were trained and tuned inside `StratifiedGroupKFold` (`k=5`, grouped by `patient_id`) on the `n=900` training split and evaluated **once** on the untouched `n=300` test cohort (`64` positive events, `21.33%`). Synthetic-data performance only; not clinical performance.

---

## 1. Full Quantitative Comparison (Untouched Test Cohort, `n = 300`, Threshold `= 0.50`)

| Model | Calibration | CV AUROC (Mean ± SD) | Test AUROC | Test PR-AUC | Sens | Spec | Prec | NPV | F1 | Bal Acc | Brier | ECE (10-bin) | Slope / Intercept | Confusion Matrix (TN / FP / FN / TP) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| L2 LogReg (Baseline) | Uncalibrated | 0.6885 ± 0.0610 | **0.6991** | 0.3677 | 0.0781 | 0.9703 | 0.4167 | 0.7951 | 0.1316 | 0.5242 | 0.1558 | 0.0273 | 0.8839 / -0.1460 | 229 / 7 / 59 / 5 |
| L2 LogReg (Baseline) | Platt (5-fold) | 0.6900 ± 0.0602 | **0.6994** | **0.3692** | 0.0469 | 0.9831 | **0.4286** | 0.7918 | 0.0845 | 0.5150 | **0.1553** | **0.0251** | 1.1197 / 0.1270 | 232 / 4 / 61 / 3 |
| Class-Balanced LogReg (`alpha=25.0`) | Uncalibrated | 0.6913 ± 0.0612 | 0.6973 | 0.3574 | **0.6406** | 0.6568 | 0.3361 | **0.8708** | **0.4409** | **0.6487** | 0.2197 | 0.2516 | 1.0709 / -1.2720 | 155 / 81 / 23 / 41 |
| **Class-Balanced LogReg (`alpha=25.0`)** | **Platt (5-fold)** | **0.6917 ± 0.0623** | 0.6972 | 0.3560 | 0.0312 | 0.9831 | 0.3333 | 0.7891 | 0.0571 | 0.5072 | 0.1560 | 0.0278 | 1.1092 / 0.1096 | 232 / 4 / 62 / 2 |
| Random Forest | Uncalibrated | 0.6826 ± 0.0530 | 0.6692 | 0.3329 | 0.5156 | 0.7203 | 0.3333 | 0.8458 | 0.4049 | 0.6180 | 0.2202 | 0.2477 | 1.2999 / -1.1832 | 170 / 66 / 31 / 33 |
| Random Forest | Platt (5-fold) | 0.6881 ± 0.0514 | 0.6767 | 0.3417 | 0.0312 | **0.9873** | 0.4000 | 0.7898 | 0.0580 | 0.5093 | 0.1582 | 0.0389 | 1.0521 / 0.0396 | 233 / 3 / 62 / 2 |
| XGBoost | Uncalibrated | 0.6697 ± 0.0463 | 0.6694 | 0.3497 | 0.0312 | 0.9831 | 0.3333 | 0.7891 | 0.0571 | 0.5072 | 0.1583 | 0.0220 | 0.8642 / -0.1658 | 232 / 4 / 62 / 2 |
| XGBoost | Platt (5-fold) | 0.6680 ± 0.0430 | 0.6800 | 0.3536 | 0.0156 | 0.9831 | 0.2000 | 0.7864 | 0.0290 | 0.4993 | 0.1574 | 0.0388 | 1.1596 / 0.1608 | 232 / 4 / 63 / 1 |
| CatBoost | Uncalibrated | 0.6728 ± 0.0630 | 0.6721 | 0.3434 | 0.5312 | 0.6610 | 0.2982 | 0.8387 | 0.3820 | 0.5961 | 0.2177 | 0.2400 | 1.0307 / -1.1932 | 156 / 80 / 30 / 34 |
| CatBoost | Platt (5-fold) | 0.6787 ± 0.0676 | 0.6956 | 0.3617 | 0.0312 | **0.9873** | 0.4000 | 0.7898 | 0.0580 | 0.5093 | 0.1563 | 0.0428 | 1.1727 / 0.1826 | 233 / 3 / 62 / 2 |

Machine-readable table: [model_comparison.csv](model_comparison.csv).

---

## 2. Isotonic Calibration Comparison (Untouched Test Cohort)
- `logreg_baseline` (Isotonic): `Brier = 0.1559`, `ECE = 0.0203`, `Slope = 0.8420`, `Intercept = -0.1994`
- `logreg_balanced` (Isotonic): `Brier = 0.1577`, `ECE = 0.0325`, `Slope = 0.7834`, `Intercept = -0.2848`
- `random_forest` (Isotonic): `Brier = 0.1602`, `ECE = 0.0183`, `Slope = 0.3179`, `Intercept = -0.8493`
- `xgboost` (Isotonic): `Brier = 0.1575`, `ECE = 0.0324`, `Slope = 0.4125`, `Intercept = -0.7373`
- `catboost` (Isotonic): `Brier = 0.1600`, `ECE = 0.0332`, `Slope = 0.7067`, `Intercept = -0.3660`

**Takeaway:** 5-fold Platt (sigmoid) scaling outperformed isotonic calibration on Brier score and calibration slope stability on `n=900` (isotonic overfits step functions on moderate sample sizes, flattening calibration slopes down to `0.32–0.78`).

---

## 3. Learning Curves (`N = 1,200`, `5,000`, `10,000` Unmodified Generator)
| Model | `N=1,200` CV AUROC (±SD) | `N=5,000` CV AUROC (±SD) | `N=10,000` CV AUROC (±SD) | `N=10,000` Test AUROC | `N=10,000` CV PR-AUC | `N=10,000` CV Brier |
|---|---:|---:|---:|---:|---:|---:|
| L2 LogReg (Baseline) | 0.6885 ± 0.0610 | **0.7180 ± 0.0112** | **0.7112 ± 0.0244** | 0.7069 | **0.4371** | **0.1548** |
| Class-Balanced LogReg | **0.6919 ± 0.0618** | 0.7175 ± 0.0103 | 0.7110 ± 0.0240 | **0.7071** | **0.4371** | 0.2153 (uncal) |
| Random Forest | 0.6898 ± 0.0673 | 0.6909 ± 0.0092 | 0.6800 ± 0.0295 | 0.6868 | 0.3964 | 0.2263 (uncal) |
| XGBoost | 0.6792 ± 0.0485 | 0.7015 ± 0.0114 | 0.6985 ± 0.0253 | 0.6962 | 0.4160 | 0.1582 |
| CatBoost | 0.6892 ± 0.0707 | 0.7045 ± 0.0037 | 0.6991 ± 0.0275 | 0.7014 | 0.4152 | 0.2210 (uncal) |

---

## 4. Negative / Unsuccessful Experiments Reported Honestly
1. **Non-linear tree models (`RF`, `XGBoost`, `CatBoost`) did NOT beat linear models:** Even with 5,000 and 10,000 cases, axis-aligned trees trailed Logistic Regression by `~0.01–0.03` AUROC because the true preoperative log-odds function is additive linear.
2. **CatBoost `auto_class_weights=None` grid warning:** Passing Python `None` to CatBoost's `auto_class_weights` raised `CatBoostError: Can't parse parameter "auto_class_weights" with value: null` on the 64 `None` grid candidates, while all `"Balanced"` candidates completed cleanly.
3. **Class-weighting without recalibration hurts probability quality:** Using `class_weight="balanced"` alone inflated predicted probabilities (`Brier = 0.2197`, `ECE = 0.2516`, `intercept = -1.2720`). Platt scaling corrected calibration (`Brier = 0.1560`, `ECE = 0.0278`), confirming that class-weighting should not be conflated with calibrated probability estimation.
