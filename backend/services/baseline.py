"""Versioned baseline lock, export state builder, and POD1 measurement references."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any

from backend.database import db_transaction, get_connection
from backend.schemas import BaselineLockIn, ChecklistEvaluateIn, MeasurementReferenceIn
from backend.services.risk import evaluate_checklist


PH_DECLINE_THRESHOLDS = {
    "low": 0.25,
    "moderate": 0.20,
    "high": 0.15,
    "incomplete": 0.25,
}


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


def lock_baseline_state(payload: BaselineLockIn) -> dict[str, Any]:
    """Validate checklist/override and persist an immutable versioned baseline state."""
    eval_result = evaluate_checklist(
        ChecklistEvaluateIn(
            case_id=payload.case_id,
            items=payload.items,
            modifiers=payload.modifiers,
            override_choice=payload.override_choice,
            override_rationale=payload.override_rationale,
            save_to_db=False,
        )
    )
    if eval_result.override_blocked_reason:
        raise ValueError(eval_result.override_blocked_reason)

    now_ts = _now_ist_iso()
    with db_transaction() as conn:
        patient_row = conn.execute(
            "SELECT * FROM demo_patients WHERE case_id = ?",
            (payload.case_id,),
        ).fetchone()
        if patient_row is None:
            raise LookupError(f"Case '{payload.case_id}' not found.")

        surgery_row = conn.execute(
            "SELECT * FROM surgeries WHERE case_id = ? ORDER BY updated_at DESC LIMIT 1",
            (payload.case_id,),
        ).fetchone()
        if surgery_row is None:
            raise LookupError(f"Surgery record for '{payload.case_id}' not found.")

        ver_row = conn.execute(
            "SELECT COALESCE(MAX(version_number), 0) AS max_ver FROM baseline_states WHERE case_id = ?",
            (payload.case_id,),
        ).fetchone()
        next_version = int(ver_row["max_ver"]) + 1
        baseline_id = f"BL-{payload.case_id}-V{next_version}-{uuid.uuid4().hex[:6].upper()}"

        decline_threshold = PH_DECLINE_THRESHOLDS.get(eval_result.effective_tier, 0.25)

        state_doc: dict[str, Any] = {
            "schema_version": "1.0.0",
            "case_id": payload.case_id,
            "baseline_id": baseline_id,
            "version_number": next_version,
            "assessment_status": eval_result.assessment_status,
            "data_source": "synthetic",
            "clinical_use": False,
            "surgery": {
                "location": surgery_row["anastomosis_category"] or "unknown",
                "exact_site": surgery_row["exact_site"],
                "urgency": surgery_row["urgency"] or "unknown",
                "drain_present": surgery_row["drain_present"],
                "diverting_stoma": surgery_row["diverting_stoma"],
            },
            "risk_assessment": {
                "model_id": "adapted_prototype_7_item",
                "clinical_validation": False,
                "raw_score": eval_result.raw_score,
                "confirmed_positives": eval_result.confirmed_positives,
                "min_possible_score": eval_result.min_possible_score,
                "max_possible_score": eval_result.max_possible_score,
                "maximum_score": 7,
                "calculated_tier": eval_result.calculated_tier,
                "effective_tier": eval_result.effective_tier,
                "items": eval_result.items,
                "modifiers": eval_result.modifiers,
                "override": {
                    "active": eval_result.override_active,
                    "choice": eval_result.override_choice,
                    "rationale": eval_result.override_rationale,
                    "timestamp": eval_result.override_timestamp,
                },
            },
            "surveillance_configuration": {
                "primary_proposed_marker": "drain_fluid_amylase",
                "modified_dulk_screening_threshold": 1,
                "optional_ph_demo": {
                    "enabled": bool(payload.optional_ph_demo_enabled),
                    "decline_threshold": decline_threshold,
                    "direction_rule": "reference_minus_current",
                    "clinically_validated": False,
                },
            },
            "locked_at": now_ts,
        }

        conn.execute(
            """
            INSERT INTO baseline_states (
                baseline_id, case_id, version_number, schema_version, assessment_status,
                calculated_tier, effective_tier, raw_score, override_active, drain_present,
                diverting_stoma, payload_json, data_source, clinical_use, locked_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'synthetic', 0, ?)
            """,
            (
                baseline_id,
                payload.case_id,
                next_version,
                "1.0.0",
                eval_result.assessment_status,
                eval_result.calculated_tier,
                eval_result.effective_tier,
                eval_result.raw_score,
                1 if eval_result.override_active else 0,
                surgery_row["drain_present"],
                surgery_row["diverting_stoma"],
                json.dumps(state_doc),
                now_ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO audit_events (case_id, action, actor, details_json, created_at)
            VALUES (?, 'baseline_locked', 'clinician_demo', ?, ?)
            """,
            (
                payload.case_id,
                json.dumps({"baseline_id": baseline_id, "version": next_version, "effective_tier": eval_result.effective_tier}),
                now_ts,
            ),
        )

    return state_doc


def get_baselines_for_case(case_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT payload_json FROM baseline_states WHERE case_id = ? ORDER BY version_number DESC",
            (case_id,),
        ).fetchall()
        ref_row = conn.execute(
            "SELECT * FROM measurement_references WHERE case_id = ? ORDER BY established_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()
    finally:
        conn.close()

    versions = [json.loads(r["payload_json"]) for r in rows]
    pod1_reference = None
    if ref_row is not None:
        pod1_reference = {
            "reference_id": ref_row["reference_id"],
            "case_id": ref_row["case_id"],
            "pod": ref_row["pod"],
            "reference_status": ref_row["reference_status"],
            "source": ref_row["source"],
            "device_id": ref_row["device_id"],
            "metrics": json.loads(ref_row["metrics_json"]),
            "established_at": ref_row["established_at"],
        }

    return {
        "case_id": case_id,
        "latest_baseline": versions[0] if versions else None,
        "versions": versions,
        "pod1_measurement_reference": pod1_reference,
    }


def upsert_measurement_reference(payload: MeasurementReferenceIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    ref_id = f"REF-{payload.case_id}-POD{payload.pod}-{uuid.uuid4().hex[:6].upper()}"
    with db_transaction() as conn:
        exists = conn.execute(
            "SELECT 1 FROM demo_patients WHERE case_id = ?",
            (payload.case_id,),
        ).fetchone()
        if exists is None:
            raise LookupError(f"Case '{payload.case_id}' not found.")

        conn.execute(
            """
            INSERT INTO measurement_references (
                reference_id, case_id, pod, reference_status, source, device_id, metrics_json, established_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ref_id,
                payload.case_id,
                payload.pod,
                payload.reference_status,
                payload.source,
                payload.device_id,
                json.dumps(payload.metrics),
                now_ts,
            ),
        )
    return {
        "reference_id": ref_id,
        "case_id": payload.case_id,
        "pod": payload.pod,
        "reference_status": payload.reference_status,
        "source": payload.source,
        "device_id": payload.device_id,
        "metrics": payload.metrics,
        "established_at": now_ts,
    }
