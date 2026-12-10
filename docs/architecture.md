# AnastoSense System Architecture

## 1. High-Level Architecture
AnastoSense is a same-origin local web application combining:
- **Single-File Frontend (`index.html`):** HTML5, Tailwind CDN with embedded CSS offline fallback, Inter & Plus Jakarta Sans typography, vanilla JS state manager, and original inline SVGs.
- **FastAPI Backend (`backend/`):** 10 modular API routers (`patients`, `surgeries`, `prediction`, `baselines`, `prevention`, `sensors`, `laboratories`, `imaging`, `surveillance`, `alerts`) backed by 7 domain services (`risk`, `prediction`, `baseline`, `trends`, `evidence`, `quality`, `surveillance`) and SQLite (15 relational tables with foreign keys, indexes, and transactional baseline locks).
- **Synthetic ML Pipeline (`ml/`):** Patient-level `GroupShuffleSplit` (`seed=42`) training two separate L2 logistic regression pipelines (`preoperative` and `postoperative`) with training-only imputation, scaling, and encoding.
- **IoT Ingestion & Deterministic Simulator (`iot/`):** ESP32-compatible HTTP JSON contract (`v1.0.0`, `clinical_use=false`) with idempotent `packet_id` deduplication, strict validation, and 13 deterministic simulation scenarios.

## 2. Three-Tab Sequential Workflow
1. **Tab 1 — Prediction (Risk Stratification):** Fictional patient/surgery profile, adapted 7-item checklist (`0–7`), non-scored clinical modifiers, upgrade-only clinician override, versioned `ANASTOSENSE_BASELINE_STATE` lock, and synthetic ML demonstrations.
2. **Tab 2 — Prevention (Evidence & Innovation Hub):** Strictly educational 3-phase / 9-topic illustrated hub (`Optimise. Protect. Support Healing.`), featured hydrogel cross-section SVG, static verified research radar, and searchable research library.
3. **Tab 3 — Diagnosis (Post-Op Surveillance):** Primary proposed Drain-Fluid Amylase card (explicitly blocking RGB-to-amylase conversion), secondary local optical/output markers, systemic vital signals, manual clinical observations, Modified DULK 4-domain tracker, laboratory investigations + SIRI/PLR/NLR, fictional imaging report, transparent synthetic scenario state machine, and deterministic simulator controls.
