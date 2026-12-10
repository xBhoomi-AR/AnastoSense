# PREOP_ML_AUDIT.md — Preoperative Synthetic Dataset & Baseline Audit

> **Scope & Governance:** Synthetic-data educational research audit only. Zero real patient data. No clinical validation claims. Original baseline files (`ml/train_preoperative.py`, `ml/synthetic_generator.py`, `ml/evaluate.py`, `ml/feature_schema.json`, `ml/datasets/synthetic_preop.csv`, `ml/models/preoperative_l2_logreg.joblib`, `ml/models/preoperative_metrics.json`) were preserved completely unmodified.

---

## 1. Baseline Benchmark Snapshot (`ml/models/preoperative_metrics.json`)
- **Dataset:** `ml/datasets/synthetic_preop.csv` (`N = 1,200` unique synthetic patients)
- **Split:** `GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)` on `patient_id` (`train = 900`, `test = 300`, `patient_overlap = 0`)
- **Test Cohort Class Balance:** `64` positive events (`21.33%`), `236` negative (`78.67%`)
- **Reported Baseline Metrics (at `threshold = 0.50`):**
  - `AUROC = 0.6991` | `PR-AUC = 0.3677` | `Brier score = 0.1558`
  - `Sensitivity = 0.0781` (`7.81%`) | `Specificity = 0.9703` (`97.03%`)
  - `Confusion Matrix`: `TN = 229, FP = 7, FN = 59, TP = 5`

---

## 2. Class Imbalance & Split Integrity Audit
- **Full Cohort (`N = 1,200`):** `261` positives (`21.75%`), `939` negatives (`78.25%`), imbalance ratio `3.60:1` (`negative:positive`).
- **Train Split (`n = 900`):** `197` positives (`21.89%`).
- **Test Split (`n = 300`):** `64` positives (`21.33%`).
- **Split Limitation Found:** `GroupShuffleSplit` groups by `patient_id` without stratification. While prevalence happened to align closely (`21.89%` vs `21.33%`), internal model selection should use `StratifiedGroupKFold` to guarantee balanced positive counts across validation folds.

---

## 3. Missingness Audit
Missingness occurs strictly on 4 continuous variables (categorical features have `0%` missingness):

| Feature | Missing Count | Missing % | Event Rate (Missing) | Event Rate (Present) | Chi² p-value vs Target |
|---|---:|---:|---:|---:|---:|
| `bmi` | 39 | 3.25% | 0.1795 | 0.2188 | 0.6982 |
| `albumin_g_dl` | 92 | 7.67% | 0.2391 | 0.2157 | 0.6952 |
| `hb_g_dl` | 61 | 5.08% | 0.2295 | 0.2169 | 0.9410 |
| `crp_mg_l` | 131 | 10.92% | 0.1908 | 0.2208 | 0.5019 |

All p-values (`0.5019`–`0.9410`) confirm **Missing Completely At Random (MCAR)** as coded in `ml/synthetic_generator.py`.

---

## 4. Feature Distributions, Correlations & Collinearity
### Numeric Features
| Feature | Count | Mean ± SD | Median (IQR) | Skewness | Pearson r (p-value) | Spearman ρ |
|---|---:|---:|---:|---:|---:|---:|
| `age` | 1,200 | 62.71 ± 11.27 | 63.00 (15.00) | -0.082 | +0.0416 (0.1502) | +0.0399 |
| `bmi` | 1,161 | 25.97 ± 4.21 | 25.92 (5.92) | +0.074 | +0.0322 (0.2724) | +0.0181 |
| `albumin_g_dl` | 1,108 | 3.85 ± 0.51 | 3.84 (0.70) | +0.009 | -0.1282 (<0.0001) | -0.1246 |
| `hb_g_dl` | 1,139 | 12.42 ± 1.78 | 12.36 (2.47) | +0.029 | -0.1344 (<0.0001) | -0.1376 |
| `crp_mg_l` | 1,069 | 11.73 ± 9.50 | 8.90 (9.40) | +2.204 | +0.0470 (0.1248) | +0.0191 |

