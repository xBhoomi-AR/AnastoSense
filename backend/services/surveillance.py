"""Postoperative surveillance aggregation, drain bifurcation, Modified DULK, and transparent scenario state machine."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any

from backend.database import db_transaction, get_connection
from backend.services.quality import compute_derived_indices, evaluate_packet_freshness
from backend.services.trends import compute_metric_trend


MODIFIED_DULK_CONTEXT = {
    "domains": [
        "clinical_condition",
        "abdominal_pain_away_from_wound",
        "respiratory_rate",
        "crp",
    ],
    "domain_labels": {
        "clinical_condition": "Clinical Condition (Deterioration vs Previous Day)",
        "abdominal_pain_away_from_wound": "Abdominal Pain (Not Localised to Surgical Wound)",
        "crp": "C-Reactive Protein (CRP) > 250 mg/L",
        "respiratory_rate": "Respiratory Rate >= 20 breaths/min",
    },
    "max_score": 4,
    "provisional_reference": True,
    "screening_threshold": 1,
    "study_reference": "den Dulk et al., Colorectal Disease 2013 (doi:10.1111/codi.12379)",
    "study_population": "n=782 across 5 Dutch colorectal centres (10.4% anastomotic leak rate)",
    "reported_metrics_original_study": {"sensitivity": "97%", "npv": "99.5%"},
    "governance_note": "Literature-referenced Modified DULK (1 point per positive parameter, max 4; CRP > 250 mg/L, Respiratory Rate >= 20 breaths/min). Unknown/unassessed domains are NEVER converted to 0 points. Not for autonomous clinical diagnosis or treatment.",
}


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


def compute_modified_dulk_summary(obs_row: Any, lab_row: Any, latest_reading: Any = None) -> dict[str, Any]:
    """Compute Modified DULK 4-domain status strictly keeping unassessed != negative (never 0 points)."""
    crp_val = lab_row["crp_mg_l"] if lab_row is not None else None
    rr_val = latest_reading["respiratory_rate_bpm"] if latest_reading is not None else None
    if obs_row is None:
        return {
            "positive_count": 0,
            "assessed_count": 0,
            "missing_domains": list(MODIFIED_DULK_CONTEXT["domains"]),
            "domain_states": {d: "unknown" for d in MODIFIED_DULK_CONTEXT["domains"]},
            "latest_crp_mg_l": crp_val,
            "latest_rr_bpm": rr_val,
            "crp_gt_250_triggered": bool(crp_val is not None and float(crp_val) > 250.0),
            "rr_ge_20_triggered": bool(rr_val is not None and float(rr_val) >= 20.0),
            "screening_positive": False,
            "status": "incomplete",
            **MODIFIED_DULK_CONTEXT,
        }

    raw_domains = json.loads(obs_row["modified_dulk_domains_json"] or "{}")
    domain_states: dict[str, str] = {}
    for d in MODIFIED_DULK_CONTEXT["domains"]:
        val = raw_domains.get(d, "unknown")
        domain_states[d] = val if val in {"yes", "no", "unknown", "na"} else "unknown"

    positive_count = sum(1 for v in domain_states.values() if v == "yes")
    assessed_count = sum(1 for v in domain_states.values() if v in {"yes", "no"})
    missing_domains = [d for d, v in domain_states.items() if v == "unknown"]

    return {
        "positive_count": positive_count,
        "assessed_count": assessed_count,
        "missing_domains": missing_domains,
        "domain_states": domain_states,
        "latest_crp_mg_l": crp_val,
        "latest_rr_bpm": rr_val,
        "crp_gt_250_triggered": bool(crp_val is not None and float(crp_val) > 250.0),
        "rr_ge_20_triggered": bool(rr_val is not None and float(rr_val) >= 20.0),
        "screening_positive": positive_count >= 1,
        "status": "complete" if not missing_domains else "incomplete",
        **MODIFIED_DULK_CONTEXT,
    }


def build_surveillance_summary(case_id: str, optional_ph_enabled: bool = False) -> dict[str, Any]:
    """Assemble full surveillance picture for Tab 3 in required clinical governance order."""
    conn = get_connection()
    try:
        patient = conn.execute("SELECT * FROM demo_patients WHERE case_id = ?", (case_id,)).fetchone()
        if patient is None:
            raise LookupError(f"Case '{case_id}' not found.")

        surgery = conn.execute(
            "SELECT * FROM surgeries WHERE case_id = ? ORDER BY updated_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()
        baseline_row = conn.execute(
            "SELECT * FROM baseline_states WHERE case_id = ? ORDER BY version_number DESC LIMIT 1",
            (case_id,),
        ).fetchone()
        ref_row = conn.execute(
            "SELECT * FROM measurement_references WHERE case_id = ? ORDER BY established_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()
        readings = conn.execute(
            "SELECT * FROM sensor_readings WHERE case_id = ? ORDER BY timestamp ASC LIMIT 200",
            (case_id,),
        ).fetchall()
        labs = conn.execute(
            "SELECT * FROM laboratory_results WHERE case_id = ? ORDER BY timestamp DESC LIMIT 20",
            (case_id,),
        ).fetchall()
        obs_list = conn.execute(
            "SELECT * FROM clinical_observations WHERE case_id = ? ORDER BY timestamp DESC LIMIT 20",
            (case_id,),
        ).fetchall()
        img_list = conn.execute(
            "SELECT * FROM imaging_reports WHERE case_id = ? ORDER BY timestamp DESC LIMIT 10",
            (case_id,),
        ).fetchall()
        assays = conn.execute(
            "SELECT * FROM assay_results WHERE case_id = ? ORDER BY timestamp DESC LIMIT 20",
            (case_id,),
        ).fetchall()
        devices = conn.execute(
            "SELECT * FROM sensor_devices WHERE case_id = ? ORDER BY updated_at DESC",
            (case_id,),
        ).fetchall()
    finally:
        conn.close()

    drain_present = surgery["drain_present"] if surgery is not None else "unknown"
    diverting_stoma = surgery["diverting_stoma"] if surgery is not None else "unknown"
    anastomosis_category = surgery["anastomosis_category"] if surgery is not None else "unknown"

    locked_baseline = json.loads(baseline_row["payload_json"]) if baseline_row is not None else None
    effective_tier = locked_baseline["risk_assessment"]["effective_tier"] if locked_baseline else "incomplete"
    if locked_baseline and locked_baseline.get("surveillance_configuration", {}).get("optional_ph_demo", {}).get("enabled"):
        optional_ph_enabled = True

    ref_status = ref_row["reference_status"] if ref_row is not None else "pending"
    ref_metrics = json.loads(ref_row["metrics_json"]) if ref_row is not None else {}
    ref_source = ref_row["source"] if ref_row is not None else None

    latest_reading = readings[-1] if readings else None
    latest_lab = labs[0] if labs else None
    latest_obs = obs_list[0] if obs_list else None
    latest_img = img_list[0] if img_list else None
    latest_assay = assays[0] if assays else None

    # 1. Primary Proposed Amylase Card (never convert RGB to amylase U/L)
    optical_available = bool(
        latest_reading is not None and latest_reading["optical_intensity_raw"] is not None
    )
    if drain_present == "absent":
        amylase_section = {
            "marker": "drain_fluid_amylase",
            "status": "not_applicable_no_drain",
            "activity_u_l": None,
            "assay_validated": False,
            "calibration_verified": False,
            "optical_signal_available": False,
            "display_message": "Drain absent — local drain-fluid amylase not applicable. Never treat absent local evidence as reassurance.",
            "prior_values": [],
            "limitations": [
                "No surgical drain present; do not suggest placing a drain solely for prototype sensing."
            ],
        }
    elif drain_present == "unknown":
        amylase_section = {
            "marker": "drain_fluid_amylase",
            "status": "incomplete_drain_unknown",
            "activity_u_l": None,
            "assay_validated": False,
            "calibration_verified": False,
            "optical_signal_available": optical_available,
            "display_message": "Incomplete configuration: drain presence is unknown.",
            "prior_values": [],
            "limitations": ["Confirm surgical drain status before interpreting local drain fields."],
        }
    else:
        prior_assays = [
            {
                "timestamp": a["timestamp"],
                "pod": a["pod"],
                "activity_u_l": a["activity_u_l"],
                "status": a["status"],
                "source": a["source"],
            }
            for a in reversed(assays)
        ]
        act_val = latest_assay["activity_u_l"] if latest_assay is not None else None
        assay_status = latest_assay["status"] if latest_assay is not None else ("mock_optical" if optical_available else "unavailable")
        if act_val is None and optical_available:
            display_msg = "Optical signal available — amylase activity unavailable (RGB/spectral data cannot identify enzyme or convert to U/L)."
        elif act_val is None:
            display_msg = "Amylase assay unavailable. Future validated CNPG3 405 nm interface disabled."
        else:
            display_msg = f"Fictional / simulated amylase activity: {act_val} U/L (prototype demonstration only; unvalidated assay)."

        amylase_section = {
            "marker": "drain_fluid_amylase",
            "status": assay_status,
            "activity_u_l": act_val,
            "sample_time": latest_assay["timestamp"] if latest_assay is not None else None,
            "pod": latest_assay["pod"] if latest_assay is not None else None,
            "assay_validated": False,
            "calibration_verified": False,
            "optical_signal_available": optical_available,
            "display_message": display_msg,
            "prior_values": prior_assays,
            "source": latest_assay["source"] if latest_assay is not None else "unavailable",
            "quality": latest_assay["quality"] if latest_assay is not None else "unavailable",
            "limitations": [
                "RGB/clear optical counts cannot measure α-amylase activity.",
                "No universal cutoff established across colorectal populations.",
                f"Context modifiers: anastomosis={anastomosis_category}, diverting_stoma={diverting_stoma}.",
            ],
        }

    # 2. Secondary Local Markers (drain-bifurcated)
    if drain_present == "absent":
        local_section = {
            "applicable": False,
            "status": "not_applicable_no_drain",
            "message": "Surgical drain absent: local optical, turbidity, weight/volume, and pH channels disabled (Not Applicable).",
            "trends": {},
            "latest_rgb": None,
            "manual_appearance": None,
        }
    elif drain_present == "unknown":
        local_section = {
            "applicable": False,
            "status": "incomplete_drain_unknown",
            "message": "Drain presence unknown: local configuration incomplete.",
            "trends": {},
            "latest_rgb": None,
            "manual_appearance": None,
        }
    else:
        opt_series = [{"timestamp": r["timestamp"], "value": r["optical_intensity_raw"]} for r in readings]
        turb_series = [{"timestamp": r["timestamp"], "value": r["turbidity_relative"]} for r in readings]
        vol_series = [{"timestamp": r["timestamp"], "value": r["drain_volume_ml"]} for r in readings]
        wt_series = [{"timestamp": r["timestamp"], "value": r["drain_weight_g"]} for r in readings]
        ph_series = [{"timestamp": r["timestamp"], "value": r["ph"]} for r in readings] if optional_ph_enabled else []

        trends_local = {
            "optical_intensity_raw": compute_metric_trend(
                "optical_intensity_raw", "raw_counts", opt_series,
                ref_metrics.get("optical_intensity_raw"), ref_status, reference_source=ref_source,
                current_source=latest_reading["source"] if latest_reading else None,
            ),
            "turbidity_relative": compute_metric_trend(
                "turbidity_relative", "relative_unit", turb_series,
                ref_metrics.get("turbidity_relative"), ref_status, reference_source=ref_source,
                current_source=latest_reading["source"] if latest_reading else None,
            ),
            "drain_volume_ml": compute_metric_trend(
                "drain_volume_ml", "mL", vol_series,
                ref_metrics.get("drain_volume_ml"), ref_status, reference_source=ref_source,
                current_source=latest_reading["source"] if latest_reading else None,
            ),
            "drain_weight_g": compute_metric_trend(
                "drain_weight_g", "g", wt_series,
                ref_metrics.get("drain_weight_g"), ref_status, reference_source=ref_source,
                current_source=latest_reading["source"] if latest_reading else None,
            ),
        }
        if optional_ph_enabled:
            trends_local["ph"] = compute_metric_trend(
                "ph", "pH", ph_series,
                ref_metrics.get("ph"), ref_status, reference_source=ref_source,
                current_source=latest_reading["source"] if latest_reading else None,
            )

        local_section = {
            "applicable": True,
            "status": "simulated_available" if latest_reading else "awaiting_readings",
            "optional_ph_enabled": optional_ph_enabled,
            "ph_note": (
                "Optional fictional pH simulation active (reference minus current; no universal cutoff)."
                if optional_ph_enabled
                else "Perianastomotic pH unavailable/disabled by default (no universal cutoff established)."
            ),
            "mock_fluid_conversion_note": "Weight (g) and volume (mL) stored separately; mock saline conversion ~1.02 g/mL documented only for simulation.",
            "latest_rgb": {
                "red": latest_reading["rgb_red"],
                "green": latest_reading["rgb_green"],
                "blue": latest_reading["rgb_blue"],
                "clear": latest_reading["rgb_clear"],
                "timestamp": latest_reading["timestamp"],
            } if latest_reading else None,
            "manual_appearance": {
                "appearance": latest_obs["drain_appearance"],
                "character": latest_obs["drain_character"],
                "odour": latest_obs["drain_odour"],
                "visible_gas": latest_obs["visible_gas"],
                "note": "Manual fictional clinician observation; no automatic inference of odour, gas, or intestinal contents.",
            } if latest_obs else None,
            "trends": trends_local,
        }

    # 3. Systemic / General Examination Markers (always active, no fabricated readings on disconnect)
    hr_series = [{"timestamp": r["timestamp"], "value": r["heart_rate_bpm"]} for r in readings]
    spo2_series = [{"timestamp": r["timestamp"], "value": r["spo2_percent"]} for r in readings]
    temp_series = [{"timestamp": r["timestamp"], "value": r["temperature_c"]} for r in readings]
    rr_series = [{"timestamp": r["timestamp"], "value": r["respiratory_rate_bpm"]} for r in readings]
    sbp_series = [{"timestamp": r["timestamp"], "value": r["systolic_bp_mmhg"]} for r in readings]
    dbp_series = [
        {"timestamp": r["timestamp"], "value": r["diastolic_bp_mmhg"] if "diastolic_bp_mmhg" in r.keys() else None}
        for r in readings
    ]

    latest_sbp = sbp_series[-1]["value"] if sbp_series else None
    latest_dbp = dbp_series[-1]["value"] if dbp_series else None
    # Prefer latest row with non-null BP
    for r in reversed(readings):
        sbp_v = r["systolic_bp_mmhg"]
        dbp_v = r["diastolic_bp_mmhg"] if "diastolic_bp_mmhg" in r.keys() else None
        if sbp_v is not None or dbp_v is not None:
            latest_sbp, latest_dbp = sbp_v, dbp_v
            break
    bp_formatted = (
        f"{int(round(latest_sbp))}/{int(round(latest_dbp))} mmHg"
        if latest_sbp is not None and latest_dbp is not None
        else (f"{int(round(latest_sbp))}/— mmHg" if latest_sbp is not None else None)
    )

    systemic_section = {
        "disclaimer": "Manual or explicitly simulated physiological measurements — not physically measured sensor output. No fabricated readings when disconnected.",
        "blood_pressure": {
            "systolic_mmhg": latest_sbp,
            "diastolic_mmhg": latest_dbp,
            "formatted": bp_formatted,
            "source": latest_reading["source"] if latest_reading else None,
        },
        "trends": {
            "heart_rate_bpm": compute_metric_trend("heart_rate_bpm", "beats/min", hr_series, ref_metrics.get("heart_rate_bpm"), ref_status),
            "spo2_percent": compute_metric_trend("spo2_percent", "%", spo2_series, ref_metrics.get("spo2_percent"), ref_status),
            "temperature_c": compute_metric_trend("temperature_c", "°C", temp_series, ref_metrics.get("temperature_c"), ref_status),
            "respiratory_rate_bpm": compute_metric_trend("respiratory_rate_bpm", "breaths/min", rr_series, ref_metrics.get("respiratory_rate_bpm"), ref_status),
            "systolic_bp_mmhg": compute_metric_trend("systolic_bp_mmhg", "mmHg", sbp_series, ref_metrics.get("systolic_bp_mmhg"), ref_status),
            "diastolic_bp_mmhg": compute_metric_trend("diastolic_bp_mmhg", "mmHg", dbp_series, ref_metrics.get("diastolic_bp_mmhg"), ref_status),
        },
    }

    # 4. Symptoms & Modified DULK
    dulk_summary = compute_modified_dulk_summary(latest_obs, latest_lab, latest_reading)
    obs_summary = dict(latest_obs) if latest_obs is not None else None

    # 5. Labs + Derived Indices
    labs_list = []
    for row in labs:
        item = dict(row)
        item["derived_status"] = json.loads(row["derived_status_json"] or "{}")
        labs_list.append(item)
    if latest_lab is not None:
        latest_derived = json.loads(latest_lab["derived_status_json"] or "{}")
    else:
        latest_derived = compute_derived_indices(None, None, None, None)

    # 6. Imaging
    imaging_summary = dict(latest_img) if latest_img is not None else {
        "report_status": "not_performed",
        "perianastomotic_collection": "not_reported",
        "extraluminal_gas": "not_reported",
        "contrast_extravasation": "not_reported",
        "free_fluid": "not_reported",
        "radiologist_impression": None,
        "note": "No CT image analysis or radiological diagnosis performed.",
    }

    # 7. Transparent Fictional Scenario State Machine (NO clinical weighted score, NO leak probability)
    contributors: list[dict[str, str]] = []
    missing_gaps: list[str] = []

    if drain_present == "unknown":
        missing_gaps.append("Drain presence is unknown (incomplete surgical configuration).")
    if ref_status in {"pending", "invalid"}:
        missing_gaps.append(f"POD1 measurement reference is {ref_status}.")
    if latest_lab is None:
        missing_gaps.append("No laboratory investigations entered.")
    if latest_obs is None:
        missing_gaps.append("No clinical observations recorded.")
    if dulk_summary["missing_domains"]:
        missing_gaps.append(f"Modified DULK missing domains: {', '.join(dulk_summary['missing_domains'])}.")

    # Check explicit synthetic event flags (no invented weights!)
    high_concern_flags: list[str] = []
    change_flags: list[str] = []

    if dulk_summary["screening_positive"]:
        change_flags.append(f"Modified DULK >=1 positive domain ({dulk_summary['positive_count']}/4 assessed).")
    if latest_obs and (latest_obs["worsening_condition"] == "yes" or latest_obs["clinician_concern"] == "yes"):
        high_concern_flags.append("Manual clinical observation: worsening condition / clinician concern flagged.")
    if latest_lab and latest_lab["crp_mg_l"] is not None and float(latest_lab["crp_mg_l"]) >= 150.0:
        high_concern_flags.append(f"Synthetic lab CRP {latest_lab['crp_mg_l']} mg/L (>=150 mg/L literature warning zone).")
    if latest_img and latest_img["report_status"] == "report_available":
        if any(
            latest_img[f] == "present"
            for f in ("perianastomotic_collection", "extraluminal_gas", "contrast_extravasation")
        ):
            high_concern_flags.append("Fictional imaging report notes collection/extraluminal gas/contrast finding.")

    hr_trend = systemic_section["trends"]["heart_rate_bpm"]
    temp_trend = systemic_section["trends"]["temperature_c"]
    if hr_trend.get("current") is not None and float(hr_trend["current"]) >= 100.0:
        change_flags.append(f"Simulated tachycardia signal (HR {hr_trend['current']} bpm).")
    if temp_trend.get("current") is not None and float(temp_trend["current"]) >= 38.0:
        change_flags.append(f"Simulated febrile temperature signal ({temp_trend['current']} °C).")

    if drain_present == "present":
        opt_trend = local_section["trends"].get("optical_intensity_raw", {})
        turb_trend = local_section["trends"].get("turbidity_relative", {})
        if opt_trend.get("percentage_change") is not None and float(opt_trend["percentage_change"]) <= -20.0:
            change_flags.append(f"Mock optical intensity drop ({opt_trend['percentage_change']}% vs POD1 reference; amylase unmeasured by RGB).")
        if turb_trend.get("current") is not None and float(turb_trend["current"]) >= 0.35:
            change_flags.append(f"Simulated relative turbidity elevation ({turb_trend['current']}).")
        if amylase_section.get("activity_u_l") is not None and float(amylase_section["activity_u_l"]) >= 846.0:
            high_concern_flags.append(
                f"Fictional/simulated drain amylase {amylase_section['activity_u_l']} U/L (unvalidated prototype; cohort-specific literature context only)."
            )

    if len(high_concern_flags) >= 2 or (len(high_concern_flags) >= 1 and len(change_flags) >= 1):
        state_level = "red_high_concern_demo"
        state_label = "Red — High-Concern Demo Scenario"
    elif high_concern_flags or change_flags:
        state_level = "amber_change_detected_demo"
        state_label = "Amber — Change Detected Demo Scenario"
    elif missing_gaps or latest_reading is None:
        state_level = "grey_insufficient"
        state_label = "Grey — Insufficient / Incomplete Data"
    else:
        state_level = "green_stable_demo"
        state_label = "Green — Stable Demo Scenario"

    for msg in high_concern_flags:
        contributors.append({"severity": "high_concern_demo", "detail": msg})
    for msg in change_flags:
        contributors.append({"severity": "change_detected_demo", "detail": msg})
    for msg in missing_gaps:
        contributors.append({"severity": "missing_or_incomplete", "detail": msg})

    # Device freshness snapshot
    device_list = []
    for d in devices:
        fresh = evaluate_packet_freshness(d["last_packet_at"])
        status = d["connection_status"]
        if status == "connected" and fresh["freshness"] == "stale":
            status = "stale"
        device_list.append(
            {
                "device_id": d["device_id"],
                "case_id": d["case_id"],
                "connection_status": status,
                "last_packet_at": d["last_packet_at"],
                "freshness": fresh["freshness"],
                "age_seconds": fresh["age_seconds"],
                "source": d["source"],
                "packet_count": d["packet_count"],
                "quality": json.loads(d["quality_json"] or "{}"),
                "last_error": d["last_error"],
                "channels": json.loads(d["channels_json"] or "[]"),
            }
        )

    return {
        "case_id": case_id,
        "clinical_use": False,
        "confirmed_diagnosis_generated": False,
        "effective_baseline_tier": effective_tier,
        "locked_baseline": locked_baseline,
        "drain_bifurcation": {
            "drain_present": drain_present,
            "diverting_stoma": diverting_stoma,
            "anastomosis_category": anastomosis_category,
            "rule_note": (
                "Drain absent: local channels Not Applicable; never treat absent local evidence as reassurance."
                if drain_present == "absent"
                else (
                    "Drain unknown: incomplete surgical configuration."
                    if drain_present == "unknown"
                    else "Drain present: primary proposed amylase + secondary optical/output active alongside systemic/clinical/labs/imaging."
                )
            ),
        },
        "primary_amylase": amylase_section,
        "secondary_local": local_section,
        "secondary_systemic": systemic_section,
        "clinical_observations": obs_summary,
        "modified_dulk": dulk_summary,
        "laboratories": {"latest": labs_list[0] if labs_list else None, "derived_indices": latest_derived, "history": labs_list},
        "imaging": imaging_summary,
        "pod1_reference": {
            "reference_status": ref_status,
            "pod": ref_row["pod"] if ref_row else 1,
            "metrics": ref_metrics,
            "established_at": ref_row["established_at"] if ref_row else None,
            "note": "POD1 is a measurement reference, not assumed healthy and never continuously reset.",
        },
        "integrated_research_summary": {
            "state_level": state_level,
            "state_label": state_label,
            "synthetic_scenario_machine": True,
            "normal_cannot_cancel_concern": True,
            "leak_ruled_out_claim": False,
            "contributors": contributors,
            "missing_gaps": missing_gaps,
            "governance_note": "Explicit synthetic scenario flags only — no weighted leak score, no leak probability, and never claims leak ruled out or confirmed.",
        },
        "devices": device_list,
    }


def record_surveillance_event(case_id: str, summary: dict[str, Any]) -> dict[str, Any]:
    state = summary["integrated_research_summary"]
    event_id = f"EVT-{case_id}-{uuid.uuid4().hex[:8].upper()}"
    ts = _now_ist_iso()
    with db_transaction() as conn:
        conn.execute(
            """
            INSERT INTO surveillance_events (event_id, case_id, timestamp, state_level, event_type, summary, contributors_json, source)
            VALUES (?, ?, ?, ?, 'state_evaluation', ?, ?, 'synthetic_state_machine')
            """,
            (
                event_id,
                case_id,
                ts,
                state["state_level"],
                state["state_label"],
                json.dumps(state["contributors"]),
            ),
        )
    return {"event_id": event_id, "timestamp": ts, **state}
