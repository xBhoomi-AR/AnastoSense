"""Tests for baseline locking, immutable versions, and FastAPI endpoints."""
from __future__ import annotations


def test_health_config_and_demo_cases(isolated_client):
    r_health = isolated_client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["clinical_use"] is False

    r_cfg = isolated_client.get("/api/v1/config")
    assert r_cfg.status_code == 200
    assert r_cfg.json()["tab_order"] == ["Prediction", "Prevention", "Diagnosis"]
    assert r_cfg.json()["local_storage_key"] == "ANASTOSENSE_BASELINE_STATE"

    r_cases = isolated_client.get("/api/v1/demo/cases")
    assert r_cases.status_code == 200
    ids = [c["patient"]["case_id"] for c in r_cases.json()["cases"]]
    assert ids == ["CASE-A", "CASE-B", "CASE-C", "CASE-D", "CASE-E", "CASE-F", "CASE-G"]


def test_baseline_lock_immutable_versions_and_schema(isolated_client):
    payload = {
        "case_id": "CASE-A",
        "items": {
            "male_sex": "no",
            "bmi_ge_25": "yes",
            "anastomosis_lt_10cm": "no",
            "cardiac_disease": "no",
            "diabetes": "no",
            "intraop_complications": "no",
            "transfusion_gt_2": "no",
        },
        "modifiers": {"neoadjuvant_radiotherapy": False},
        "override_choice": "auto",
        "override_rationale": None,
        "optional_ph_demo_enabled": False,
    }
    r1 = isolated_client.post("/api/v1/baselines", json=payload)
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["schema_version"] == "1.0.0"
    assert b1["data_source"] == "synthetic"
    assert b1["clinical_use"] is False
    assert b1["risk_assessment"]["model_id"] == "adapted_prototype_7_item"
    assert b1["risk_assessment"]["clinical_validation"] is False
    assert b1["surveillance_configuration"]["primary_proposed_marker"] == "drain_fluid_amylase"
    assert b1["surveillance_configuration"]["optional_ph_demo"]["enabled"] is False

    # Edit creates a NEW immutable version rather than mutating v1
    payload["override_choice"] = "upgrade_moderate"
    payload["override_rationale"] = "Surgeon documentation note for v2"
    r2 = isolated_client.post("/api/v1/baselines", json=payload)
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["baseline_id"] != b1["baseline_id"]
    assert b2["version_number"] == b1["version_number"] + 1

    # Invalid override (blank rationale) fails cleanly with 422
    payload["override_rationale"] = "   "
    r_bad = isolated_client.post("/api/v1/baselines", json=payload)
    assert r_bad.status_code == 422

    # Check history preserved
    hist = isolated_client.get("/api/v1/baselines/CASE-A").json()
    assert len(hist["versions"]) >= 2
    assert hist["versions"][0]["baseline_id"] == b2["baseline_id"]


def test_prevention_and_evidence_endpoints(isolated_client):
    r_prev = isolated_client.get("/api/v1/prevention/topics")
    assert r_prev.status_code == 200
    data = r_prev.json()
    assert len(data["phases"]) == 3
    assert len(data["topics"]) == 9

    for t in data["topics"]:
        r_t = isolated_client.get(f"/api/v1/prevention/topics/{t['topic_id']}")
        assert r_t.status_code == 200

    r_ev = isolated_client.get("/api/v1/evidence?q=amylase")
    assert r_ev.status_code == 200
    assert r_ev.json()["count"] >= 2


def test_models_analytics_and_plots_endpoints(isolated_client):
    r_m = isolated_client.get("/api/v1/models/analytics")
    assert r_m.status_code == 200
    payload = r_m.json()
    assert payload["clinical_use"] is False
    assert payload["evaluation_scope"] == "synthetic_data_evaluation_only"
    assert payload["preoperative_baseline"]["auroc"] > 0
    assert payload["postoperative_baseline"]["auroc"] > 0
    assert len(payload["comparison_table"]) >= 1

    r_plot = isolated_client.get("/plots/roc_comparison.png")
    assert r_plot.status_code == 200
    assert r_plot.headers.get("content-type", "").startswith("image/")

    r_legacy = isolated_client.get("/legacy")
    assert r_legacy.status_code == 200


def test_symptoms_labs_bp_and_modified_dulk_persistence(isolated_client):
    ts = "2026-12-11T01:45:00+05:30"
    r_obs = isolated_client.post(
        "/api/v1/observations",
        json={
            "case_id": "CASE-A",
            "timestamp": ts,
            "worsening_condition": "no",
            "abdominal_pain_away_from_wound": "yes",
            "distension": "no",
            "clinician_concern": "yes",
            "clinical_concern_description": "Persistent mild pyrexia with focal guarding.",
            "modified_dulk_domains": {
                "clinical_condition": "no",
                "abdominal_pain_away_from_wound": "yes",
                "crp": "unknown",
                "respiratory_rate": "no",
            },
        },
    )
    assert r_obs.status_code == 201

    r_lab = isolated_client.post(
        "/api/v1/laboratories",
        json={
            "case_id": "CASE-A",
            "timestamp": ts,
            "crp_mg_l": 195.0,
            "deranged_labs": "yes",
            "deranged_labs_description": "Elevated C-Reactive Protein with mild leukocytosis.",
        },
    )
    assert r_lab.status_code == 201

    r_bp = isolated_client.post(
        "/api/v1/sensors/readings",
        json={
            "schema_version": "1.0.0",
            "packet_id": "EXAM-TEST-BP-1",
            "case_id": "CASE-A",
            "device_id": "MANUAL-EXAM-CASE-A",
            "timestamp": ts,
            "source": "manual_examination",
            "clinical_use": False,
            "systemic": {
                "heart_rate_bpm": 84.0,
                "spo2_percent": 98.0,
                "respiratory_rate_bpm": 18.0,
                "temperature_c": 37.3,
                "systolic_bp_mmhg": 120.0,
                "diastolic_bp_mmhg": 80.0,
            },
        },
    )
    assert r_bp.status_code == 200

    surv = isolated_client.get("/api/v1/surveillance/CASE-A").json()
    assert surv["clinical_observations"]["clinical_concern_description"] == "Persistent mild pyrexia with focal guarding."
    assert surv["laboratories"]["latest"]["deranged_labs"] == "yes"
    assert surv["laboratories"]["latest"]["deranged_labs_description"] == "Elevated C-Reactive Protein with mild leukocytosis."
    assert surv["secondary_systemic"]["blood_pressure"]["formatted"] == "120/80 mmHg"
    assert surv["modified_dulk"]["max_score"] == 4
    assert surv["modified_dulk"]["assessed_count"] == 3
    assert "crp" in surv["modified_dulk"]["missing_domains"]