- **Inter-numeric correlations:** All pairwise numeric correlations are negligible (`|r| <= 0.0428`), indicating zero numeric multicollinearity.
- **Categorical collinearity:** `location` vs `radiotherapy` has Cramér's `V = 0.4290` by design in `ml/synthetic_generator.py` (`radiotherapy` probability is `38%` in rectal vs `4%` in colonic).
- **Strongest categorical target associations (Cramér's V):** `location` (`rectal = 28.62%` vs `colonic = 16.16%`), `radiotherapy` (`yes = 36.65%` vs `no = 18.39%`), `ckd` (`V = 0.1072`, `p = 0.0001`), `urgency` (`V = 0.0940`, `p = 0.0007`), `sex` (`V = 0.0730`, `p = 0.0065`), `diabetes` (`V = 0.0576`, `p = 0.0257`).

---

## 5. Data Leakage & Outcome-Generation Ceiling Audit
- **Leakage check:** `synthetic_preop.csv` contains strictly the 14 preoperative features + `patient_id` + `synthetic_al_event`. Zero intraoperative or postoperative columns (`duration_min`, `intraop_complications`, `transfusion_gt_2`, `pod`, `siri`, `plr`, `nlr`, `pct_ng_ml`, `lactate_mmol_l`) exist in the preoperative dataset. Preprocessing (`SimpleImputer`, `StandardScaler`, `OneHotEncoder`) is inside `sklearn.pipeline.Pipeline` fit on training data only.
- **Outcome-generation structure (`ml/synthetic_generator.py`):**
  1. `preop_logit` is a linear additive function of the 14 preoperative inputs (`asa_grade` indicator `III/IV`).
  2. `full_logit = preop_logit + 0.005*(duration_min - 160) + 0.72*(intraop_complications=='yes') + 0.65*(transfusion_gt_2=='yes')`, followed by a Bernoulli draw `rng.binomial(1, sigmoid(full_logit))`.
  3. Because `intraop_complications` (16%), `transfusion_gt_2` (10%), and `duration_min` noise (`sigma = 45 min`) are unobserved preoperatively, they impose a **hard information-theoretic Bayes ceiling**.
- **Estimated Preoperative Bayes Ceiling (`n = 100,000` unmodified generator draws):**
  - `Oracle Preop AUROC = 0.7168` (`Full Oracle incl. intraop = 0.7411`)
  - `Oracle Preop PR-AUC = 0.4253`
  - `Oracle Preop Brier = 0.1524`
  - `Oracle Sensitivity at threshold 0.50 = 13.19%` (`Specificity = 97.39%`), because **95.07%** of true preoperative posterior probabilities lie below `0.50` (`median = 0.1879`, `p90 = 0.4198`).

---

## 6. Root-Cause Diagnosis of Original 7.81% Sensitivity (TASK 10)
1. **Primary Cause — Classification Threshold (`0.50`) vs Cohort Prevalence (`21.75%`):**
   - Baseline L2 Logistic Regression produces well-calibrated probabilities (`train mean = 0.2190`, `median = 0.1795`, `ECE = 0.0273`). Only `5.11%` of training cases exceed `0.50`. Even the Bayes-optimal preoperative oracle achieves only `13.19%` sensitivity at `0.50`.
   - On OOF validation (`n = 900`), lowering the decision threshold on the *exact same* baseline model from `0.50` to `0.25` increases sensitivity from `12.18%` to `54.31%` (`specificity = 73.12%`, `F1 = 0.4341`).
2. **Secondary Cause — Irreducible Preoperative Information Ceiling:**
   - The true preoperative AUROC ceiling is `0.7168`; baseline (`0.6991`) already captures `97.5%` of the theoretically achievable AUROC.
3. **Minor Contributors — Finite Sample Size & L2 Regularization:**
   - Increasing synthetic training size from `1,200` to `5,000–10,000` improves CV AUROC modestly from `0.6885` to `0.7112–0.7180` (closing the remaining finite-sample gap to `0.7168`).
4. **NOT Caused by Model Linearity Limitations:**
   - Because the underlying preoperative log-odds are strictly additive linear, tree ensembles (`Random Forest`, `XGBoost`, `CatBoost`) do not exceed Logistic Regression.
