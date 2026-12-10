# AnastoSense — Jury Live Demonstration Script (Team EUREKA)

**Duration:** 6–8 minutes | **Mode:** Software-Only Demonstration (Fictional & Synthetic Data Only)

## 1. Clinical Positioning (0:00–1:00)
- **AnastoSense** is an educational and research perioperative clinical decision-support prototype following **Prediction → Prevention → Diagnosis**.
- Governance upfront: *"Research prototype · Not for clinical use"*, zero real patient data, and all physiological simulator packets and ML scores use fictional/synthetic data.

## 2. Overview, Cases & Prediction (`CASE-A`, `CASE-B`, `CASE-C`) (1:00–2:30)
- Start on **Overview (`/`)** showing the active case selector, checklist gauge, simulated Heart Rate / Blood Pressure summary, and Prediction / Prevention / Diagnosis workflow cards.
- Open **Cases (`/cases`)** to search or create a fictional demonstration case (`/cases/new`).
- Step through the 3-stage **Prediction** workflow:
  1. **Preoperative Prediction (`/prediction/preoperative`)** — assess preoperative risk factors and run **Evaluate Preoperative Model** (synthetic-data demonstration separate from checklist).
  2. **Intraoperative Prediction (`/prediction/intraoperative`)** — document intraoperative variables and surgical modifiers.
  3. **Final Risk Summary & Baseline (`/prediction/summary`)** — demonstrate **CASE-C** upgrade-only clinician override preserving raw score with mandatory rationale, then click **Lock Baseline & Continue →**.

## 3. Prevention & Research Library (2:30–4:00)
- Tour **Preoperative Evidence**, **Intraoperative Evidence**, **Postoperative Evidence**, and **Innovation Hub** across `/prevention/*` and open a topic diagram (e.g. *Perfusion Assessment (Indocyanine Green (ICG))* or *Smart Hydrogel*).
- Filter **Research Library (`/research`)** and open `/research/:articleId` to review study populations and verification notes.

## 4. Diagnosis (`/diagnosis/*`) & Scenario Simulator (`/simulator`) (4:00–6:30)
- Tour Diagnosis tabs in order:
  1. **Overview (`/diagnosis`)**: Review General Examination summary, **Modified DULK Score (Provisional Reference, max 4 points)**, Fluid Assessment summary, and integrated **Longitudinal Case Timeline**.
  2. **Symptoms (`/diagnosis/symptoms`)**: Show *Abdominal Pain*, *Abdominal Distension*, and dynamic *Describe Clinical Concern* when *Clinical Concern = Yes* (kept separate from the Modified DULK criterion).
  3. **General Examination (`/diagnosis/examination`)**: Enter Systolic & Diastolic Blood Pressure (`120/80 mmHg`), Heart Rate (`beats/min`), Peripheral Oxygen Saturation (`SpO₂ %`), Respiratory Rate (`breaths/min`), and Body Temperature (`°C`).
  4. **Laboratory (`/diagnosis/laboratory`)**: Review derived `SIRI`, `PLR`, `NLR`, investigational *Drain Fluid Amylase (DFA)*, and conditional *Describe Deranged Laboratory Findings*.
  5. **Imaging (`/diagnosis/imaging`)**: Contrast *Not Performed*, *Pending*, and *Report Available*.
  6. **Fluid Assessment (`/diagnosis/fluid`)**: Step `CASE-F` (`optical_change`) in **Scenario Simulator (`/simulator`)** and switch to `CASE-D` (no-drain pathway) to confirm absent drains disable local channels without false reassurance or fabricated optical-to-amylase conversion.

## 5. Model Analytics & Transparency (6:30–7:30)
- Open **Model Analytics (`/models/*`)** showing stored synthetic-data Preoperative baseline vs experimental benchmark (`AUROC`, `PR-AUC`, calibration curves, permutation importance, learning curves) plus historical postoperative evaluation clearly marked outside the active clinical prediction flow.
