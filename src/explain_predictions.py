from pathlib import Path
import json

import joblib
import pandas as pd
import numpy as np

from train_model import FEATURES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"

metrics = json.loads(
    (DATA / "model_metrics.json").read_text()
)

recommendations = pd.read_parquet(
    DATA / "recommendations.parquet"
)

if metrics["selected_model"] == "logistic_regression":

    model = joblib.load(
        DATA / "repeat_purchase_model.joblib"
    )

    transformed = model[:-1].transform(
        recommendations[FEATURES]
    )

    classifier = model.named_steps["classifier"]

    contributions = (
        transformed * classifier.coef_[0]
    )

    feature_names = model[:-1].get_feature_names_out()

    explanation = pd.DataFrame(
        contributions,
        columns=feature_names,
        index=recommendations.index
    )

    recommendations["strongest_positive_factor"] = (
        explanation.idxmax(axis=1)
        .where(explanation.max(axis=1) > 0, "None")
    )

    recommendations["strongest_negative_factor"] = (
        explanation.idxmin(axis=1)
        .where(explanation.min(axis=1) < 0, "None")
    )

    for feature in feature_names:
        recommendations[f"contribution_{feature}"] = (
            explanation[feature]
        )

else:

    recommendations["strongest_positive_factor"] = (
        "Historical purchase frequency"
    )

    recommendations["strongest_negative_factor"] = (
        "Not applicable"
    )

recommendations.to_parquet(
    DATA / "explained_recommendations.parquet",
    index=False
)

print("Individual explanations generated.")
print("Records:", len(recommendations))
print(
    recommendations[
        [
            "PRODUCT_ID",
            "strongest_positive_factor",
            "strongest_negative_factor"
        ]
    ].head(10)
)
