"""Pydantic schemas for AnastoSense API contracts and validation."""
from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator


TriStateValue = Literal["yes", "no", "unknown", "na"]
PresenceState = Literal["present", "absent", "unknown", "na"]
DrainState = Literal["present", "absent", "unknown"]
ImagingFinding = Literal["present", "absent", "indeterminate", "not_reported"]
ImagingStatus = Literal["not_performed", "pending", "report_available"]
OverrideChoice = Literal["auto", "upgrade_moderate", "upgrade_high"]
AssayStatus = Literal[
    "unavailable",
    "fictional_manual_lab",
    "simulated_assay",
    "mock_optical",
    "future_validated_interface_disabled",
]


def _validate_finite(val: float | None) -> float | None:
    if val is not None and not math.isfinite(val):
        raise ValueError("Value must be finite (not NaN or Inf)")
    return val


def _validate_iso_timestamp(ts: str) -> str:
    try:
        datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Malformed ISO-8601 timestamp: {ts}") from exc
    return ts


class PatientProfileIn(BaseModel):
    case_id: str = Field(..., min_length=1, max_length=64)
    fictional_name: str = Field(..., min_length=1, max_length=120)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female", "other", "unknown"] | None = "unknown"
    height_cm: float | None = Field(default=None, gt=30, lt=260)
    weight_kg: float | None = Field(default=None, gt=10, lt=400)
    bmi: float | None = Field(default=None, gt=5, lt=120)
    smoking: TriStateValue = "unknown"
    diabetes: TriStateValue = "unknown"
    cardiac_disease: TriStateValue = "unknown"
    hypertension: TriStateValue = "unknown"
    ckd: TriStateValue = "unknown"
    ibd: TriStateValue = "unknown"
    prior_abdominal_surgery: TriStateValue = "unknown"
    radiotherapy: TriStateValue = "unknown"
    steroids_immunosuppression: TriStateValue = "unknown"
    asa_grade: Literal["I", "II", "III", "IV", "V", "unknown"] = "unknown"
    data_source: Literal["synthetic"] = "synthetic"
    clinical_use: Literal[False] = False

    @model_validator(mode="after")
    def compute_bmi_if_possible(self) -> "PatientProfileIn":
        if self.height_cm and self.weight_kg and self.bmi is None:
            height_m = self.height_cm / 100.0
            self.bmi = round(self.weight_kg / (height_m * height_m), 2)
        return self


class SurgeryProfileIn(BaseModel):
    anastomosis_category: Literal["colonic", "rectal", "unknown"] = "unknown"
    exact_site: str | None = Field(default=None, max_length=120)
    urgency: Literal["elective", "emergency", "unknown"] = "unknown"
    approach: Literal["open", "laparoscopic", "robotic", "unknown"] = "unknown"
    anastomotic_height_cm: float | None = Field(default=None, ge=0, le=60)
    anastomotic_height_na: bool = False
    surgery_datetime: str | None = None
    diverting_stoma: PresenceState = "unknown"
    drain_present: DrainState = "unknown"
    operative_duration_min: float | None = Field(default=None, ge=0, le=1440)
    intraop_complications: TriStateValue = "unknown"
    transfusion_units_gt2: TriStateValue = "unknown"
    incomplete_doughnut_or_air_leak: TriStateValue = "unknown"
    low_albumin: TriStateValue = "unknown"
    contamination: TriStateValue = "unknown"
    vasopressors: TriStateValue = "unknown"
    perfusion_concern: TriStateValue = "unknown"
    tension_concern: TriStateValue = "unknown"


class CaseCreateIn(BaseModel):
    patient: PatientProfileIn
    surgery: SurgeryProfileIn


class CasePatchIn(BaseModel):
    patient: dict[str, Any] | None = None
    surgery: dict[str, Any] | None = None


class ChecklistItemsIn(BaseModel):
    male_sex: TriStateValue = "unknown"
    bmi_ge_25: TriStateValue = "unknown"
    anastomosis_lt_10cm: TriStateValue = "unknown"
    cardiac_disease: TriStateValue = "unknown"
    diabetes: TriStateValue = "unknown"
    intraop_complications: TriStateValue = "unknown"
    transfusion_gt_2: TriStateValue = "unknown"


