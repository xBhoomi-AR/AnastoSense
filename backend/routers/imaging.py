"""Clinical observations and fictional imaging report routes."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any
from fastapi import APIRouter, HTTPException

from backend.database import db_transaction, get_connection
from backend.schemas import ClinicalObservationIn, ImagingReportIn


router = APIRouter(tags=["observations_and_imaging"])


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


@router.post("/observations", status_code=201)
def create_observation(payload: ClinicalObservationIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    conn = get_connection()
    exists = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (payload.case_id,)).fetchone()
    conn.close()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Case '{payload.case_id}' not found.")

    obs_id = f"OBS-{payload.case_id}-{uuid.uuid4().hex[:6].upper()}"
    with db_transaction() as conn:
        conn.execute(
            """
            INSERT INTO clinical_observations (
                observation_id, case_id, pod, timestamp, worsening_condition,
                abdominal_pain_away_from_wound, distension, nausea_vomiting,
                delayed_bowel_function, oral_intake_tolerance, clinician_concern,
                clinical_concern_description, drain_appearance, drain_character, drain_odour,
                visible_gas, modified_dulk_domains_json, notes, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                obs_id, payload.case_id, payload.pod, payload.timestamp,
                payload.worsening_condition, payload.abdominal_pain_away_from_wound,
                payload.distension, payload.nausea_vomiting, payload.delayed_bowel_function,
                payload.oral_intake_tolerance, payload.clinician_concern,
                payload.clinical_concern_description, payload.drain_appearance,
                payload.drain_character, payload.drain_odour, payload.visible_gas,
                json.dumps(payload.modified_dulk_domains or {}), payload.notes,
                payload.source, now_ts,
            ),
        )
    return {"observation_id": obs_id, "case_id": payload.case_id, "timestamp": payload.timestamp}


@router.post("/imaging", status_code=201)
def create_imaging_report(payload: ImagingReportIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    conn = get_connection()
    exists = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (payload.case_id,)).fetchone()
    conn.close()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Case '{payload.case_id}' not found.")

    img_id = f"IMG-{payload.case_id}-{uuid.uuid4().hex[:6].upper()}"
    with db_transaction() as conn:
        conn.execute(
            """
            INSERT INTO imaging_reports (
                imaging_id, case_id, pod, timestamp, modality, report_status,
                perianastomotic_collection, extraluminal_gas, contrast_extravasation,
                free_fluid, radiologist_impression, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                img_id, payload.case_id, payload.pod, payload.timestamp,
                payload.modality, payload.report_status, payload.perianastomotic_collection,
                payload.extraluminal_gas, payload.contrast_extravasation,
                payload.free_fluid, payload.radiologist_impression, payload.source, now_ts,
            ),
        )
    return {"imaging_id": img_id, "case_id": payload.case_id, "report_status": payload.report_status}
