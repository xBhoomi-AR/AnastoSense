"""Seed fictional demo cases (CASE-A through CASE-G) and verified reference registry into SQLite."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any

from backend.config import settings
from backend.database import db_transaction, get_connection, init_db
from backend.schemas import ChecklistItemsIn, NonScoredModifiersIn, ChecklistEvaluateIn
from backend.services.quality import compute_derived_indices
from backend.services.risk import evaluate_checklist
from backend.services.surveillance import build_surveillance_summary, record_surveillance_event
from iot.simulator import generate_scenario_packet


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


def seed_references_table() -> None:
    refs_path = settings.research_dir / "references.json"
    refs = json.loads(refs_path.read_text(encoding="utf-8")).get("references", [])
    with db_transaction() as conn:
        for ref in refs:
            conn.execute(
                """
                INSERT OR REPLACE INTO evidence_references (
                    reference_id, title, authors, journal, year, study_design,
                    population, key_finding, limitation, url, verification_status, phase, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ref["reference_id"],
                    ref["title"],
                    ref.get("authors"),
                    ref.get("journal"),
                    ref.get("year"),
                    ref["study_design"],
                    ref.get("population"),
                    ref.get("key_finding"),
                    ref.get("limitation"),
                    ref["url"],
                    ref["verification_status"],
                    ref.get("phase"),
                    json.dumps(ref),
                ),
            )