class NonScoredModifiersIn(BaseModel):
    neoadjuvant_radiotherapy: bool = False
    operation_gt_3h: bool = False
    incomplete_doughnut_or_air_leak: bool = False
    low_albumin: bool = False
    emergency_surgery: bool = False
    contamination: bool = False
    vasopressors: bool = False
    perfusion_concern: bool = False
    tension_concern: bool = False


class ChecklistEvaluateIn(BaseModel):
    case_id: str | None = None
    items: ChecklistItemsIn
    modifiers: NonScoredModifiersIn = Field(default_factory=NonScoredModifiersIn)
    override_choice: OverrideChoice = "auto"
    override_rationale: str | None = None
    save_to_db: bool = True


class ChecklistEvaluateOut(BaseModel):
    model_id: str = "adapted_prototype_7_item"
    clinical_validation: Literal[False] = False
    disclosure: str
    assessment_status: Literal["incomplete", "complete"]
    assessed_count: int
    applicable_count: int
    unknown_count: int
    na_count: int
    confirmed_positives: int
    min_possible_score: int
    max_possible_score: int
    maximum_score: int = 7
    raw_score: int | None
    calculated_tier: Literal["low", "moderate", "high", "incomplete"]
    effective_tier: Literal["low", "moderate", "high", "incomplete"]
    tier_metadata: dict[str, Any]
    items: dict[str, TriStateValue]
    modifiers: dict[str, bool]
    clinical_modifier_advisory: bool
    modifier_advisory_notes: list[str]
    override_active: bool
    override_choice: OverrideChoice
    override_rationale: str | None
    override_timestamp: str | None
    override_blocked_reason: str | None = None
    version_number: int | None = None


class PreopMLRequest(BaseModel):
    case_id: str | None = None
    age: float | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female", "other", "unknown"] = "unknown"
    bmi: float | None = Field(default=None, gt=5, lt=120)
    smoking: TriStateValue = "unknown"
    diabetes: TriStateValue = "unknown"
    cardiac_disease: TriStateValue = "unknown"
    ckd: TriStateValue = "unknown"
    asa_grade: Literal["I", "II", "III", "IV", "V", "unknown"] = "unknown"
    albumin_g_dl: float | None = Field(default=None, ge=0.5, le=8.0)
    hb_g_dl: float | None = Field(default=None, ge=2.0, le=22.0)
    crp_mg_l: float | None = Field(default=None, ge=0.0, le=600.0)
    urgency: Literal["elective", "emergency", "unknown"] = "unknown"
    location: Literal["colonic", "rectal", "unknown"] = "unknown"
    radiotherapy: TriStateValue = "unknown"


class PostopMLRequest(BaseModel):
    case_id: str | None = None
    age: float | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female", "other", "unknown"] = "unknown"
    bmi: float | None = Field(default=None, gt=5, lt=120)
    smoking: TriStateValue = "unknown"
    diabetes: TriStateValue = "unknown"
    cardiac_disease: TriStateValue = "unknown"
    ckd: TriStateValue = "unknown"
    asa_grade: Literal["I", "II", "III", "IV", "V", "unknown"] = "unknown"
    urgency: Literal["elective", "emergency", "unknown"] = "unknown"
    actual_location: Literal["colonic", "rectal", "unknown"] = "unknown"
    duration_min: float | None = Field(default=None, ge=0, le=1440)
    intraop_complications: TriStateValue = "unknown"
    transfusion_gt_2: TriStateValue = "unknown"
    pod: int | None = Field(default=None, ge=0, le=30)
    crp_mg_l: float | None = Field(default=None, ge=0.0, le=600.0)
    wbc_10e9_l: float | None = Field(default=None, ge=0.0, le=100.0)
    neutrophils_10e9_l: float | None = Field(default=None, ge=0.0, le=100.0)
    lymphocytes_10e9_l: float | None = Field(default=None, ge=0.0, le=100.0)
    monocytes_10e9_l: float | None = Field(default=None, ge=0.0, le=100.0)
    platelets_10e9_l: float | None = Field(default=None, ge=0.0, le=2000.0)
    pct_ng_ml: float | None = Field(default=None, ge=0.0, le=200.0)
    lactate_mmol_l: float | None = Field(default=None, ge=0.0, le=30.0)
    creatinine_mg_dl: float | None = Field(default=None, ge=0.0, le=25.0)
    albumin_g_dl: float | None = Field(default=None, ge=0.5, le=8.0)


