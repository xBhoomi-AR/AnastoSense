# AnastoSense — Perioperative Anastomotic Surveillance CDSS

**Team EUREKA | Software-Only Research & Educational Prototype**

> **Clinical Governance Disclaimer:** AnastoSense is an educational and research software prototype for perioperative clinical decision-support exploration. It is **not** a validated medical device, autonomous diagnostic system, or substitute for professional clinical judgement. All demonstration cases, scenario packets, and machine learning evaluations use fictional or synthetic data (`clinical_use: false`).

## Software Architecture Overview
AnastoSense follows a sequential multi-page workflow across **Prediction → Prevention → Diagnosis**, backed by FastAPI, SQLite, stored synthetic-data machine learning artefacts, and a React 19 + TypeScript + Vite + ECharts web interface:

1. **Overview & Fictional Cases (`/`, `/cases`, `/cases/new`, `/cases/:caseId`):** Clinical command-centre overview, header case switcher, searchable fictional case directory, and synthetic case creation (`CASE-A`–`CASE-G` pre-seeded).
2. **Prediction (`/prediction/preoperative`, `/prediction/intraoperative`, `/prediction/summary`):**
   - Stage-separated workflow: **Preoperative Prediction → Intraoperative Prediction → Final Risk Summary & Baseline Locking**.
   - Adapted 7-item perioperative checklist (`0–7` raw score, incomplete-safe `Not Assessed`/`Not Applicable` rules, non-scored modifiers advisory, upgrade-only clinician override with mandatory rationale).
   - Separate synthetic-data Preoperative L2 Logistic Regression demonstration (`Evaluate Preoperative Model`) and immutable baseline locking (`ANASTOSENSE_BASELINE_STATE` and SQLite `baseline_states`). Postoperative Prediction has been removed from the active clinical workflow and retained solely as historical research evaluation inside **Model Analytics**.
3. **Prevention (`/prevention`, `/prevention/preoperative`, `/prevention/intraoperative`, `/prevention/postoperative`, `/prevention/innovation`, `/prevention/topics/:id`):**
   - Strictly educational hub (*Optimise. Protect. Support Healing.*) across 3 perioperative phases, 9 illustrated topics with original medical SVG diagrams, experimental smart hydrogel section, and searchable **Research Library** (`/research`, `/research/:articleId`).
4. **Diagnosis (`/diagnosis`, `/diagnosis/symptoms`, `/diagnosis/examination`, `/diagnosis/laboratory`, `/diagnosis/imaging`, `/diagnosis/fluid`):**
   - **Overview (`/diagnosis`):** Summarises **General Examination**, **Perioperative Risk**, **Modified DULK Score (Provisional Reference)** (literature-referenced 4-parameter screening framework: *Clinical Condition deterioration vs previous day*, *Abdominal Pain not localised to surgical wound*, *C-Reactive Protein (CRP) > 250 mg/L*, *Respiratory Rate ≥ 20 breaths/min*, maximum 4 points; unassessed parameters never converted to 0), **Fluid Assessment**, and integrated **Longitudinal Case Timeline**.
   - **Symptoms (`/diagnosis/symptoms`):** *Worsening Clinical Condition*, *Abdominal Pain*, *Abdominal Distension*, *Nausea or Vomiting*, *Delayed Bowel Function*, *Oral Intake Tolerance*, *Visible Gas in Surgical Drain*, plus *Clinical Concern* (`Yes` / `No` / `Not Assessed`) with conditional *Describe Clinical Concern* text entry.
   - **General Examination (`/diagnosis/examination`):** Manually entered or simulated *Heart Rate (beats/min)*, *Peripheral Oxygen Saturation (SpO₂) (%)*, *Respiratory Rate (breaths/min)*, *Body Temperature (°C)*, and separate *Systolic* / *Diastolic Blood Pressure (BP) (mmHg)* combined as e.g. `120/80 mmHg`.
   - **Laboratory (`/diagnosis/laboratory`):** Full parameter panel with derived `SIRI`, `PLR`, `NLR`, investigational *Drain Fluid Amylase (DFA) (U/L)*, plus *"Are there any deranged laboratory findings?"* with conditional *Describe Deranged Laboratory Findings* text entry.
   - **Imaging (`/diagnosis/imaging`):** Distinguishes *Not Performed*, *Pending*, and *Report Available* with structured fictional radiology fields.
   - **Fluid Assessment (`/diagnosis/fluid`):** Preserves independent drain (`Present`) and no-drain (`Absent`) / unknown pathways, explicitly separating investigational *Drain Fluid Amylase (DFA)* from simulated optical/turbidity/volume trends.
5. **Scenario Simulator (`/simulator`), Model Analytics (`/models/*`) & Settings (`/settings`, `/settings/developer`, `/about`):**
   - Software-only scenario simulator and stored synthetic ML evaluations (`AUROC`, `PR-AUC`, calibration, threshold sweeps, learning curves). Legacy single-file HTML interface preserved at `/legacy`.

## Quick Start (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

cd frontend
npm.cmd ci
npm.cmd run build
cd ..

.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/` in desktop (`1366px`–`1920px`) or mobile (`360px`–`768px`) viewports (or `http://127.0.0.1:8000/legacy` for fallback).
