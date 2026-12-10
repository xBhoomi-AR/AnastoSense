"""Baseline lock & POD1 measurement reference routes."""
from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException

from backend.schemas import BaselineLockIn, MeasurementReferenceIn
from backend.services.baseline import (
    get_baselines_for_case,
    lock_baseline_state,
    upsert_measurement_reference,
)


router = APIRouter(tags=["baselines"])


@router.post("/baselines")
def create_baseline_lock(payload: BaselineLockIn) -> dict[str, Any]:
    try:
        return lock_baseline_state(payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/references")
def create_measurement_reference(payload: MeasurementReferenceIn) -> dict[str, Any]:
    try:
        return upsert_measurement_reference(payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/baselines/{case_id}")
def read_baselines(case_id: str) -> dict[str, Any]:
    return get_baselines_for_case(case_id)