class BaselineLockIn(BaseModel):
    case_id: str
    items: ChecklistItemsIn
    modifiers: NonScoredModifiersIn = Field(default_factory=NonScoredModifiersIn)
    override_choice: OverrideChoice = "auto"
    override_rationale: str | None = None
    optional_ph_demo_enabled: bool = False


class MeasurementReferenceIn(BaseModel):
    case_id: str
    pod: int = Field(default=1, ge=0, le=30)
    reference_status: Literal["pending", "available", "invalid", "na"] = "available"
    source: str = "simulation"
    device_id: str | None = None
    metrics: dict[str, float | None]


class RGBChannels(BaseModel):
    red: float | None = None
    green: float | None = None
    blue: float | None = None
    clear: float | None = None

    @field_validator("red", "green", "blue", "clear")
    @classmethod
    def check_finite_nonneg(cls, v: float | None) -> float | None:
        if v is not None:
            _validate_finite(v)
            if v < 0:
                raise ValueError("RGB/clear counts cannot be negative")
        return v


class SystemicPayload(BaseModel):
    heart_rate_bpm: float | None = None
    spo2_percent: float | None = None
    temperature_c: float | None = None
    respiratory_rate_bpm: float | None = None
    systolic_bp_mmhg: float | None = None
    diastolic_bp_mmhg: float | None = None
    urine_output_ml_hr: float | None = None

    @field_validator("*")
    @classmethod
    def check_finite(cls, v: float | None) -> float | None:
        return _validate_finite(v)


class LocalPayload(BaseModel):
    rgb: RGBChannels = Field(default_factory=RGBChannels)
    optical_intensity_raw: float | None = None
    turbidity_relative: float | None = None
    drain_weight_g: float | None = None
    drain_volume_ml: float | None = None
    ph: float | None = None

    @field_validator("optical_intensity_raw", "turbidity_relative", "drain_weight_g", "drain_volume_ml", "ph")
    @classmethod
    def check_finite(cls, v: float | None) -> float | None:
        return _validate_finite(v)


class AmylasePayload(BaseModel):
    activity_u_l: float | None = None
    assay_validated: Literal[False] = False
    calibration_verified: Literal[False] = False
    status: AssayStatus = "unavailable"

    @field_validator("activity_u_l")
    @classmethod
    def check_finite(cls, v: float | None) -> float | None:
        if v is not None:
            _validate_finite(v)
            if v < 0:
                raise ValueError("Amylase activity cannot be negative")
        return v


class QualityPayload(BaseModel):
    systemic: str = "simulated"
    local: str = "simulated"
    amylase: str = "unavailable"


class SensorPacketIn(BaseModel):
    schema_version: str = Field(..., min_length=1)
    packet_id: str = Field(..., min_length=1, max_length=128)
    case_id: str = Field(..., min_length=1, max_length=64)
    device_id: str = Field(..., min_length=1, max_length=64)
    timestamp: str
    source: Literal["simulation", "mock_hardware", "manual_examination"] = "simulation"
    clinical_use: Literal[False] = False
    systemic: SystemicPayload = Field(default_factory=SystemicPayload)
    local: LocalPayload = Field(default_factory=LocalPayload)
    amylase: AmylasePayload = Field(default_factory=AmylasePayload)
    quality: QualityPayload = Field(default_factory=QualityPayload)

    @field_validator("timestamp")
    @classmethod
    def validate_ts(cls, v: str) -> str:
        return _validate_iso_timestamp(v)

    @field_validator("schema_version")
    @classmethod
    def validate_version(cls, v: str) -> str:
        if v not in {"1.0.0", "1.0"}:
            raise ValueError(f"Unsupported schema_version: {v}")
        return v


