"""Tests for IoT data contract, derived indices, trends, drain bifurcation, and surveillance state machine."""
from __future__ import annotations

import math
from backend.services.quality import compute_derived_indices
from backend.services.trends import compute_metric_trend
from iot.simulator import generate_scenario_packet


def test_derived_indices_siri_plr_nlr_and_guards():
    ok = compute_derived_indices(neutrophils=8.0, lymphocytes=2.0, monocytes=0.5, platelets=240.0)
    assert ok["SIRI"]["status"] == "available" and ok["SIRI"]["value"] == 2.0
    assert ok["PLR"]["status"] == "available" and ok["PLR"]["value"] == 120.0
    assert ok["NLR"]["status"] == "available" and ok["NLR"]["value"] == 4.0

    # Zero denominator
    zero = compute_derived_indices(neutrophils=8.0, lymphocytes=0.0, monocytes=0.5, platelets=240.0)
    assert zero["SIRI"]["status"] == "unavailable"
    assert zero["PLR"]["status"] == "unavailable"
    assert zero["NLR"]["status"] == "unavailable"

    # Negative / nonfinite / mismatched units
    neg = compute_derived_indices(neutrophils=-1.0, lymphocytes=2.0, monocytes=0.5, platelets=240.0)
    assert neg["SIRI"]["status"] == "unavailable"

    nan_case = compute_derived_indices(neutrophils=math.nan, lymphocytes=2.0, monocytes=0.5, platelets=240.0)
    assert nan_case["SIRI"]["status"] == "unavailable"

    unit_bad = compute_derived_indices(
        neutrophils=8.0, lymphocytes=2.0, monocytes=0.5, platelets=240.0, cell_count_unit="cells/uL"
    )
    assert unit_bad["SIRI"]["status"] == "unavailable"
    assert "Mismatched unit" in unit_bad["SIRI"]["reason"]


def test_trends_zero_denominator_guard():
    tr = compute_metric_trend(
        "turbidity_relative",
        "relative_unit",
        [{"timestamp": "2026-12-10T08:00:00+05:30", "value": 0.25}],
        reference_value=0.0,
        reference_status="available",
    )
    assert tr["absolute_change"] == 0.25
    assert tr["percentage_change"] is None
    assert "zero" in tr["note"].lower()


def test_iot_packet_validation_dedup_mismatch_and_no_rgb_to_amylase(isolated_client):
    pkt = generate_scenario_packet(case_id="CASE-F", device_id="ESP32-SIM-F", scenario="optical_change", step=10, seed=42)
    r1 = isolated_client.post("/api/v1/sensors/readings", json=pkt)
    assert r1.status_code == 200
    assert r1.json()["status"] == "accepted"
    assert r1.json()["amylase_conversion_blocked"] is True

    # Duplicate packet_id -> idempotent ignore
    r_dup = isolated_client.post("/api/v1/sensors/readings", json=pkt)
    assert r_dup.status_code == 200
    assert r_dup.json()["status"] == "duplicate_ignored"

    # Device case_id mismatch -> 422
    pkt_mismatch = dict(pkt)
    pkt_mismatch["packet_id"] = "PKT-MISMATCH-1"
    pkt_mismatch["case_id"] = "CASE-A"
    r_mis = isolated_client.post("/api/v1/sensors/readings", json=pkt_mismatch)
    assert r_mis.status_code == 422

    # Invalid packet -> 422
    pkt_bad = generate_scenario_packet(case_id="CASE-A", device_id="ESP32-SIM-A", scenario="invalid_packet")
    r_bad = isolated_client.post("/api/v1/sensors/readings", json=pkt_bad)
    assert r_bad.status_code == 422

    # Verify CASE-F optical change does NOT populate amylase U/L
    surv_f = isolated_client.get("/api/v1/surveillance/CASE-F").json()
    assert surv_f["primary_amylase"]["activity_u_l"] is None
    assert surv_f["primary_amylase"]["assay_validated"] is False
    assert "Optical signal available" in surv_f["primary_amylase"]["display_message"]


def test_no_drain_and_incomplete_surveillance_governance(isolated_client):
    # CASE-D has no drain: local channels disabled/Not Applicable, systemic/labs/DULK active
    surv_d = isolated_client.get("/api/v1/surveillance/CASE-D").json()
    assert surv_d["drain_bifurcation"]["drain_present"] == "absent"
    assert surv_d["secondary_local"]["applicable"] is False
    assert surv_d["secondary_local"]["status"] == "not_applicable_no_drain"
    assert surv_d["primary_amylase"]["status"] == "not_applicable_no_drain"
    assert surv_d["modified_dulk"]["screening_positive"] is True
    assert surv_d["integrated_research_summary"]["leak_ruled_out_claim"] is False

    # CASE-E missing data: incomplete is not negative
    surv_e = isolated_client.get("/api/v1/surveillance/CASE-E").json()
    assert len(surv_e["modified_dulk"]["missing_domains"]) >= 2
    assert len(surv_e["integrated_research_summary"]["missing_gaps"]) >= 2
    assert surv_e["confirmed_diagnosis_generated"] is False
