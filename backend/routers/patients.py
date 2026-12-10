"""Patient & case CRUD plus demo case reset routes."""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from typing import Any
from fastapi import APIRouter, HTTPException

from backend.database import db_transaction, get_connection
from backend.schemas import CaseCreateIn, CasePatchIn
from backend.seed_demo import seed_demo_cases


router = APIRouter(tags=["cases"])


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


def _load_full_case(case_id: str) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        patient = conn.execute("SELECT * FROM demo_patients WHERE case_id = ?", (case_id,)).fetchone()
        if patient is None:
            return None
        surgery = conn.execute(
            "SELECT * FROM surgeries WHERE case_id = ? ORDER BY updated_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()
        risk = conn.execute(
            "SELECT * FROM risk_assessments WHERE case_id = ? ORDER BY updated_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()
    finally:
        conn.close()

    risk_dict = dict(risk) if risk else None
    if risk_dict:
        risk_dict["items"] = json.loads(risk_dict.pop("items_json"))
        risk_dict["modifiers"] = json.loads(risk_dict.pop("modifiers_json"))
        risk_dict["override_active"] = bool(risk_dict["override_active"])
        risk_dict["clinical_validation"] = False

    return {
        "patient": dict(patient),
        "surgery": dict(surgery) if surgery else None,
        "risk_assessment": risk_dict,
    }


@router.get("/demo/cases")
def list_demo_cases() -> dict[str, Any]:
    from backend.config import settings
    meta_cases = json.loads((settings.demo_dir / "cases.json").read_text(encoding="utf-8")).get("cases", [])
    meta_map = {c["case_id"]: c for c in meta_cases}

    conn = get_connection()
    try:
        rows = conn.execute("SELECT case_id, fictional_name FROM demo_patients ORDER BY case_id").fetchall()
    finally:
        conn.close()

    out = []
    for r in rows:
        cid = r["case_id"]
        full = _load_full_case(cid)
        if full:
            full["label"] = meta_map.get(cid, {}).get("label", r["fictional_name"])
            full["short_description"] = meta_map.get(cid, {}).get("short_description", "")
            full["default_simulator_scenario"] = meta_map.get(cid, {}).get("default_simulator_scenario", "stable")
            out.append(full)
    return {"cases": out, "count": len(out), "data_source": "synthetic", "clinical_use": False}


@router.post("/demo/reset")
def reset_demo_cases() -> dict[str, Any]:
    ids = seed_demo_cases(force_reset=True)
    return {"status": "reset_complete", "cases": ids, "data_source": "synthetic"}


@router.get("/cases")
def list_cases() -> dict[str, Any]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT case_id FROM demo_patients ORDER BY case_id").fetchall()
    finally:
        conn.close()
    cases = [c for r in rows if (c := _load_full_case(r["case_id"])) is not None]
    return {"cases": cases, "count": len(cases)}


@router.post("/cases", status_code=201)
def create_case(payload: CaseCreateIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    p = payload.patient
    s = payload.surgery

    conn = get_connection()
    existing = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (p.case_id,)).fetchone()
    conn.close()
    if existing:
        raise HTTPException(status_code=409, detail=f"Case '{p.case_id}' already exists.")

    with db_transaction() as conn:
        conn.execute(
            """
            INSERT INTO demo_patients (
                case_id, fictional_name, age, sex, height_cm, weight_kg, bmi,
                smoking, diabetes, cardiac_disease, hypertension, ckd, ibd,
                prior_abdominal_surgery, radiotherapy, steroids_immunosuppression,
                asa_grade, data_source, clinical_use, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'synthetic', 0, ?, ?)
            """,
            (
                p.case_id, p.fictional_name, p.age, p.sex, p.height_cm, p.weight_kg, p.bmi,
                p.smoking, p.diabetes, p.cardiac_disease, p.hypertension, p.ckd, p.ibd,
                p.prior_abdominal_surgery, p.radiotherapy, p.steroids_immunosuppression,
                p.asa_grade, now_ts, now_ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO surgeries (
                surgery_id, case_id, anastomosis_category, exact_site, urgency, approach,
                anastomotic_height_cm, anastomotic_height_na, surgery_datetime,
                diverting_stoma, drain_present, operative_duration_min,
                intraop_complications, transfusion_units_gt2, incomplete_doughnut_or_air_leak,
                low_albumin, contamination, vasopressors, perfusion_concern, tension_concern,
                data_source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'synthetic', ?, ?)
            """,
            (
                f"SURG-{p.case_id}", p.case_id, s.anastomosis_category, s.exact_site, s.urgency, s.approach,
                s.anastomotic_height_cm, 1 if s.anastomotic_height_na else 0, s.surgery_datetime,
                s.diverting_stoma, s.drain_present, s.operative_duration_min,
                s.intraop_complications, s.transfusion_units_gt2, s.incomplete_doughnut_or_air_leak,
                s.low_albumin, s.contamination, s.vasopressors, s.perfusion_concern, s.tension_concern,
                now_ts, now_ts,
            ),
        )
    return _load_full_case(p.case_id)  # type: ignore[return-value]


@router.get("/cases/{case_id}")
def get_case(case_id: str) -> dict[str, Any]:
    case = _load_full_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return case


@router.patch("/cases/{case_id}")
def patch_case(case_id: str, payload: CasePatchIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    existing = _load_full_case(case_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")

    allowed_patient = {
        "fictional_name", "age", "sex", "height_cm", "weight_kg", "bmi",
        "smoking", "diabetes", "cardiac_disease", "hypertension", "ckd", "ibd",
        "prior_abdominal_surgery", "radiotherapy", "steroids_immunosuppression", "asa_grade",
    }
    allowed_surgery = {
        "anastomosis_category", "exact_site", "urgency", "approach",
        "anastomotic_height_cm", "anastomotic_height_na", "surgery_datetime",
        "diverting_stoma", "drain_present", "operative_duration_min",
        "intraop_complications", "transfusion_units_gt2", "incomplete_doughnut_or_air_leak",
        "low_albumin", "contamination", "vasopressors", "perfusion_concern", "tension_concern",
    }

    with db_transaction() as conn:
        if payload.patient:
            updates = {k: v for k, v in payload.patient.items() if k in allowed_patient}
            if updates.get("height_cm") and updates.get("weight_kg") and "bmi" not in updates:
                hm = float(updates["height_cm"]) / 100.0
                if hm > 0:
                    updates["bmi"] = round(float(updates["weight_kg"]) / (hm * hm), 2)
            if updates:
                updates["updated_at"] = now_ts
                set_sql = ", ".join(f"{k} = ?" for k in updates)
                conn.execute(
                    f"UPDATE demo_patients SET {set_sql} WHERE case_id = ?",
                    (*updates.values(), case_id),
                )

        if payload.surgery:
            updates_s = {k: v for k, v in payload.surgery.items() if k in allowed_surgery}
            if "anastomotic_height_na" in updates_s:
                updates_s["anastomotic_height_na"] = 1 if updates_s["anastomotic_height_na"] else 0
            if updates_s:
                updates_s["updated_at"] = now_ts
                set_sql = ", ".join(f"{k} = ?" for k in updates_s)
                conn.execute(
                    f"UPDATE surgeries SET {set_sql} WHERE case_id = ?",
                    (*updates_s.values(), case_id),
                )

    return _load_full_case(case_id)  # type: ignore[return-value]
