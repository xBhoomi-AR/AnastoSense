# AGENTS.md — AnastoSense Shared Architecture, Contracts & Clinical Governance

## 1. Identity & Scope
- **Project:** AnastoSense — Perioperative Anastomotic Surveillance CDSS (System to Predict, Prevent and Detect Anastomotic Leakage Early After Colorectal Surgery)
- **Team:** EUREKA
- **Status:** Educational & research hackathon prototype ONLY. Not a validated medical device, autonomous diagnostic system, or substitute for professional clinical judgement.
- **Data Rule:** Fictional demo cases (`A`–`G`) and synthetic datasets only. Zero real patient identifiers or patient-connected hardware.

## 2. Hard Clinical Governance Invariants
1. **Tab Order (Exact):** `Prediction` → `Prevention` → `Diagnosis`. Stepper: `Risk Stratification` → `Prevention Protocol` → `Post-Op Surveillance`.
2. **Never Convert RGB to Amylase Activity:** `TCS34725` / optical RGB/clear readings CANNOT identify α-amylase or convert to `U/L`. When optical signals exist without a validated biochemical assay, display `"Optical signal available — amylase activity unavailable"`.
3. **Missing Is Not Normal & Normal Cannot Cancel Concern:** Incomplete assessments never receive a final risk tier or negative leak status. Normal readings in one channel never suppress concerning findings in another. Never declare `"leak ruled out"` or `"confirmed leak"`.
4. **Adapted Checklist Disclosure:** The 7-item checklist (`0–7`) is explicitly labelled **"Adapted prototype, clinical validation pending; not Dekker's original score."** Supplied `3%`, `8%`, `20%` rates are retained strictly as unverified audit claims, not patient probabilities.
5. **Non-Scored Modifiers:** Neoadjuvant radiotherapy, operation `>3h` (prototype documentation flag, not McDermott's `>4h` threshold), and incomplete stapler doughnut / positive air-leak test trigger an amber `Clinical Modifier Advisory` without altering the raw `0–7` score.
6. **Upgrade-Only Override:** Clinician override supports `Auto`, `Upgrade to Moderate`, and `Upgrade to High` only (no downgrades), requires a non-blank `Clinical Rationale Note`, preserves `raw_score` and `calculated_tier`, records `timestamp`, and cannot convert an incomplete assessment into a validated final assessment.
7. **Drain Bifurcation:** `drain_present` (`present` / `absent` / `unknown`) is independent of anastomotic site. When `absent`, local drain amylase/optical interpretation is disabled (`Not Applicable`), while systemic, clinical, lab, Modified DULK, and imaging channels remain active. Never treat absent local evidence as reassurance or recommend placing a drain for the device.
8. **Optional pH & Modified DULK:** Perianastomotic pH is unavailable/disabled by default (optional fictional simulation only; `reference - current` decline thresholds `0.25 / 0.20 / 0.15`; no universal cutoff). Modified DULK (`>=1` positive domain; den Dulk et al., 2013) retains original study context (`97%` sensitivity, `99.5%` NPV in original cohort) and never acts as an autonomous diagnosis.
9. **Prevention Hub Boundaries:** Tab 2 (`Optimise. Protect. Support Healing.`) is strictly an educational evidence hub with 3 phases and 9 illustrated topics. No patient questionnaires, risk calculators, operative checklists, surgical instructions, or diagnostic alerts inside Tab 2.
10. **ML Demonstrations:** Preoperative and postoperative L2 logistic regression models are trained on synthetic data only, separate from the 7-item checklist, with strict patient-level splitting and no future outcome leakage.

## 3. Shared Data Contracts
- **Frontend LocalStorage Key:** `ANASTOSENSE_BASELINE_STATE` (versioned JSON; immutable `baseline_id` versions on each lock).
- **IoT Packet Contract (`iot/data_contract.json`):** Version `1.0.0`, `source="simulation"`, `clinical_use=false`, unique `packet_id` idempotency, strict rejection of malformed timestamps, non-finite numbers, unsupported versions, and case mismatches, preserving `null` values.
- **API Prefix:** Same-origin FastAPI at `/health` and `/api/v1/*`.

## 4. Ownership Map
- `backend/` — FastAPI app, SQLite persistence, services, and API routers.
- `ml/` — Synthetic data generator, L2 logistic regression training, evaluation, schemas, and serialized artifacts.
- `iot/` — HTTP JSON data contract, deterministic simulator, sample payloads, and hardware wiring/integration notes.
- `research/` — Verified reference registry, evidence audit log, parameter registry, prevention educational JSON, and limitations.
- `index.html` — Single-file responsive frontend (Tailwind CDN + embedded CSS offline fallback + vanilla JS + inline SVGs).
- `tests/`, `demo/`, `docs/` — Verification suites, jury/video/case packs, and architecture/API/deployment documentation.
