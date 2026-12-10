"""IoT telemetry ingestion, device management, and deterministic simulator control routes."""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.database import db_transaction, get_connection
from backend.schemas import SensorPacketIn
from backend.services.quality import evaluate_packet_freshness
from backend.services.surveillance import build_surveillance_summary, record_surveillance_event
from iot.simulator import SCENARIOS, generate_scenario_packet


router = APIRouter(tags=["sensors"])


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


class SimulatorStepIn(BaseModel):
    case_id: str
    device_id: str = "ESP32-SIM-01"
    scenario: str = "stable"
    step: int = 0
    seed: int = 42
    enable_optional_ph: bool = False


class SimulatorControlIn(BaseModel):
    case_id: str
    device_id: str = "ESP32-SIM-01"
    action: Literal["disconnect", "reconnect", "reset"]


def ingest_sensor_packet(packet: SensorPacketIn) -> dict[str, Any]:
    """Validate, deduplicate, and store an IoT telemetry packet."""
    now_ts = _now_ist_iso()
    with db_transaction() as conn:
        patient = conn.execute(
            "SELECT 1 FROM demo_patients WHERE case_id = ?",
            (packet.case_id,),
        ).fetchone()
        if patient is None:
            raise HTTPException(status_code=422, detail=f"Case mismatch or unknown case_id '{packet.case_id}'.")

        surgery = conn.execute(
            "SELECT drain_present FROM surgeries WHERE case_id = ? ORDER BY updated_at DESC LIMIT 1",
            (packet.case_id,),
        ).fetchone()
        drain_present = surgery["drain_present"] if surgery else "unknown"

        device = conn.execute(
            "SELECT * FROM sensor_devices WHERE device_id = ?",
            (packet.device_id,),
        ).fetchone()
        if device is not None and device["case_id"] and device["case_id"] != packet.case_id:
            raise HTTPException(
                status_code=422,
                detail=f"Case mismatch: device '{packet.device_id}' is bound to '{device['case_id']}', not '{packet.case_id}'.",
            )

        dup = conn.execute(
            "SELECT reading_id FROM sensor_readings WHERE packet_id = ?",
            (packet.packet_id,),
        ).fetchone()
        if dup is not None:
            return {
                "status": "duplicate_ignored",
                "packet_id": packet.packet_id,
                "case_id": packet.case_id,
                "device_id": packet.device_id,
            }

        loc = packet.local
        rgb = loc.rgb
        sys_p = packet.systemic

        # Enforce drain_present == 'absent' -> ignore/null out local readings if hardware sent noise
        if drain_present == "absent":
            rgb_r = rgb_g = rgb_b = rgb_c = opt_raw = turb = wt = vol = ph_val = None
            quality_obj = {
                "systemic": packet.quality.systemic,
                "local": "not_applicable_no_drain",
                "amylase": "unavailable",
            }
        else:
            rgb_r, rgb_g, rgb_b, rgb_c = rgb.red, rgb.green, rgb.blue, rgb.clear
            opt_raw = loc.optical_intensity_raw
            turb = loc.turbidity_relative
            wt = loc.drain_weight_g
            vol = loc.drain_volume_ml
            ph_val = loc.ph
            # Never convert RGB to amylase U/L; keep quality honest
            quality_obj = {
                "systemic": packet.quality.systemic,
                "local": packet.quality.local,
                "amylase": "unavailable" if packet.amylase.activity_u_l is None else packet.quality.amylase,
            }

        channels = ["systemic"] if drain_present == "absent" else ["systemic", "optical_rgb", "turbidity", "load_cell"]
        prev_count = int(device["packet_count"]) if device is not None else 0

        if device is None:
            conn.execute(
                """
                INSERT INTO sensor_devices (
                    device_id, case_id, connection_status, last_packet_at, source,
                    packet_count, quality_json, last_error, channels_json, updated_at
                ) VALUES (?, ?, 'connected', ?, ?, 1, ?, NULL, ?, ?)
                """,
                (
                    packet.device_id,
                    packet.case_id,
                    packet.timestamp,
                    packet.source,
                    json.dumps(quality_obj),
                    json.dumps(channels),
                    now_ts,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE sensor_devices SET
                    case_id = ?, connection_status = 'connected', last_packet_at = ?,
                    source = ?, packet_count = ?, quality_json = ?, last_error = NULL,
                    channels_json = ?, updated_at = ?
                WHERE device_id = ?
                """,
                (
                    packet.case_id,
                    packet.timestamp,
                    packet.source,
                    prev_count + 1,
                    json.dumps(quality_obj),
                    json.dumps(channels),
                    now_ts,
                    packet.device_id,
                ),
            )

        conn.execute(
            """
            INSERT INTO sensor_readings (
                packet_id, schema_version, case_id, device_id, timestamp, source, clinical_use,
                heart_rate_bpm, spo2_percent, temperature_c, respiratory_rate_bpm,
                systolic_bp_mmhg, diastolic_bp_mmhg, urine_output_ml_hr, rgb_red, rgb_green, rgb_blue, rgb_clear,
                optical_intensity_raw, turbidity_relative, drain_weight_g, drain_volume_ml, ph,
                quality_json, raw_payload_json, received_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                packet.packet_id,
                packet.schema_version,
                packet.case_id,
                packet.device_id,
                packet.timestamp,
                packet.source,
                sys_p.heart_rate_bpm,
                sys_p.spo2_percent,
                sys_p.temperature_c,
                sys_p.respiratory_rate_bpm,
                sys_p.systolic_bp_mmhg,
                sys_p.diastolic_bp_mmhg,
                sys_p.urine_output_ml_hr,
                rgb_r,
                rgb_g,
                rgb_b,
                rgb_c,
                opt_raw,
                turb,
                wt,
                vol,
                ph_val,
                json.dumps(quality_obj),
                packet.model_dump_json(),
                now_ts,
            ),
        )

    return {
        "status": "accepted",
        "packet_id": packet.packet_id,
        "case_id": packet.case_id,
        "device_id": packet.device_id,
        "amylase_conversion_blocked": True,
        "freshness": evaluate_packet_freshness(packet.timestamp),
    }


@router.post("/sensors/readings")
def post_sensor_reading(packet: SensorPacketIn) -> dict[str, Any]:
    return ingest_sensor_packet(packet)


@router.post("/sensors/simulator/step")
def run_simulator_step(req: SimulatorStepIn) -> dict[str, Any]:
    if req.scenario not in SCENARIOS:
        raise HTTPException(status_code=422, detail=f"Unknown simulator scenario '{req.scenario}'.")

    conn = get_connection()
    try:
        surgery = conn.execute(
            "SELECT drain_present FROM surgeries WHERE case_id = ? ORDER BY updated_at DESC LIMIT 1",
            (req.case_id,),
        ).fetchone()
    finally:
        conn.close()
    if surgery is None:
        raise HTTPException(status_code=404, detail=f"Case '{req.case_id}' not found.")

    if req.scenario == "disconnect":
        now_ts = _now_ist_iso()
        with db_transaction() as conn:
            conn.execute(
                """
                INSERT INTO sensor_devices (device_id, case_id, connection_status, last_packet_at, source, packet_count, quality_json, last_error, channels_json, updated_at)
                VALUES (?, ?, 'disconnected', NULL, 'simulation', 0, ?, 'Simulated disconnect (no fabricated readings)', ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    connection_status = 'disconnected',
                    last_error = 'Simulated disconnect (no fabricated readings)',
                    updated_at = excluded.updated_at
                """,
                (
                    req.device_id,
                    req.case_id,
                    json.dumps({"systemic": "disconnected", "local": "disconnected", "amylase": "unavailable"}),
                    json.dumps(["systemic"]),
                    now_ts,
                ),
            )
        summary = build_surveillance_summary(req.case_id, optional_ph_enabled=req.enable_optional_ph)
        record_surveillance_event(req.case_id, summary)
        return {"status": "disconnected_simulated", "packet": None, "surveillance": summary}

    raw_pkt = generate_scenario_packet(
        case_id=req.case_id,
        device_id=req.device_id,
        scenario=req.scenario,
        step=req.step,
        seed=req.seed,
        drain_present=surgery["drain_present"],
        enable_optional_ph=req.enable_optional_ph,
    )

    # Validate via SensorPacketIn so invalid_packet scenario demonstrates strict contract rejection
    try:
        validated = SensorPacketIn(**raw_pkt)
    except Exception as exc:
        now_ts = _now_ist_iso()
        with db_transaction() as conn:
            conn.execute(
                """
                UPDATE sensor_devices SET last_error = ?, updated_at = ? WHERE device_id = ?
                """,
                (f"Rejected invalid packet: {exc}", now_ts, req.device_id),
            )
        raise HTTPException(status_code=422, detail=f"Contract rejected simulated invalid packet: {exc}") from exc

    ingest_res = ingest_sensor_packet(validated)

    # If fictional_amylase_available scenario, record a visibly simulated assay entry
    if req.scenario == "fictional_amylase_available" and validated.amylase.activity_u_l is not None:
        now_ts = _now_ist_iso()
        with db_transaction() as conn:
            conn.execute(
                """
                INSERT INTO assay_results (
                    assay_id, case_id, pod, timestamp, marker_name, activity_u_l,
                    status, assay_validated, calibration_verified, optical_signal_available,
                    source, quality, notes, created_at
                ) VALUES (?, ?, 3, ?, 'drain_fluid_amylase', ?, 'simulated_assay', 0, 0, 1, 'simulation', 'simulated_fictional', ?, ?)
                """,
                (
                    f"ASY-{req.case_id}-{req.step:04d}-{validated.packet_id[-4:]}",
                    req.case_id,
                    validated.timestamp,
                    validated.amylase.activity_u_l,
                    "Simulated fictional amylase assay stream (never from raw RGB; unvalidated).",
                    now_ts,
                ),
            )

    summary = build_surveillance_summary(req.case_id, optional_ph_enabled=req.enable_optional_ph)
    record_surveillance_event(req.case_id, summary)
    return {"status": ingest_res["status"], "packet": raw_pkt, "surveillance": summary}


@router.post("/sensors/simulator/control")
def control_simulator(req: SimulatorControlIn) -> dict[str, Any]:
    now_ts = _now_ist_iso()
    with db_transaction() as conn:
        if req.action == "disconnect":
            conn.execute(
                "UPDATE sensor_devices SET connection_status = 'disconnected', last_error = 'Operator paused / disconnected', updated_at = ? WHERE case_id = ?",
                (now_ts, req.case_id),
            )
        elif req.action == "reconnect":
            conn.execute(
                "UPDATE sensor_devices SET connection_status = 'connected', last_error = NULL, updated_at = ? WHERE case_id = ?",
                (now_ts, req.case_id),
            )
        elif req.action == "reset":
            conn.execute("DELETE FROM sensor_readings WHERE case_id = ?", (req.case_id,))
            conn.execute(
                "UPDATE sensor_devices SET connection_status = 'not_configured', last_packet_at = NULL, packet_count = 0, last_error = NULL, updated_at = ? WHERE case_id = ?",
                (now_ts, req.case_id),
            )
    return {"status": f"simulator_{req.action}", "case_id": req.case_id}


@router.get("/sensors/latest/{case_id}")
def get_latest_sensor(case_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM sensor_readings WHERE case_id = ? ORDER BY timestamp DESC, reading_id DESC LIMIT 1",
            (case_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return {"case_id": case_id, "reading": None, "freshness": "unavailable"}
    data = dict(row)
    data["quality"] = json.loads(data.pop("quality_json"))
    data["raw_payload"] = json.loads(data.pop("raw_payload_json"))
    data["freshness_info"] = evaluate_packet_freshness(data["timestamp"])
    return {"case_id": case_id, "reading": data}


@router.get("/sensors/history/{case_id}")
def get_sensor_history(case_id: str, limit: int = Query(default=50, ge=1, le=500)) -> dict[str, Any]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM sensor_readings WHERE case_id = ? ORDER BY timestamp DESC, reading_id DESC LIMIT ?",
            (case_id, limit),
        ).fetchall()
    finally:
        conn.close()
    readings = []
    for r in reversed(rows):
        d = dict(r)
        d["quality"] = json.loads(d.pop("quality_json"))
        d.pop("raw_payload_json", None)
        readings.append(d)
    return {"case_id": case_id, "count": len(readings), "readings": readings}


@router.get("/devices")
def list_devices() -> dict[str, Any]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM sensor_devices ORDER BY updated_at DESC").fetchall()
    finally:
        conn.close()
    devices = []
    for r in rows:
        d = dict(r)
        d["quality"] = json.loads(d.pop("quality_json") or "{}")
        d["channels"] = json.loads(d.pop("channels_json") or "[]")
        d["freshness"] = evaluate_packet_freshness(d["last_packet_at"])
        devices.append(d)
    return {"devices": devices, "count": len(devices)}


@router.get("/devices/{device_id}")
def get_device(device_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        r = conn.execute("SELECT * FROM sensor_devices WHERE device_id = ?", (device_id,)).fetchone()
    finally:
        conn.close()
    if r is None:
        raise HTTPException(status_code=404, detail=f"Device '{device_id}' not found.")
    d = dict(r)
    d["quality"] = json.loads(d.pop("quality_json") or "{}")
    d["channels"] = json.loads(d.pop("channels_json") or "[]")
    d["freshness"] = evaluate_packet_freshness(d["last_packet_at"])
    return d
