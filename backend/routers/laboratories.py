"""Laboratory investigations and amylase assay entry routes."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any
from fastapi import APIRouter, HTTPException

from backend.database import db_transaction, get_connection
from backend.schemas import AssayResultIn, LaboratoryResultIn
from backend.services.quality import compute_derived_indices


router = APIRouter(tags=["laboratories"])


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


@router.post("/laboratories", status_code=201)
def create_laboratory_result(payload: LaboratoryResultIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    conn = get_connection()
    exists = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (payload.case_id,)).fetchone()
    conn.close()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Case '{payload.case_id}' not found.")

    derived = compute_derived_indices(
        neutrophils=payload.neutrophils_10e9_l,
        lymphocytes=payload.lymphocytes_10e9_l,
        monocytes=payload.monocytes_10e9_l,
        platelets=payload.platelets_10e9_l,
        cell_count_unit=payload.cell_count_unit,
        timestamp=payload.timestamp,
    )
    lab_id = f"LAB-{payload.case_id}-{uuid.uuid4().hex[:6].upper()}"

    with db_transaction() as conn:
        conn.execute(
            """
            INSERT INTO laboratory_results (
                lab_id, case_id, pod, timestamp, crp_mg_l, wbc_10e9_l, neutrophils_10e9_l,
                lymphocytes_10e9_l, monocytes_10e9_l, platelets_10e9_l, pct_ng_ml,
                lactate_mmol_l, creatinine_mg_dl, albumin_g_dl, hb_g_dl, drain_amylase_u_l,
                siri, plr, nlr, derived_status_json, deranged_labs, deranged_labs_description,
                source, quality, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lab_id, payload.case_id, payload.pod, payload.timestamp, payload.crp_mg_l,
                payload.wbc_10e9_l, payload.neutrophils_10e9_l, payload.lymphocytes_10e9_l,
                payload.monocytes_10e9_l, payload.platelets_10e9_l, payload.pct_ng_ml,
                payload.lactate_mmol_l, payload.creatinine_mg_dl, payload.albumin_g_dl,
                payload.hb_g_dl, payload.drain_amylase_u_l,
                derived["SIRI"]["value"], derived["PLR"]["value"], derived["NLR"]["value"],
                json.dumps(derived), payload.deranged_labs, payload.deranged_labs_description,
                payload.source, payload.quality, now_ts,
            ),
        )
    return {
        "lab_id": lab_id,
        "case_id": payload.case_id,
        "timestamp": payload.timestamp,
        "derived_indices": derived,
        "source": payload.source,
    }


@router.post("/assays", status_code=201)
def create_assay_result(payload: AssayResultIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    conn = get_connection()
    exists = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (payload.case_id,)).fetchone()
    conn.close()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Case '{payload.case_id}' not found.")

    assay_id = f"ASY-{payload.case_id}-{uuid.uuid4().hex[:6].upper()}"
    with db_transaction() as conn:
        conn.execute(
            """
            INSERT INTO assay_results (
                assay_id, case_id, pod, timestamp, marker_name, activity_u_l,
                status, assay_validated, calibration_verified, optical_signal_available,
                source, quality, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?, ?, ?)
            """,
            (
                assay_id, payload.case_id, payload.pod, payload.timestamp,
                payload.marker_name, payload.activity_u_l, payload.status,
                1 if payload.optical_signal_available else 0,
                payload.source, payload.quality, payload.notes, now_ts,
            ),
        )
    return {
        "assay_id": assay_id,
        "case_id": payload.case_id,
        "marker_name": payload.marker_name,
        "activity_u_l": payload.activity_u_l,
        "status": payload.status,
        "assay_validated": False,
        "calibration_verified": False,
    }
