# AnastoSense API Contract (`/health` & `/api/v1`)

All endpoints run same-origin under `http://127.0.0.1:8000` (OpenAPI docs at `/docs`).

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health & `clinical_use=false` check |
| `GET` | `/api/v1/config` | App config, exact tab/stepper order, `ANASTOSENSE_BASELINE_STATE` key |
| `GET` | `/api/v1/demo/cases` | List fictional cases `CASE-A` through `CASE-G` |
| `POST` | `/api/v1/demo/reset` | Reset SQLite database to clean seeded synthetic state |
| `GET`/`POST` | `/api/v1/cases` | List or create fictional patient + surgery cases |
| `GET`/`PATCH` | `/api/v1/cases/{case_id}` | Fetch or partially update fictional patient/surgery fields |
| `GET`/`PATCH` | `/api/v1/surgeries/{case_id}` | Read or update independent surgical bifurcations (`drain_present`, `diverting_stoma`) |
| `POST` | `/api/v1/prediction/checklist` | Score adapted 7-item checklist, modifiers, and upgrade-only override |
| `POST` | `/api/v1/prediction/preoperative` | Run synthetic preoperative L2 logistic regression demo |
| `POST` | `/api/v1/prediction/postoperative` | Run synthetic postoperative L2 logistic regression demo + SIRI/PLR/NLR |
| `GET` | `/api/v1/prediction/history/{case_id}` | Retrieve versioned checklist evaluation history |
| `POST` | `/api/v1/baselines` | Validate and lock immutable versioned baseline (`ANASTOSENSE_BASELINE_STATE`) |
| `POST` | `/api/v1/references` | Record POD1 measurement reference (`pending`/`available`/`invalid`/`na`) |
| `GET` | `/api/v1/baselines/{case_id}` | Retrieve locked baseline versions and POD1 reference |
| `GET` | `/api/v1/prevention/topics` | Retrieve 3 prevention phases, 9 topics, hydrogel, and radar metadata |
| `GET` | `/api/v1/prevention/topics/{topic_id}` | Retrieve topic detail + linked references |
| `GET` | `/api/v1/evidence` | Search/filter verified & pending references + claims audit (`?q=&phase=&evidence_type=`) |
| `POST` | `/api/v1/sensors/readings` | Ingest ESP32-compatible JSON telemetry (`packet_id` idempotent, `422` on malformed/mismatch) |
| `POST` | `/api/v1/sensors/simulator/step` | Advance deterministic Python simulator by 1 step |
| `POST` | `/api/v1/sensors/simulator/control` | `disconnect`, `reconnect`, or `reset` simulator state |
| `GET` | `/api/v1/sensors/latest/{case_id}` | Latest sensor packet + freshness status |
| `GET` | `/api/v1/sensors/history/{case_id}` | Historical sensor packets |
| `GET` | `/api/v1/devices` / `/devices/{device_id}` | Registered mock device status and error diagnostics |
| `POST` | `/api/v1/laboratories` | Record fictional labs & compute SIRI/PLR/NLR with unit/zero-denom checks |
| `POST` | `/api/v1/observations` | Record fictional clinical observations & Modified DULK domains |
| `POST` | `/api/v1/imaging` | Record fictional CT report status & findings |
| `POST` | `/api/v1/assays` | Record fictional/simulated amylase assay (`assay_validated=false`) |
| `GET` | `/api/v1/surveillance/{case_id}` | Full Tab 3 surveillance summary (drain bifurcation, trends, state machine) |
| `GET` | `/api/v1/events/{case_id}` | Surveillance state-machine event log |
| `GET` | `/api/v1/timeline/{case_id}` | Chronological timeline across baseline, labs, observations, imaging, assays, events |
