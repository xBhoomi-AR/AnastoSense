"""Deterministic synthetic colorectal perioperative dataset generator.

Generates synthetic patient cohorts with realistic missingness and strict separation
between preoperative and postoperative feature snapshots (no future outcome leakage).
"""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd


ML_DIR = Path(__file__).resolve().parent
DATASETS_DIR = ML_DIR / "datasets"


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def _inject_missing(arr: np.ndarray, rate: float, rng: np.random.Generator) -> np.ndarray:
    out = arr.astype(float, copy=True)
    mask = rng.random(len(out)) < rate
    out[mask] = np.nan
    return out


def generate_synthetic_datasets(seed: int = 42, n_patients: int = 1200) -> tuple[Path, Path]:
    rng = np.random.default_rng(seed)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)

    patient_ids = [f"SYN-{i:04d}" for i in range(1, n_patients + 1)]
    age = np.clip(rng.normal(63.0, 11.5, n_patients), 22, 90).round(0)
    sex = rng.choice(["male", "female"], size=n_patients, p=[0.56, 0.44])
    bmi = np.clip(rng.normal(25.8, 4.3, n_patients), 16.5, 44.0).round(2)
    smoking = rng.choice(["yes", "no"], size=n_patients, p=[0.24, 0.76])
    diabetes = rng.choice(["yes", "no"], size=n_patients, p=[0.20, 0.80])
    cardiac_disease = rng.choice(["yes", "no"], size=n_patients, p=[0.18, 0.82])
    ckd = rng.choice(["yes", "no"], size=n_patients, p=[0.10, 0.90])
    asa_grade = rng.choice(["I", "II", "III", "IV"], size=n_patients, p=[0.12, 0.50, 0.32, 0.06])
    urgency = rng.choice(["elective", "emergency"], size=n_patients, p=[0.84, 0.16])
    location = rng.choice(["colonic", "rectal"], size=n_patients, p=[0.54, 0.46])
    radiotherapy = np.where(
        location == "rectal",
        rng.choice(["yes", "no"], size=n_patients, p=[0.38, 0.62]),
        rng.choice(["yes", "no"], size=n_patients, p=[0.04, 0.96]),
    )

    preop_albumin = np.clip(rng.normal(3.85, 0.52, n_patients), 1.9, 5.1).round(2)
    preop_hb = np.clip(rng.normal(12.4, 1.8, n_patients), 7.2, 16.8).round(2)
    preop_crp = np.clip(rng.lognormal(2.1, 0.75, n_patients), 1.0, 140.0).round(1)

    # Latent preoperative susceptibility score (purely synthetic DGP)
    preop_logit = (
        -3.1
        + 0.018 * (age - 60)
        + 0.42 * (sex == "male")
        + 0.045 * (bmi - 25)
        + 0.48 * (smoking == "yes")
        + 0.38 * (diabetes == "yes")
        + 0.40 * (cardiac_disease == "yes")
        + 0.35 * (ckd == "yes")
        + 0.45 * np.isin(asa_grade, ["III", "IV"])
        - 0.68 * (preop_albumin - 3.8)
        - 0.12 * (preop_hb - 12.5)
        + 0.008 * preop_crp
        + 0.55 * (urgency == "emergency")
        + 0.62 * (location == "rectal")
        + 0.42 * (radiotherapy == "yes")
    )

    # Intraoperative variables
    duration_min = np.clip(
        rng.normal(165, 45, n_patients)
        + 35 * (location == "rectal")
        + 25 * (urgency == "emergency"),
        60,
        420,
    ).round(0)
    intraop_complications = rng.choice(
        ["yes", "no"],
        size=n_patients,
        p=[0.16, 0.84],
    )
    transfusion_gt_2 = rng.choice(
        ["yes", "no"],
        size=n_patients,
        p=[0.10, 0.90],
    )

    # Synthetic outcome determined by preop + intraop latent biological stress
    full_logit = (
        preop_logit
        + 0.005 * (duration_min - 160)
        + 0.72 * (intraop_complications == "yes")
        + 0.65 * (transfusion_gt_2 == "yes")
    )
    al_prob = _sigmoid(full_logit)
    synthetic_al_event = rng.binomial(1, al_prob)

    # Postoperative snapshot (POD 1-5) with realistic overlap & noise
    pod = rng.integers(1, 6, size=n_patients)
    postop_crp = np.clip(
        rng.normal(92, 46, n_patients)
        + 48 * synthetic_al_event * (0.45 + 0.12 * pod)
        + 22 * (intraop_complications == "yes"),
        5.0,
        420.0,
    ).round(1)
    wbc = np.clip(
        rng.normal(9.8, 3.0, n_patients) + 2.2 * synthetic_al_event,
        2.5,
        34.0,
    ).round(2)
    neutrophils = np.clip(wbc * rng.uniform(0.62, 0.82, n_patients), 1.2, 29.0).round(2)
    lymphocytes = np.clip(
        rng.normal(1.65, 0.55, n_patients) - 0.25 * synthetic_al_event,
        0.3,
        4.5,
    ).round(2)
    monocytes = np.clip(
        rng.normal(0.64, 0.22, n_patients) + 0.16 * synthetic_al_event,
        0.15,
        2.2,
    ).round(2)
    platelets = np.clip(
        rng.normal(255, 65, n_patients) + 22 * synthetic_al_event,
        85.0,
        680.0,
    ).round(1)

    siri = np.round((neutrophils * monocytes) / lymphocytes, 3)
    plr = np.round(platelets / lymphocytes, 2)
    nlr = np.round(neutrophils / lymphocytes, 2)

    pct = np.clip(
        rng.lognormal(-1.2, 0.75, n_patients) + 0.55 * synthetic_al_event,
        0.04,
        18.0,
    ).round(2)
    lactate = np.clip(
        rng.normal(1.3, 0.52, n_patients) + 0.45 * synthetic_al_event,
        0.4,
        8.5,
    ).round(2)
    creatinine = np.clip(
        rng.normal(0.92, 0.24, n_patients) + 0.28 * (ckd == "yes") + 0.22 * synthetic_al_event,
        0.4,
        5.5,
    ).round(2)
    postop_albumin = np.clip(
        preop_albumin - rng.uniform(0.25, 0.75, n_patients) - 0.32 * synthetic_al_event,
        1.5,
        4.8,
    ).round(2)

    preop_df = pd.DataFrame(
        {
            "patient_id": patient_ids,
            "age": age,
            "sex": sex,
            "bmi": _inject_missing(bmi, 0.04, rng),
            "smoking": smoking,
            "diabetes": diabetes,
            "cardiac_disease": cardiac_disease,
            "ckd": ckd,
            "asa_grade": asa_grade,
            "albumin_g_dl": _inject_missing(preop_albumin, 0.08, rng),
            "hb_g_dl": _inject_missing(preop_hb, 0.05, rng),
            "crp_mg_l": _inject_missing(preop_crp, 0.12, rng),
            "urgency": urgency,
            "location": location,
            "radiotherapy": radiotherapy,
            "synthetic_al_event": synthetic_al_event,
        }
    )

    postop_df = pd.DataFrame(
        {
            "patient_id": patient_ids,
            "age": age,
            "sex": sex,
            "bmi": _inject_missing(bmi, 0.04, rng),
            "smoking": smoking,
            "diabetes": diabetes,
            "cardiac_disease": cardiac_disease,
            "ckd": ckd,
            "asa_grade": asa_grade,
            "urgency": urgency,
            "actual_location": location,
            "duration_min": duration_min,
            "intraop_complications": intraop_complications,
            "transfusion_gt_2": transfusion_gt_2,
            "pod": pod,
            "crp_mg_l": _inject_missing(postop_crp, 0.05, rng),
            "wbc_10e9_l": _inject_missing(wbc, 0.04, rng),
            "neutrophils_10e9_l": _inject_missing(neutrophils, 0.06, rng),
            "lymphocytes_10e9_l": _inject_missing(lymphocytes, 0.06, rng),
            "monocytes_10e9_l": _inject_missing(monocytes, 0.06, rng),
            "platelets_10e9_l": _inject_missing(platelets, 0.05, rng),
            "siri": _inject_missing(siri, 0.08, rng),
            "plr": _inject_missing(plr, 0.08, rng),
            "nlr": _inject_missing(nlr, 0.08, rng),
            "pct_ng_ml": _inject_missing(pct, 0.25, rng),
            "lactate_mmol_l": _inject_missing(lactate, 0.20, rng),
            "creatinine_mg_dl": _inject_missing(creatinine, 0.10, rng),
            "albumin_g_dl": _inject_missing(postop_albumin, 0.15, rng),
            "synthetic_al_event": synthetic_al_event,
        }
    )

    preop_path = DATASETS_DIR / "synthetic_preop.csv"
    postop_path = DATASETS_DIR / "synthetic_postop.csv"
    preop_df.to_csv(preop_path, index=False)
    postop_df.to_csv(postop_path, index=False)
    return preop_path, postop_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic colorectal datasets.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-patients", type=int, default=1200)
    args = parser.parse_args()
    p1, p2 = generate_synthetic_datasets(seed=args.seed, n_patients=args.n_patients)
    print(f"Generated synthetic datasets: {p1} and {p2}")
