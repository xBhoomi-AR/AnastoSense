# AnastoSense Presentation Content (Team EUREKA)

## Slide 1 — Title & Scope
- **AnastoSense:** Perioperative Anastomotic Leak Risk Stratification, Evidence Synthesis & Simulated Postoperative Surveillance Platform
- **Subtitle:** Software-Only Research & Educational CDSS Prototype | **Team EUREKA**
- **Governance:** Fictional cases and synthetic evaluation data only (`Research prototype · Not for clinical use`).

## Slide 2 — The Clinical Gap
- Anastomotic leakage (AL) after colorectal surgery causes major morbidity, sepsis, and delayed reintervention.
- Clinical deterioration, inflammatory shifts, and local biochemical markers evolve longitudinally before overt radiological leak confirmation.

## Slide 3 — Three-Domain Workflow (`Prediction → Prevention → Diagnosis`)
1. **Prediction (`/prediction/*`):** Three-stage perioperative pathway — **Preoperative Prediction**, **Intraoperative Prediction**, and **Final Risk Summary & Baseline Locking** — combining an adapted 7-item checklist (`0–7`, incomplete-safe), clinical modifiers, upgrade-only override with rationale, and separate synthetic Preoperative L2 Logistic Regression evaluation.
2. **Prevention (`/prevention/*`, `/research/*`):** *Optimise. Protect. Support Healing.* — 3 perioperative phases, 9 illustrated evidence topics, experimental hydrogel hub, and citation audit library.
3. **Diagnosis (`/diagnosis/*`, `/simulator`):** Postoperative surveillance across **Overview** (with integrated **Longitudinal Case Timeline** & provisional **Modified DULK Score**), **Symptoms**, **General Examination** (`Heart Rate`, `SpO₂`, `Respiratory Rate`, `Body Temperature`, `Blood Pressure`), **Laboratory** (`CRP`, `WBC`, `Hb`, `SIRI`, `PLR`, `NLR`), **Imaging**, and **Fluid Assessment** (`Drain Fluid Amylase (DFA)`).

## Slide 4 — Scientific Honesty & Clinical Governance
- **Modified DULK Transparency:** Four verified den Dulk (2013) domains (*Clinical Condition deterioration*, *Extra-wound Abdominal Pain*, *CRP > 250 mg/L*, *Respiratory Rate ≥ 20 breaths/min*; max 4 points) tracked provisionally in Diagnosis Overview; unassessed parameters never default to `0` points.
- **Channel Separation & Honest Disclaimers:** *Drain Fluid Amylase (DFA)* is never calculated from optical RGB signals; Blood Pressure and bedside vitals are labelled manual or simulated; absent drains disable local channels cleanly without false reassurance.

## Slide 5 — Future Clinical & Deployment Roadmap
- Software platform validates end-to-end locally with stored synthetic-data benchmarks under **Model Analytics (`/models/*`)**.
- Optional future translational milestones: HTTPS cloud backend provisioning for remote mobile access, prospective Stratum A/B clinical validation, and verified `CNPG3` (`405 nm`) biochemical assay integration.
