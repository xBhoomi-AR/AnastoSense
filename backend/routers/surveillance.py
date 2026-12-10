"""Surveillance summary and integrated timeline routes."""
from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, HTTPException, Query

from backend.database import get_connection
from backend.services.surveillance import build_surveillance_summary


router = APIRouter(tags=["surveillance"])


@router.get("/surveillance/{case_id}")
def get_surveillance(
    case_id: str,
    optional_ph_enabled: bool = Query(default=False),
) -> dict[str, Any]:
    try:
        return build_surveillance_summary(case_id, optional_ph_enabled=optional_ph_enabled)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/timeline/{case_id}")
def get_case_timeline(case_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        exists = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (case_id,)).fetchone()
        if exists is None:
            raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")

        timeline: list[dict[str, Any]] = []
        for r in conn.execute("SELECT baseline_id, effective_tier, locked_at FROM baseline_states WHERE case_id = ?", (case_id,)):
            timeline.append({"kind": "baseline_lock", "id": r["baseline_id"], "timestamp": r["locked_at"], "detail": f"Locked risk baseline (effective tier: {r['effective_tier']})"})
        for r in conn.execute("SELECT lab_id, crp_mg_l, drain_amylase_u_l, timestamp FROM laboratory_results WHERE case_id = ?", (case_id,)):
            timeline.append({"kind": "laboratory", "id": r["lab_id"], "timestamp": r["timestamp"], "detail": f"Fictional labs (CRP={r['crp_mg_l']} mg/L, DFA={r['drain_amylase_u_l']} U/L)"})
        for r in conn.execute("SELECT observation_id, clinician_concern, timestamp FROM clinical_observations WHERE case_id = ?", (case_id,)):
            timeline.append({"kind": "observation", "id": r["observation_id"], "timestamp": r["timestamp"], "detail": f"Clinical observation entry (concern: {r['clinician_concern']})"})
        for r in conn.execute("SELECT imaging_id, report_status, timestamp FROM imaging_reports WHERE case_id = ?", (case_id,)):
            timeline.append({"kind": "imaging", "id": r["imaging_id"], "timestamp": r["timestamp"], "detail": f"Fictional imaging status: {r['report_status']}"})
        for r in conn.execute("SELECT assay_id, status, activity_u_l, timestamp FROM assay_results WHERE case_id = ?", (case_id,)):
            timeline.append({"kind": "assay", "id": r["assay_id"], "timestamp": r["timestamp"], "detail": f"Amylase assay status={r['status']} ({r['activity_u_l']} U/L)"})
        for r in conn.execute("SELECT event_id, state_level, summary, timestamp FROM surveillance_events WHERE case_id = ?", (case_id,)):
            timeline.append({"kind": "surveillance_event", "id": r["event_id"], "timestamp": r["timestamp"], "detail": r["summary"], "state_level": r["state_level"]})
    finally:
        conn.close()

    timeline.sort(key=lambda x: x["timestamp"], reverse=True)
    return {"case_id": case_id, "timeline": timeline, "count": len(timeline)}
