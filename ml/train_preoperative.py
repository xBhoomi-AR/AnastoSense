"""Train preoperative L2 logistic regression demonstration model on synthetic data."""
from __future__ import annotations

import json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.evaluate import evaluate_binary_classifier
from ml.synthetic_generator import generate_synthetic_datasets


ML_DIR = Path(__file__).resolve().parent
MODELS_DIR = ML_DIR / "models"


def train_preoperative_model(seed: int = 42) -> dict:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    schema = json.loads((ML_DIR / "feature_schema.json").read_text(encoding="utf-8"))["preoperative"]
    preop_csv = ML_DIR / "datasets" / "synthetic_preop.csv"
    if not preop_csv.exists():
        generate_synthetic_datasets(seed=seed)

    df = pd.read_csv(preop_csv)
    numeric_cols = schema["numeric_features"]
    categorical_cols = schema["categorical_features"]
    feature_cols = numeric_cols + categorical_cols

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
    train_idx, test_idx = next(splitter.split(df, df[schema["target"]], groups=df["patient_id"]))

    train_df = df.iloc[train_idx].copy()
    test_df = df.iloc[test_idx].copy()

    # Verify zero patient overlap between train and test splits
    assert set(train_df["patient_id"]).isdisjoint(set(test_df["patient_id"]))

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]),
                numeric_cols,
            ),
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_cols,
            ),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ("preprocess", preprocessor),
            ("clf", LogisticRegression(max_iter=1000, random_state=seed)),
        ]
    )

    X_train, y_train = train_df[feature_cols], train_df[schema["target"]].to_numpy()
    X_test, y_test = test_df[feature_cols], test_df[schema["target"]].to_numpy()

    pipeline.fit(X_train, y_train)
    y_prob = pipeline.predict_proba(X_test)[:, 1]
    metrics = evaluate_binary_classifier(y_test, y_prob)
    metrics.update(
        {
            "model_id": schema["model_id"],
            "seed": seed,
            "train_patients": int(train_df["patient_id"].nunique()),
            "test_patients": int(test_df["patient_id"].nunique()),
            "feature_count": len(feature_cols),
            "label": "Synthetic-data preoperative L2 logistic regression (not clinical performance)",
        }
    )

    artifact = {
        "model_id": schema["model_id"],
        "pipeline": pipeline,
        "feature_cols": feature_cols,
        "numeric_features": numeric_cols,
        "categorical_features": categorical_cols,
        "metrics": metrics,
        "data_source": "synthetic",
        "clinical_use": False,
    }
    joblib.dump(artifact, MODELS_DIR / "preoperative_l2_logreg.joblib")
    (MODELS_DIR / "preoperative_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    result = train_preoperative_model(seed=42)
    print(json.dumps({k: result[k] for k in ["model_id", "auroc", "pr_auc", "brier_score", "sensitivity", "specificity"]}, indent=2))
