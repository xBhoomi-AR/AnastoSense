"""SQLite database setup, DDL schema, and transaction helpers for AnastoSense."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from backend.config import settings


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS demo_patients (
    case_id TEXT PRIMARY KEY,
    fictional_name TEXT NOT NULL,
    age INTEGER,
    sex TEXT CHECK (sex IN ('male', 'female', 'other', 'unknown') OR sex IS NULL),
    height_cm REAL,
    weight_kg REAL,
    bmi REAL,
    smoking TEXT DEFAULT 'unknown',
    diabetes TEXT DEFAULT 'unknown',
    cardiac_disease TEXT DEFAULT 'unknown',
    hypertension TEXT DEFAULT 'unknown',
    ckd TEXT DEFAULT 'unknown',
    ibd TEXT DEFAULT 'unknown',
    prior_abdominal_surgery TEXT DEFAULT 'unknown',
    radiotherapy TEXT DEFAULT 'unknown',
    steroids_immunosuppression TEXT DEFAULT 'unknown',
    asa_grade TEXT DEFAULT 'unknown',
    data_source TEXT NOT NULL DEFAULT 'synthetic',
    clinical_use INTEGER NOT NULL DEFAULT 0 CHECK (clinical_use = 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS surgeries (
    surgery_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    anastomosis_category TEXT CHECK (anastomosis_category IN ('colonic', 'rectal', 'unknown') OR anastomosis_category IS NULL),
    exact_site TEXT,
    urgency TEXT CHECK (urgency IN ('elective', 'emergency', 'unknown') OR urgency IS NULL),
    approach TEXT CHECK (approach IN ('open', 'laparoscopic', 'robotic', 'unknown') OR approach IS NULL),
    anastomotic_height_cm REAL,
    anastomotic_height_na INTEGER NOT NULL DEFAULT 0,
    surgery_datetime TEXT,
    diverting_stoma TEXT NOT NULL DEFAULT 'unknown' CHECK (diverting_stoma IN ('present', 'absent', 'unknown', 'na')),
    drain_present TEXT NOT NULL DEFAULT 'unknown' CHECK (drain_present IN ('present', 'absent', 'unknown')),
    operative_duration_min REAL,
    intraop_complications TEXT DEFAULT 'unknown',
    transfusion_units_gt2 TEXT DEFAULT 'unknown',
    incomplete_doughnut_or_air_leak TEXT DEFAULT 'unknown',
    low_albumin TEXT DEFAULT 'unknown',
    contamination TEXT DEFAULT 'unknown',
    vasopressors TEXT DEFAULT 'unknown',
    perfusion_concern TEXT DEFAULT 'unknown',
    tension_concern TEXT DEFAULT 'unknown',
    data_source TEXT NOT NULL DEFAULT 'synthetic',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_assessments (
    assessment_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    model_id TEXT NOT NULL DEFAULT 'adapted_prototype_7_item',
    clinical_validation INTEGER NOT NULL DEFAULT 0 CHECK (clinical_validation = 0),
    assessment_status TEXT NOT NULL CHECK (assessment_status IN ('incomplete', 'complete')),
    confirmed_positives INTEGER NOT NULL,
    min_possible_score INTEGER NOT NULL,
    max_possible_score INTEGER NOT NULL,
    maximum_score INTEGER NOT NULL DEFAULT 7,
    raw_score INTEGER,
    calculated_tier TEXT NOT NULL,
    effective_tier TEXT NOT NULL,
    items_json TEXT NOT NULL,
    modifiers_json TEXT NOT NULL,
    override_active INTEGER NOT NULL DEFAULT 0,
    override_choice TEXT NOT NULL DEFAULT 'auto',
    override_rationale TEXT,
    override_timestamp TEXT,
    current_version INTEGER NOT NULL DEFAULT 1,
    data_source TEXT NOT NULL DEFAULT 'synthetic',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_assessment_versions (
    version_id TEXT PRIMARY KEY,
    assessment_id TEXT NOT NULL REFERENCES risk_assessments(assessment_id) ON DELETE CASCADE,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS baseline_states (
    baseline_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    schema_version TEXT NOT NULL,
    assessment_status TEXT NOT NULL,
    calculated_tier TEXT NOT NULL,
    effective_tier TEXT NOT NULL,
    raw_score INTEGER,
    override_active INTEGER NOT NULL DEFAULT 0,
    drain_present TEXT NOT NULL,
    diverting_stoma TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    data_source TEXT NOT NULL DEFAULT 'synthetic',
    clinical_use INTEGER NOT NULL DEFAULT 0 CHECK (clinical_use = 0),
    locked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS laboratory_results (
    lab_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    pod INTEGER,
    timestamp TEXT NOT NULL,
    crp_mg_l REAL,
    wbc_10e9_l REAL,
    neutrophils_10e9_l REAL,
    lymphocytes_10e9_l REAL,
    monocytes_10e9_l REAL,
    platelets_10e9_l REAL,
    pct_ng_ml REAL,
    lactate_mmol_l REAL,
    creatinine_mg_dl REAL,
    albumin_g_dl REAL,
    hb_g_dl REAL,
    drain_amylase_u_l REAL,
    siri REAL,
    plr REAL,
    nlr REAL,
    derived_status_json TEXT,
    deranged_labs TEXT NOT NULL DEFAULT 'unknown',
    deranged_labs_description TEXT,
    source TEXT NOT NULL DEFAULT 'fictional_manual_lab',
    quality TEXT NOT NULL DEFAULT 'simulated',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clinical_observations (
    observation_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    pod INTEGER,
    timestamp TEXT NOT NULL,
    worsening_condition TEXT NOT NULL DEFAULT 'unknown',
    abdominal_pain_away_from_wound TEXT NOT NULL DEFAULT 'unknown',
    distension TEXT NOT NULL DEFAULT 'unknown',
    nausea_vomiting TEXT NOT NULL DEFAULT 'unknown',
    delayed_bowel_function TEXT NOT NULL DEFAULT 'unknown',
    oral_intake_tolerance TEXT NOT NULL DEFAULT 'unknown',
    clinician_concern TEXT NOT NULL DEFAULT 'unknown',
    clinical_concern_description TEXT,
    drain_appearance TEXT DEFAULT 'not_applicable',
    drain_character TEXT DEFAULT 'unknown',
    drain_odour TEXT DEFAULT 'unknown',
    visible_gas TEXT DEFAULT 'unknown',
    modified_dulk_domains_json TEXT,
    notes TEXT,
    source TEXT NOT NULL DEFAULT 'fictional_clinical_entry',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS imaging_reports (
    imaging_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    pod INTEGER,
    timestamp TEXT NOT NULL,
    modality TEXT NOT NULL DEFAULT 'CT Abdomen/Pelvis (Fictional)',
    report_status TEXT NOT NULL DEFAULT 'not_performed' CHECK (report_status IN ('not_performed', 'pending', 'report_available')),
    perianastomotic_collection TEXT NOT NULL DEFAULT 'not_reported',
    extraluminal_gas TEXT NOT NULL DEFAULT 'not_reported',
    contrast_extravasation TEXT NOT NULL DEFAULT 'not_reported',
    free_fluid TEXT NOT NULL DEFAULT 'not_reported',
    radiologist_impression TEXT,
    source TEXT NOT NULL DEFAULT 'fictional_imaging_report',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sensor_devices (
    device_id TEXT PRIMARY KEY,
    case_id TEXT REFERENCES demo_patients(case_id) ON DELETE SET NULL,
    connection_status TEXT NOT NULL DEFAULT 'not_configured',
    last_packet_at TEXT,
    source TEXT NOT NULL DEFAULT 'simulation',
    packet_count INTEGER NOT NULL DEFAULT 0,
    quality_json TEXT,
    last_error TEXT,
    channels_json TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sensor_readings (
    reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
    packet_id TEXT NOT NULL UNIQUE,
    schema_version TEXT NOT NULL,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    device_id TEXT NOT NULL REFERENCES sensor_devices(device_id) ON DELETE CASCADE,
    timestamp TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'simulation',
    clinical_use INTEGER NOT NULL DEFAULT 0 CHECK (clinical_use = 0),
    heart_rate_bpm REAL,
    spo2_percent REAL,
    temperature_c REAL,
    respiratory_rate_bpm REAL,
    systolic_bp_mmhg REAL,
    diastolic_bp_mmhg REAL,
    urine_output_ml_hr REAL,
    rgb_red REAL,
    rgb_green REAL,
    rgb_blue REAL,
    rgb_clear REAL,
    optical_intensity_raw REAL,
    turbidity_relative REAL,
    drain_weight_g REAL,
    drain_volume_ml REAL,
    ph REAL,
    quality_json TEXT NOT NULL,
    raw_payload_json TEXT NOT NULL,
    received_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assay_results (
    assay_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    pod INTEGER,
    timestamp TEXT NOT NULL,
    marker_name TEXT NOT NULL DEFAULT 'drain_fluid_amylase',
    activity_u_l REAL,
    status TEXT NOT NULL CHECK (status IN ('unavailable', 'fictional_manual_lab', 'simulated_assay', 'mock_optical', 'future_validated_interface_disabled')),
    assay_validated INTEGER NOT NULL DEFAULT 0 CHECK (assay_validated = 0),
    calibration_verified INTEGER NOT NULL DEFAULT 0 CHECK (calibration_verified = 0),
    optical_signal_available INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'simulation',
    quality TEXT NOT NULL DEFAULT 'unavailable',
    notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS measurement_references (
    reference_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    pod INTEGER NOT NULL DEFAULT 1,
    reference_status TEXT NOT NULL DEFAULT 'pending' CHECK (reference_status IN ('pending', 'available', 'invalid', 'na')),
    source TEXT NOT NULL DEFAULT 'simulation',
    device_id TEXT,
    metrics_json TEXT NOT NULL,
    established_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS surveillance_events (
    event_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES demo_patients(case_id) ON DELETE CASCADE,
    timestamp TEXT NOT NULL,
    state_level TEXT NOT NULL CHECK (state_level IN ('grey_insufficient', 'green_stable_demo', 'amber_change_detected_demo', 'red_high_concern_demo')),
    event_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    contributors_json TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'synthetic_state_machine'
);

CREATE TABLE IF NOT EXISTS evidence_references (
    reference_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    authors TEXT,
    journal TEXT,
    year INTEGER,
    study_design TEXT NOT NULL,
    population TEXT,
    key_finding TEXT,
    limitation TEXT,
    url TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    phase TEXT,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT,
    action TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT 'system',
    details_json TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_surgeries_case ON surgeries(case_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_risk_case ON risk_assessments(case_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_risk_versions_case ON risk_assessment_versions(case_id, version_number);
CREATE INDEX IF NOT EXISTS idx_baselines_case_time ON baseline_states(case_id, locked_at);
CREATE INDEX IF NOT EXISTS idx_labs_case_time ON laboratory_results(case_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_obs_case_time ON clinical_observations(case_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_img_case_time ON imaging_reports(case_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_readings_case_time ON sensor_readings(case_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_assays_case_time ON assay_results(case_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_refs_case ON measurement_references(case_id, pod);
CREATE INDEX IF NOT EXISTS idx_events_case_time ON surveillance_events(case_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_case_time ON audit_events(case_id, created_at);
"""


def get_db_path() -> Path:
    return Path(settings.db_path)


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_transaction(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        migrations = (
            ("sensor_readings", "diastolic_bp_mmhg", "REAL"),
            ("laboratory_results", "deranged_labs", "TEXT NOT NULL DEFAULT 'unknown'"),
            ("laboratory_results", "deranged_labs_description", "TEXT"),
            ("clinical_observations", "clinical_concern_description", "TEXT"),
        )
        for table, column, col_def in migrations:
            existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
        conn.commit()
    finally:
        conn.close()
