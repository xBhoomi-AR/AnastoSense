# AnastoSense Deployment & Runbook (Windows & macOS/Linux)

> **Scope:** Software-only responsive React + FastAPI web application (`http://127.0.0.1:8000/`). Physical hardware is not part of the demonstration; simulator packets and ML models use fictional/synthetic data (`clinical_use: false`).

## Windows (PowerShell)
```powershell
# From the extracted anastosense directory:
C:\Users\HP\AppData\Local\Python\pythoncore-3.14-64\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Build React frontend (use npm.cmd if PowerShell blocks npm)
cd frontend
npm.cmd ci
npm.cmd run build
cd ..

# Optional: reset seeded fictional demo cases (CASE-A to CASE-G)
.\.venv\Scripts\python.exe -c "from backend.seed_demo import seed_demo_cases; print(seed_demo_cases(force_reset=True))"

# Run full automated test suite (API, risk checklist, ML, surveillance, Playwright SPA + /legacy E2E)
.\.venv\Scripts\pytest.exe -v

# Start FastAPI + same-origin React production server
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## macOS / Linux (Bash)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd frontend && npm ci && npm run build && cd ..
pytest -v
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/` in desktop (`1366px`–`1920px`) or mobile (`360px`–`768px`) browser viewports, or `http://127.0.0.1:8000/legacy` for the preserved single-file HTML fallback.
