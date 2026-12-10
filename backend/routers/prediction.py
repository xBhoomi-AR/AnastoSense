"""Prediction routes: adapted 7-item checklist + synthetic preoperative/postoperative ML."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any
from fastapi import APIRouter, HTTPException

from backend.database import db_transaction, get_connection
from backend.schemas import ChecklistEvaluateIn, ChecklistEvaluateOut, PostopMLRequest, PreopMLRequest
from backend.services.prediction import (
    get_model_analytics,
    predict_postoperative_demo,
    predict_preoperative_demo,
)
from backend.services.risk import evaluate_checklist


router = APIRouter(prefix="/prediction", tags=["prediction"])
models_router = APIRouter(prefix="/models", tags=["models"])


@models_router.get("/analytics")
def read_model_analytics() -> dict[str, Any]:
    return get_model_analytics()


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


@router.post("/checklist", response_model=ChecklistEvaluateOut)
def score_checklist(payload: ChecklistEvaluateIn) -> ChecklistEvaluateOut:
    result = evaluate_checklist(payload)
    if payload.save_to_db and payload.case_id:
        now_ts = _now_ist_iso()
        with db_transaction() as conn:
            patient = conn.execute(
                "SELECT 1 FROM demo_patients WHERE case_id = ?",
                (payload.case_id,),
            ).fetchone()
            if patient is None:
                raise HTTPException(status_code=404, detail=f"Case '{payload.case_id}' not found.")

            existing = conn.execute(
                "SELECT assessment_id, current_version FROM risk_assessments WHERE case_id = ?",
                (payload.case_id,),
            ).fetchone()
            if existing:
                assessment_id = existing["assessment_id"]
                next_ver = int(existing["current_version"]) + 1
                conn.execute(
                    """
                    UPDATE risk_assessments SET
                        assessment_status = ?, confirmed_positives = ?, min_possible_score = ?,
                        max_possible_score = ?, raw_score = ?, calculated_tier = ?, effective_tier = ?,
                        items_json = ?, modifiers_json = ?, override_active = ?, override_choice = ?,
                        override_rationale = ?, override_timestamp = ?, current_version = ?, updated_at = ?
                    WHERE assessment_id = ?
                    """,
                    (
                        result.assessment_status, result.confirmed_positives, result.min_possible_score,
                        result.max_possible_score, result.raw_score, result.calculated_tier, result.effective_tier,
                        json.dumps(result.items), json.dumps(result.modifiers),
                        1 if result.override_active else 0, result.override_choice,
                        result.override_rationale, result.override_timestamp, next_ver, now_ts,
                        assessment_id,
                    ),
                )
            else:
                assessment_id = f"RISK-{payload.case_id}"
                next_ver = 1
                conn.execute(
                    """
                    INSERT INTO risk_assessments (
                        assessment_id, case_id, model_id, clinical_validation, assessment_status,
                        confirmed_positives, min_possible_score, max_possible_score, maximum_score,
                        raw_score, calculated_tier, effective_tier, items_json, modifiers_json,
                        override_active, override_choice, override_rationale, override_timestamp,
                        current_version, data_source, created_at, updated_at
                    ) VALUES (?, ?, 'adapted_prototype_7_item', 0, ?, ?, ?, ?, 7, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'synthetic', ?, ?)
                    """,
                    (
                        assessment_id, payload.case_id, result.assessment_status, result.confirmed_positives,
                        result.min_possible_score, result.max_possible_score, result.raw_score,
                        result.calculated_tier, result.effective_tier, json.dumps(result.items),
                        json.dumps(result.modifiers), 1 if result.override_active else 0,
                        result.override_choice, result.override_rationale, result.override_timestamp,
                        now_ts, now_ts,
                    ),
                )

            result.version_number = next_ver
            conn.execute(
                """
                INSERT INTO risk_assessment_versions (version_id, assessment_id, case_id, version_number, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (f"RV-{uuid.uuid4().hex[:8].upper()}", assessment_id, payload.case_id, next_ver, result.model_dump_json(), now_ts),
            )
    return result


@router.post("/preoperative")
def run_preoperative_ml(payload: PreopMLRequest) -> dict[str, Any]:
    return predict_preoperative_demo(payload)


@router.post("/postoperative")
def run_postoperative_ml(payload: PostopMLRequest) -> dict[str, Any]:
    return predict_postoperative_demo(payload)


@router.get("/history/{case_id}")
def get_prediction_history(case_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT version_number, payload_json, created_at FROM risk_assessment_versions WHERE case_id = ? ORDER BY version_number DESC",
            (case_id,),
        ).fetchall()
    finally:
        conn.close()
    return {
        "case_id": case_id,
        "versions": [
            {"version_number": r["version_number"], "created_at": r["created_at"], **json.loads(r["payload_json"])}
            for r in rows
        ],
    }
