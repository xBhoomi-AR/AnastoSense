"""Main FastAPI entry point for AnastoSense (same-origin UI + /api/v1)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from backend.config import BASE_DIR, settings
from backend.database import init_db
from backend.models import CLINICAL_DISCLAIMER
from backend.routers import (
    alerts,
    baselines,
    imaging,
    laboratories,
    patients,
    prediction,
    prevention,
    sensors,
    surgeries,
    surveillance,
)
from backend.seed_demo import seed_demo_cases


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_demo_cases(force_reset=False)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Educational and research prototype CDSS for colorectal anastomotic surveillance (not a validated medical device).",
    lifespan=lifespan,
)

# Strict origin allowlist (no wildcard CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "anastosense",
        "version": settings.app_version,
        "clinical_use": False,
        "data_source": "synthetic",
    }


@app.get("/api/v1/config")
def get_config() -> dict[str, Any]:
    return {
        "app_name": settings.app_name,
        "version": settings.app_version,
        "clinical_use": False,
        "data_source": "synthetic",
        "disclaimer": CLINICAL_DISCLAIMER,
        "tab_order": ["Prediction", "Prevention", "Diagnosis"],
        "stepper_order": [
            "Risk Stratification",
            "Prevention Protocol",
            "Post-Op Surveillance",
        ],
        "local_storage_key": "ANASTOSENSE_BASELINE_STATE",
        "optional_ph_default_enabled": False,
    }


for router in (
    patients.router,
    surgeries.router,
    prediction.router,
    prediction.models_router,
    baselines.router,
    prevention.router,
    sensors.router,
    laboratories.router,
    imaging.router,
    surveillance.router,
    alerts.router,
):
    app.include_router(router, prefix="/api/v1")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


# Only frontend navigation uses the SPA entry point. API misses retain JSON 404s.
from fastapi.staticfiles import StaticFiles

dist = Path(BASE_DIR) / "frontend" / "dist"
for folder in ("assets", "art", "icons"):
    if (dist / folder).is_dir():
        app.mount("/" + folder, StaticFiles(directory=dist / folder), name="ui_" + folder)
plots_dir = Path(BASE_DIR) / "ml" / "plots"
if plots_dir.is_dir():
    app.mount("/plots", StaticFiles(directory=plots_dir), name="ml_plots")


@app.get("/legacy", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def legacy_frontend():
    fb = Path(BASE_DIR) / "fallback_index.html"
    orig = Path(BASE_DIR) / "index.html"
    target = fb if fb.is_file() else orig
    return FileResponse(target, media_type="text/html")


@app.get("/", include_in_schema=False)
@app.get("/{route:path}", include_in_schema=False)
def serve_frontend(route: str = ""):
    top = route.split("/")[0] if route else ""
    if top in {"api", "health", "assets", "art", "icons", "plots", "download", "docs", "redoc", "openapi.json"}:
        return JSONResponse({"detail": "Not found"}, status_code=404)
    if route:
        candidate = (dist / route).resolve()
        dist_root = dist.resolve()
        if candidate.is_file() and candidate.is_relative_to(dist_root):
            return FileResponse(candidate)
    entry = dist / "index.html"
    if not entry.is_file():
        return JSONResponse({"detail": "Frontend build unavailable. Use /legacy or build frontend."}, status_code=503)
    return FileResponse(entry, media_type="text/html")