class LaboratoryResultIn(BaseModel):
    case_id: str
    pod: int | None = Field(default=None, ge=0, le=30)
    timestamp: str
    crp_mg_l: float | None = Field(default=None, ge=0)
    wbc_10e9_l: float | None = Field(default=None, ge=0)
    neutrophils_10e9_l: float | None = Field(default=None, ge=0)
    lymphocytes_10e9_l: float | None = Field(default=None, ge=0)
    monocytes_10e9_l: float | None = Field(default=None, ge=0)
    platelets_10e9_l: float | None = Field(default=None, ge=0)
    pct_ng_ml: float | None = Field(default=None, ge=0)
    lactate_mmol_l: float | None = Field(default=None, ge=0)
    creatinine_mg_dl: float | None = Field(default=None, ge=0)
    albumin_g_dl: float | None = Field(default=None, ge=0)
    hb_g_dl: float | None = Field(default=None, ge=0)
    drain_amylase_u_l: float | None = Field(default=None, ge=0)
    cell_count_unit: Literal["10^9/L", "cells/uL"] = "10^9/L"
    deranged_labs: TriStateValue = "unknown"
    deranged_labs_description: str | None = None
    source: str = "fictional_manual_lab"
    quality: str = "simulated"

    @field_validator("timestamp")
    @classmethod
    def check_ts(cls, v: str) -> str:
        return _validate_iso_timestamp(v)

    @field_validator(
        "crp_mg_l", "wbc_10e9_l", "neutrophils_10e9_l", "lymphocytes_10e9_l",
        "monocytes_10e9_l", "platelets_10e9_l", "pct_ng_ml", "lactate_mmol_l",
        "creatinine_mg_dl", "albumin_g_dl", "hb_g_dl", "drain_amylase_u_l",
    )
    @classmethod
    def check_finite_vals(cls, v: float | None) -> float | None:
        return _validate_finite(v)


class ClinicalObservationIn(BaseModel):
    case_id: str
    pod: int | None = Field(default=None, ge=0, le=30)
    timestamp: str
    worsening_condition: TriStateValue = "unknown"
    abdominal_pain_away_from_wound: TriStateValue = "unknown"
    distension: TriStateValue = "unknown"
    nausea_vomiting: TriStateValue = "unknown"
    delayed_bowel_function: TriStateValue = "unknown"
    oral_intake_tolerance: Literal["tolerating", "poor", "intolerant", "unknown", "na"] = "unknown"
    clinician_concern: TriStateValue = "unknown"
    clinical_concern_description: str | None = None
    drain_appearance: str = "not_applicable"
    drain_character: str = "unknown"
    drain_odour: str = "unknown"
    visible_gas: TriStateValue = "unknown"
    modified_dulk_domains: dict[str, TriStateValue] | None = None
    notes: str | None = None
    source: str = "fictional_clinical_entry"

    @field_validator("timestamp")
    @classmethod
    def check_ts(cls, v: str) -> str:
        return _validate_iso_timestamp(v)


class ImagingReportIn(BaseModel):
    case_id: str
    pod: int | None = Field(default=None, ge=0, le=30)
    timestamp: str
    modality: str = "CT Abdomen/Pelvis (Fictional)"
    report_status: ImagingStatus = "not_performed"
    perianastomotic_collection: ImagingFinding = "not_reported"
    extraluminal_gas: ImagingFinding = "not_reported"
    contrast_extravasation: ImagingFinding = "not_reported"
    free_fluid: ImagingFinding = "not_reported"
    radiologist_impression: str | None = None
    source: str = "fictional_imaging_report"

    @field_validator("timestamp")
    @classmethod
    def check_ts(cls, v: str) -> str:
        return _validate_iso_timestamp(v)


class AssayResultIn(BaseModel):
    case_id: str
    pod: int | None = Field(default=None, ge=0, le=30)
    timestamp: str
    marker_name: Literal["drain_fluid_amylase"] = "drain_fluid_amylase"
    activity_u_l: float | None = Field(default=None, ge=0)
    status: AssayStatus = "unavailable"
    assay_validated: Literal[False] = False
    calibration_verified: Literal[False] = False
    optical_signal_available: bool = False
    source: str = "simulation"
    quality: str = "unavailable"
    notes: str | None = None

    @field_validator("timestamp")
    @classmethod
    def check_ts(cls, v: str) -> str:
        return _validate_iso_timestamp(v)

    @field_validator("activity_u_l")
    @classmethod
    def check_finite_act(cls, v: float | None) -> float | None:
        return _validate_finite(v)
