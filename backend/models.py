"""Domain models and constants for AnastoSense."""
from __future__ import annotations

CLINICAL_DISCLAIMER = (
    "AnastoSense is an educational and research prototype for clinical decision-support "
    "exploration. It is not a validated medical device, autonomous diagnostic system or "
    "substitute for professional clinical judgement."
)

CHECKLIST_MODEL_ID = "adapted_prototype_7_item"
CHECKLIST_DISCLOSURE = "Adapted prototype, clinical validation pending; not Dekker's original score."

CHECKLIST_ITEM_LABELS = {
    "male_sex": "Male sex (+1 pt)",
    "bmi_ge_25": "BMI >= 25 kg/m^2 (+1 pt)",
    "anastomosis_lt_10cm": "Anastomosis < 10 cm from anal verge (+1 pt)",
    "cardiac_disease": "Cardiac disease: IHD, CCF, or treated arrhythmia (+1 pt)",
    "diabetes": "Diabetes mellitus (+1 pt)",
    "intraop_complications": "Intraoperative complications: bleeding > 200 mL, enterotomy, or technical difficulty (+1 pt)",
    "transfusion_gt_2": "Intraoperative blood transfusion > 2 units (+1 pt)",
}

NON_SCORED_MODIFIER_LABELS = {
    "neoadjuvant_radiotherapy": "Neoadjuvant radiotherapy",
    "operation_gt_3h": "Operation > 3h (prototype documentation flag; not established by McDermott)",
    "incomplete_doughnut_or_air_leak": "Incomplete stapler doughnut / positive air-leak test",
    "low_albumin": "Low albumin / nutritional concern (optional modifier)",
    "emergency_surgery": "Emergency surgery (optional modifier)",
    "contamination": "Operative field contamination (optional modifier)",
    "vasopressors": "Intraoperative vasopressors (optional modifier)",
    "perfusion_concern": "Anastomotic perfusion concern (optional modifier)",
    "tension_concern": "Anastomotic tension concern (optional modifier)",
}

UNVERIFIED_TIER_CLAIMS = {
    "low": {
        "range": "0-3",
        "label": "Low (Prototype Tier)",
        "color": "green",
        "unverified_audit_claim": "~3% supplied audit claim (unverified for this adapted checklist; not a patient probability)",
        "educational_diversion_context": "Educational diversion context only: routine diverting stoma generally avoided in low-risk profiles; diversion may mitigate leak consequences but cannot guarantee prevention.",
    },
    "moderate": {
        "range": "4-5",
        "label": "Moderate (Prototype Tier)",
        "color": "amber",
        "unverified_audit_claim": "~8% supplied audit claim (unverified for this adapted checklist; not a patient probability)",
        "educational_diversion_context": "Educational diversion context only: surgical teams often evaluate temporary diversion in moderate-risk distal anastomoses; no automated stoma recommendation is made.",
    },
    "high": {
        "range": "6-7",
        "label": "High (Prototype Tier)",
        "color": "red",
        "unverified_audit_claim": "~20% supplied audit claim (unverified for this adapted checklist; not a patient probability)",
        "educational_diversion_context": "Educational diversion context only: diverting stoma is discussed in literature to mitigate Grade C septic consequences, not to prevent leakage itself; clinical judgement governs.",
    },
    "incomplete": {
        "range": "Incomplete",
        "label": "Incomplete Assessment",
        "color": "slate",
        "unverified_audit_claim": "No final tier or unverified rate displayed while checklist items remain unknown.",
        "educational_diversion_context": "Complete all applicable 7 checklist fields to compute a prototype tier.",
    },
}
