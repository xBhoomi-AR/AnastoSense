# AnastoSense Validation & Verification Report

> **Important Scope Notice:** This report records automated software engineering verification and **synthetic-data ML evaluation** only. AnastoSense has **NOT** undergone clinical validation on real patient data (`clinical_use: false`, `clinical_validation: false`). Physical hardware is outside the scope of this software-only release.

## 1. Frontend TypeScript & Production Build
Executed inside `frontend/` with Node.js `v26.15.0` and `npm 11.21.3`:
```powershell
npm.cmd ci
npm.cmd run build
```
**Observed Result:** `tsc --noEmit && vite build` exited cleanly (`0` errors; `2841` modules transformed; rebuilt `frontend/dist/index.html`, `frontend/dist/assets/index-*.js`, `frontend/dist/assets/index-*.css`, and SVG assets in `10.27s`).

## 2. Automated Test Execution (`pytest -v`)
Executed in `.venv`:
```powershell
.\.venv\Scripts\pytest.exe -v
```
**Observed Result:** **21 passed, 0 failed** across 6 test modules:
- `tests/test_baseline_and_api.py` (5 tests):
  - Verified `/health`, `/api/v1/config`, `/api/v1/demo/cases` (`CASE-A`–`CASE-G`), immutable baseline versions (`ANASTOSENSE_BASELINE_STATE`), prevention phases/topics, evidence search, `GET /api/v1/models/analytics`, `/plots/roc_comparison.png`, `/legacy`, plus database persistence and API responses for `clinical_concern_description`, `deranged_labs` / `deranged_labs_description`, combined Systolic/Diastolic `120/80 mmHg` Blood Pressure, and provisional 4-point Modified DULK scoring without converting unassessed domains into `0`.
- `tests/test_browser_e2e.py` (2 Playwright Chromium E2E tests):
  - `test_e2e_react_spa_and_responsive`: Verified React SPA on `http://127.0.0.1`, 3-stage Prediction workflow (`Preoperative Prediction`, `Intraoperative Prediction`, `Final Risk Summary & Baseline`) with `/prediction/postoperative` cleanly redirecting, Diagnosis navigation order (`Overview`, `Symptoms`, `General Examination`, `Laboratory`, `Imaging`, `Fluid Assessment`), integrated Longitudinal Case Timeline & Modified DULK Score in Diagnosis Overview, dynamic `Describe Clinical Concern` & `Describe Deranged Laboratory Findings` textareas, combined `120/80 mmHg` Blood Pressure display & entry, Scenario Simulator stepping, Model Analytics charts/plots, Research Library, Settings/Developer/About, browser Back/Forward, nested refresh, mobile `More` drawer, zero console/page errors, and zero horizontal overflow across `360px`–`1440px`.
  - `test_e2e_three_tabs_demo_lock_prevention_diagnosis_and_responsive`: Verified `/legacy` fallback interface.
- `tests/test_iot_and_surveillance.py` (4 tests), `tests/test_ml_pipeline.py` (2 tests), `tests/test_preop_experiments.py` (3 tests), `tests/test_risk_checklist.py` (5 tests).

## 3. Android APK & Deployment Status
- Native Java Android WebView wrapper in `android_app/` (`com.anastosense.app`) built via `.\gradlew.bat assembleDebug` (`app-debug.apk` & root `AnastoSense.apk`).
- Cloud HTTPS deployment blocker: no cloud CLI or hosting account is installed/authenticated on this machine, so no public HTTPS production URL is provisioned yet.
