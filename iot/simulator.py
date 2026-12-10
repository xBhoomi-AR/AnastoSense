"""Deterministic Python IoT packet simulator for AnastoSense."""
from __future__ import annotations

import argparse
import hashlib
import math
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx


SCENARIOS = [
    "stable",
    "optical_change",
    "turbidity_change",
    "output_change",
    "systemic_change",
    "combined_change",
    "fictional_amylase_available",
    "fictional_amylase_unavailable",
    "no_drain",
    "disconnect",
    "stale",
    "invalid_packet",
    "reconnect",
]


def _ist_now_offset(seconds_offset: int = 0) -> str:
    ist = timezone(timedelta(hours=5, minutes=30))
    dt = datetime.now(ist) + timedelta(seconds=seconds_offset)
    return dt.isoformat(timespec="seconds")


def generate_scenario_packet(
    case_id: str,
    device_id: str = "ESP32-SIM-01",
    scenario: str = "stable",
    step: int = 0,
    seed: int = 42,
    drain_present: str = "present",
    enable_optional_ph: bool = False,
) -> dict[str, Any]:
    """Generate a deterministic simulated telemetry packet (or special test event)."""
    if scenario not in SCENARIOS:
        raise ValueError(f"Unsupported simulator scenario: {scenario}")

    seed_input = f"{seed}:{case_id}:{scenario}:{step}".encode("utf-8")
    local_seed = int(hashlib.sha256(seed_input).hexdigest()[:12], 16)
    rng = random.Random(local_seed)

    packet_id = f"PKT-{case_id}-{scenario[:6].upper()}-{seed}-{step:04d}-{local_seed % 10000:04d}"
    ts = _ist_now_offset(0)

    if scenario == "stale":
        ts = _ist_now_offset(-1800)  # 30 minutes old -> stale

    if scenario == "invalid_packet":
        return {
            "schema_version": "9.9.9",
            "packet_id": packet_id,
            "case_id": case_id,
            "device_id": device_id,
            "timestamp": "not-a-timestamp",
            "source": "simulation",
            "clinical_use": False,
            "systemic": {"heart_rate_bpm": -5},
            "local": {},
            "amylase": {"activity_u_l": None, "assay_validated": False, "calibration_verified": False, "status": "unavailable"},
            "quality": {"systemic": "invalid", "local": "invalid", "amylase": "unavailable"},
        }

    # Baseline simulated physiology
    hr = 76.0 + rng.uniform(-2.5, 2.5)
    spo2 = 98.0 + rng.uniform(-0.6, 0.5)
    temp = 36.8 + rng.uniform(-0.15, 0.15)
    rr = 15.0 + rng.uniform(-1.0, 1.0)
    sbp = 122.0 + rng.uniform(-4.0, 4.0)
    dbp = 78.0 + rng.uniform(-3.0, 3.0)

    # Baseline optical / output
    red, green, blue, clear = 1420.0, 1510.0, 1280.0, 4210.0
    turbidity = 0.13 + rng.uniform(-0.02, 0.02)
    vol = 58.0 + step * 1.5 + rng.uniform(-1.0, 1.0)
    weight = round(vol * 1.02, 2)  # Documented mock saline conversion 1.02 g/mL
    ph_val = round(7.34 + rng.uniform(-0.02, 0.02), 2) if enable_optional_ph else None

    amylase_u_l: float | None = None
    amylase_status = "unavailable"
    amylase_quality = "unavailable"

    if scenario in {"systemic_change", "combined_change"}:
        hr = 104.0 + min(step * 1.8, 16.0) + rng.uniform(-1.5, 1.5)
        spo2 = 94.5 - min(step * 0.3, 2.0) + rng.uniform(-0.3, 0.3)
        temp = 38.2 + min(step * 0.08, 0.7) + rng.uniform(-0.05, 0.05)
        rr = 22.0 + min(step * 0.5, 4.0)
        sbp = 100.0 - min(step * 2.0, 10.0) + rng.uniform(-2.0, 2.0)
        dbp = 64.0 - min(step * 1.0, 6.0) + rng.uniform(-2.0, 2.0)

    if scenario in {"optical_change", "combined_change"}:
        shift = min(step * 180.0, 1400.0)
        red = 1650.0 + shift * 0.35 + rng.uniform(-20, 20)
        green = 1220.0 - shift * 0.3 + rng.uniform(-20, 20)
        blue = 860.0 - shift * 0.25 + rng.uniform(-20, 20)
        clear = max(1450.0, 3730.0 - shift + rng.uniform(-30, 30))
        amylase_status = "mock_optical"

    if scenario in {"turbidity_change", "combined_change"}:
        turbidity = min(0.92, 0.36 + step * 0.07 + rng.uniform(-0.02, 0.02))

    if scenario in {"output_change", "combined_change"}:
        vol = 135.0 + step * 14.0 + rng.uniform(-3.0, 3.0)
        weight = round(vol * 1.03, 2)

    if enable_optional_ph and scenario in {"optical_change", "combined_change"}:
        ph_val = round(max(6.75, 7.12 - step * 0.04), 2)

    if scenario == "fictional_amylase_available":
        amylase_u_l = round(890.0 + step * 55.0 + rng.uniform(-15, 15), 1)
        amylase_status = "simulated_assay"
        amylase_quality = "simulated_fictional"
        # Also show mild optical drift in combined demo
        clear = max(1800.0, 3400.0 - step * 120.0)
        turbidity = min(0.85, 0.38 + step * 0.05)

    if scenario == "fictional_amylase_unavailable":
        amylase_u_l = None
        amylase_status = "unavailable"
        amylase_quality = "unavailable"

    no_drain_mode = drain_present == "absent" or scenario == "no_drain"
    if no_drain_mode:
        local_payload = {
            "rgb": {"red": None, "green": None, "blue": None, "clear": None},
            "optical_intensity_raw": None,
            "turbidity_relative": None,
            "drain_weight_g": None,
            "drain_volume_ml": None,
            "ph": None,
        }
        local_quality = "not_applicable_no_drain"
    else:
        local_payload = {
            "rgb": {
                "red": round(red, 1),
                "green": round(green, 1),
                "blue": round(blue, 1),
                "clear": round(clear, 1),
            },
            "optical_intensity_raw": round(clear, 1),
            "turbidity_relative": round(max(0.0, turbidity), 3),
            "drain_weight_g": round(max(0.0, weight), 2),
            "drain_volume_ml": round(max(0.0, vol), 2),
            "ph": ph_val,
        }
        local_quality = "simulated"

    return {
        "schema_version": "1.0.0",
        "packet_id": packet_id,
        "case_id": case_id,
        "device_id": device_id,
        "timestamp": ts,
        "source": "simulation",
        "clinical_use": False,
        "systemic": {
            "heart_rate_bpm": round(hr, 1),
            "spo2_percent": round(min(100.0, max(70.0, spo2)), 1),
            "temperature_c": round(temp, 2),
            "respiratory_rate_bpm": round(rr, 1),
            "systolic_bp_mmhg": round(sbp, 0),
            "diastolic_bp_mmhg": round(dbp, 0),
        },
        "local": local_payload,
        "amylase": {
            "activity_u_l": amylase_u_l,
            "assay_validated": False,
            "calibration_verified": False,
            "status": amylase_status,
        },
        "quality": {
            "systemic": "simulated",
            "local": local_quality,
            "amylase": amylase_quality,
        },
    }