def seed_demo_cases(force_reset: bool = False) -> list[str]:
    init_db()
    seed_references_table()
    cases_path = settings.demo_dir / "cases.json"
    cases_data = json.loads(cases_path.read_text(encoding="utf-8")).get("cases", [])

    if force_reset:
        with db_transaction() as conn:
            for tbl in (
                "audit_events",
                "surveillance_events",
                "measurement_references",
                "assay_results",
                "sensor_readings",
                "sensor_devices",
                "imaging_reports",
                "clinical_observations",
                "laboratory_results",
                "baseline_states",
                "risk_assessment_versions",
                "risk_assessments",
                "surgeries",
                "demo_patients",
            ):
                conn.execute(f"DELETE FROM {tbl}")

    now_ts = _now_ist_iso()
    seeded_ids: list[str] = []

    for c in cases_data:
        case_id = c["case_id"]
        conn = get_connection()
        exists = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (case_id,)).fetchone()
        conn.close()
        if exists and not force_reset:
            seeded_ids.append(case_id)
            continue

        p = c["patient"]
        s = c["surgery"]
        chk = c["checklist"]
        mods = c["modifiers"]

        eval_res = evaluate_checklist(
            ChecklistEvaluateIn(
                case_id=case_id,
                items=ChecklistItemsIn(**chk),
                modifiers=NonScoredModifiersIn(**mods),
                override_choice=c.get("override_choice", "auto"),
                override_rationale=c.get("override_rationale"),
                save_to_db=False,
            )
        )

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
                    case_id,
                    p["fictional_name"],
                    p.get("age"),
                    p.get("sex"),
                    p.get("height_cm"),
                    p.get("weight_kg"),
                    p.get("bmi"),
                    p.get("smoking", "unknown"),
                    p.get("diabetes", "unknown"),
                    p.get("cardiac_disease", "unknown"),
                    p.get("hypertension", "unknown"),
                    p.get("ckd", "unknown"),
                    p.get("ibd", "unknown"),
                    p.get("prior_abdominal_surgery", "unknown"),
                    p.get("radiotherapy", "unknown"),
                    p.get("steroids_immunosuppression", "unknown"),
                    p.get("asa_grade", "unknown"),
                    now_ts,
                    now_ts,
                ),
            )

            surgery_id = f"SURG-{case_id}"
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
                    surgery_id,
                    case_id,
                    s.get("anastomosis_category", "unknown"),
                    s.get("exact_site"),
                    s.get("urgency", "unknown"),
                    s.get("approach", "unknown"),
                    s.get("anastomotic_height_cm"),
                    1 if s.get("anastomotic_height_na") else 0,
                    s.get("surgery_datetime"),
                    s.get("diverting_stoma", "unknown"),
                    s.get("drain_present", "unknown"),
                    s.get("operative_duration_min"),
                    s.get("intraop_complications", "unknown"),
                    s.get("transfusion_units_gt2", "unknown"),
                    s.get("incomplete_doughnut_or_air_leak", "unknown"),
                    s.get("low_albumin", "unknown"),
                    s.get("contamination", "unknown"),
                    s.get("vasopressors", "unknown"),
                    s.get("perfusion_concern", "unknown"),
                    s.get("tension_concern", "unknown"),
                    now_ts,
                    now_ts,
                ),
            )

            assessment_id = f"RISK-{case_id}"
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
                    assessment_id,
                    case_id,
                    eval_res.assessment_status,
                    eval_res.confirmed_positives,
                    eval_res.min_possible_score,
                    eval_res.max_possible_score,
                    eval_res.raw_score,
                    eval_res.calculated_tier,
                    eval_res.effective_tier,
                    json.dumps(eval_res.items),
                    json.dumps(eval_res.modifiers),
                    1 if eval_res.override_active else 0,
                    eval_res.override_choice,
                    eval_res.override_rationale,
                    eval_res.override_timestamp,
                    now_ts,
                    now_ts,
                ),
            )

            conn.execute(
                """
                INSERT INTO risk_assessment_versions (
                    version_id, assessment_id, case_id, version_number, payload_json, created_at
                ) VALUES (?, ?, ?, 1, ?, ?)
                """,
                (
                    f"RV-{case_id}-1",
                    assessment_id,
                    case_id,
                    eval_res.model_dump_json(),
                    now_ts,
                ),
            )

            # POD1 measurement reference
            pod1_ref = c.get("pod1_reference", {})
            conn.execute(
                """
                INSERT INTO measurement_references (
                    reference_id, case_id, pod, reference_status, source, device_id, metrics_json, established_at
                ) VALUES (?, ?, ?, ?, 'simulation', ?, ?, ?)
                """,
                (
                    f"REF-{case_id}-POD1",
                    case_id,
                    pod1_ref.get("pod", 1),
                    pod1_ref.get("reference_status", "pending"),
                    f"ESP32-SIM-{case_id[-1]}",
                    json.dumps(pod1_ref.get("metrics", {})),
                    now_ts,
                ),
            )

            # Initial labs
            labs = c.get("initial_labs")
            if labs:
                derived = compute_derived_indices(
                    neutrophils=labs.get("neutrophils_10e9_l"),
                    lymphocytes=labs.get("lymphocytes_10e9_l"),
                    monocytes=labs.get("monocytes_10e9_l"),
                    platelets=labs.get("platelets_10e9_l"),
                    timestamp=labs.get("timestamp", now_ts),
                )
                conn.execute(
                    """
                    INSERT INTO laboratory_results (
                        lab_id, case_id, pod, timestamp, crp_mg_l, wbc_10e9_l, neutrophils_10e9_l,
                        lymphocytes_10e9_l, monocytes_10e9_l, platelets_10e9_l, pct_ng_ml,
                        lactate_mmol_l, creatinine_mg_dl, albumin_g_dl, hb_g_dl, drain_amylase_u_l,
                        siri, plr, nlr, derived_status_json, source, quality, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'fictional_manual_lab', 'simulated', ?)
                    """,
                    (
                        f"LAB-{case_id}-1",
                        case_id,
                        labs.get("pod"),
                        labs.get("timestamp", now_ts),
                        labs.get("crp_mg_l"),
                        labs.get("wbc_10e9_l"),
                        labs.get("neutrophils_10e9_l"),
                        labs.get("lymphocytes_10e9_l"),
                        labs.get("monocytes_10e9_l"),
                        labs.get("platelets_10e9_l"),
                        labs.get("pct_ng_ml"),
                        labs.get("lactate_mmol_l"),
                        labs.get("creatinine_mg_dl"),
                        labs.get("albumin_g_dl"),
                        labs.get("hb_g_dl"),
                        labs.get("drain_amylase_u_l"),
                        derived["SIRI"]["value"],
                        derived["PLR"]["value"],
                        derived["NLR"]["value"],
                        json.dumps(derived),
                        now_ts,
                    ),
                )

            # Initial clinical observations
            obs = c.get("initial_observations")
            if obs:
                conn.execute(
                    """
                    INSERT INTO clinical_observations (
                        observation_id, case_id, pod, timestamp, worsening_condition,
                        abdominal_pain_away_from_wound, distension, nausea_vomiting,
                        delayed_bowel_function, oral_intake_tolerance, clinician_concern,
                        drain_appearance, drain_character, drain_odour, visible_gas,
                        modified_dulk_domains_json, notes, source, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'fictional_clinical_entry', ?)
                    """,
                    (
                        f"OBS-{case_id}-1",
                        case_id,
                        obs.get("pod"),
                        obs.get("timestamp", now_ts),
                        obs.get("worsening_condition", "unknown"),
                        obs.get("abdominal_pain_away_from_wound", "unknown"),
                        obs.get("distension", "unknown"),
                        obs.get("nausea_vomiting", "unknown"),
                        obs.get("delayed_bowel_function", "unknown"),
                        obs.get("oral_intake_tolerance", "unknown"),
                        obs.get("clinician_concern", "unknown"),
                        obs.get("drain_appearance", "unknown"),
                        obs.get("drain_character", "unknown"),
                        obs.get("drain_odour", "unknown"),
                        obs.get("visible_gas", "unknown"),
                        json.dumps(obs.get("modified_dulk_domains", {})),
                        c.get("short_description"),
                        now_ts,
                    ),
                )

            # Initial imaging
            img = c.get("initial_imaging")
            if img:
                conn.execute(
                    """
                    INSERT INTO imaging_reports (
                        imaging_id, case_id, pod, timestamp, modality, report_status,
                        perianastomotic_collection, extraluminal_gas, contrast_extravasation,
                        free_fluid, radiologist_impression, source, created_at
                    ) VALUES (?, ?, ?, ?, 'CT Abdomen/Pelvis (Fictional)', ?, ?, ?, ?, ?, ?, 'fictional_imaging_report', ?)
                    """,
                    (
                        f"IMG-{case_id}-1",
                        case_id,
                        img.get("pod"),
                        img.get("timestamp", now_ts),
                        img.get("report_status", "not_performed"),
                        img.get("perianastomotic_collection", "not_reported"),
                        img.get("extraluminal_gas", "not_reported"),
                        img.get("contrast_extravasation", "not_reported"),
                        img.get("free_fluid", "not_reported"),
                        img.get("radiologist_impression"),
                        now_ts,
                    ),
                )

            # Initial assay
            assay = c.get("initial_assay")
            if assay:
                conn.execute(
                    """
                    INSERT INTO assay_results (
                        assay_id, case_id, pod, timestamp, marker_name, activity_u_l,
                        status, assay_validated, calibration_verified, optical_signal_available,
                        source, quality, notes, created_at
                    ) VALUES (?, ?, ?, ?, 'drain_fluid_amylase', ?, ?, 0, 0, ?, 'simulation', ?, ?, ?)
                    """,
                    (
                        f"ASY-{case_id}-1",
                        case_id,
                        assay.get("pod"),
                        assay.get("timestamp", now_ts),
                        assay.get("activity_u_l"),
                        assay.get("status", "unavailable"),
                        1 if assay.get("optical_signal_available") else 0,
                        "simulated_fictional" if assay.get("activity_u_l") is not None else "unavailable",
                        assay.get("notes"),
                        now_ts,
                    ),
                )

            # Seed deterministic initial simulated telemetry (except disconnect/missing case CASE-E)
            device_id = f"ESP32-SIM-{case_id[-1]}"
            scenario = c.get("default_simulator_scenario", "stable")
            if scenario == "disconnect":
                conn.execute(
                    """
                    INSERT INTO sensor_devices (
                        device_id, case_id, connection_status, last_packet_at, source,
                        packet_count, quality_json, last_error, channels_json, updated_at
                    ) VALUES (?, ?, 'disconnected', NULL, 'simulation', 0, ?, 'Simulated disconnect / missing telemetry', ?, ?)
                    """,
                    (
                        device_id,
                        case_id,
                        json.dumps({"systemic": "unavailable", "local": "unavailable", "amylase": "unavailable"}),
                        json.dumps(["systemic"]),
                        now_ts,
                    ),
                )
            else:
                packets = [
                    generate_scenario_packet(
                        case_id=case_id,
                        device_id=device_id,
                        scenario=scenario,
                        step=step,
                        seed=42,
                        drain_present=s.get("drain_present", "present"),
                    )
                    for step in range(3)
                ]
                last_pkt = packets[-1]
                channels = ["systemic"] if s.get("drain_present") == "absent" else ["systemic", "optical_rgb", "turbidity", "load_cell"]
                conn.execute(
                    """
                    INSERT INTO sensor_devices (
                        device_id, case_id, connection_status, last_packet_at, source,
                        packet_count, quality_json, last_error, channels_json, updated_at
                    ) VALUES (?, ?, 'connected', ?, 'simulation', ?, ?, NULL, ?, ?)
                    """,
                    (
                        device_id,
                        case_id,
                        last_pkt["timestamp"],
                        len(packets),
                        json.dumps(last_pkt["quality"]),
                        json.dumps(channels),
                        now_ts,
                    ),
                )
                for pkt in packets:
                    loc = pkt["local"]
                    rgb = loc["rgb"]
                    sys_p = pkt["systemic"]
                    conn.execute(
                        """
                        INSERT INTO sensor_readings (
                            packet_id, schema_version, case_id, device_id, timestamp, source, clinical_use,
                            heart_rate_bpm, spo2_percent, temperature_c, respiratory_rate_bpm,
                            rgb_red, rgb_green, rgb_blue, rgb_clear, optical_intensity_raw,
                            turbidity_relative, drain_weight_g, drain_volume_ml, ph,
                            quality_json, raw_payload_json, received_at
                        ) VALUES (?, ?, ?, ?, ?, 'simulation', 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pkt["packet_id"],
                            pkt["schema_version"],
                            case_id,
                            device_id,
                            pkt["timestamp"],
                            sys_p.get("heart_rate_bpm"),
                            sys_p.get("spo2_percent"),
                            sys_p.get("temperature_c"),
                            sys_p.get("respiratory_rate_bpm"),
                            rgb.get("red"),
                            rgb.get("green"),
                            rgb.get("blue"),
                            rgb.get("clear"),
                            loc.get("optical_intensity_raw"),
                            loc.get("turbidity_relative"),
                            loc.get("drain_weight_g"),
                            loc.get("drain_volume_ml"),
                            loc.get("ph"),
                            json.dumps(pkt["quality"]),
                            json.dumps(pkt),
                            now_ts,
                        ),
                    )

        # Record initial baseline lock for non-incomplete demo cases (except CASE-E so missing state is clear)
        if eval_res.assessment_status == "complete":
            from backend.schemas import BaselineLockIn
            from backend.services.baseline import lock_baseline_state

            lock_baseline_state(
                BaselineLockIn(
                    case_id=case_id,
                    items=ChecklistItemsIn(**chk),
                    modifiers=NonScoredModifiersIn(**mods),
                    override_choice=c.get("override_choice", "auto"),
                    override_rationale=c.get("override_rationale"),
                    optional_ph_demo_enabled=False,
                )
            )

        summary = build_surveillance_summary(case_id)
        record_surveillance_event(case_id, summary)
        seeded_ids.append(case_id)

    return seeded_ids