def run_cli_stream(
    base_url: str,
    case_id: str,
    device_id: str,
    scenario: str,
    interval: float,
    count: int,
    seed: int,
) -> None:
    """Stream simulated packets over HTTP to FastAPI."""
    endpoint = f"{base_url.rstrip('/')}/api/v1/sensors/readings"
    with httpx.Client(timeout=10.0) as client:
        for step in range(count):
            if scenario == "disconnect":
                print(f"[step {step}] Simulating disconnect (no packet emitted).")
                time.sleep(interval)
                continue
            packet = generate_scenario_packet(
                case_id=case_id,
                device_id=device_id,
                scenario=scenario,
                step=step,
                seed=seed,
            )
            resp = client.post(endpoint, json=packet)
            print(f"[step {step}] POST {endpoint} -> {resp.status_code}: {resp.text[:200]}")
            if step < count - 1:
                time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AnastoSense deterministic IoT simulator.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--case-id", default="CASE-A")
    parser.add_argument("--device-id", default="ESP32-SIM-01")
    parser.add_argument("--scenario", default="stable", choices=SCENARIOS)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run_cli_stream(
        base_url=args.url,
        case_id=args.case_id,
        device_id=args.device_id,
        scenario=args.scenario,
        interval=args.interval,
        count=args.count,
        seed=args.seed,
    )
