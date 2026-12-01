"""Train and evaluate 30-day repeat-purchase predictions."""
from pathlib import Path
import json

import joblib
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
FEATURES = [
    "purchase_frequency", "total_quantity", "average_spending",
    "average_discount", "recency",
]


def load_split(name):
    frame = pd.read_parquet(DATA / f"{name}_features.parquet")
    if frame.empty or set(frame["target"].unique()) != {0, 1}:
        raise ValueError(f"{name}: expected both binary target classes")
    if frame.duplicated(["household_key", "PRODUCT_ID"]).any():
        raise ValueError(f"{name}: duplicate household-product pairs")
    return frame


def ranking_metrics(frame, scores, k=10):
    ranked = frame[["household_key", "PRODUCT_ID", "target"]].copy()
    ranked["score"] = scores
    ranked = ranked.sort_values(
        ["household_key", "score", "PRODUCT_ID"],
        ascending=[True, False, True],
    )
    top = ranked.groupby("household_key", sort=False).head(k)
    hits = top.groupby("household_key")["target"].sum()
    recommended = top.groupby("household_key")["target"].size()
    positives = ranked.groupby("household_key")["target"].sum()
    return {
        "precision_at_10": float((hits / recommended).mean()),
        "recall_at_10": float((hits / positives.where(positives > 0)).mean()),
    }


def evaluate(frame, scores, probabilities=False):
    metrics = {
        "rows": len(frame),
        "positive_rate": float(frame["target"].mean()),
        "average_precision": float(average_precision_score(frame["target"], scores)),
        "roc_auc": float(roc_auc_score(frame["target"], scores)),
    }
    metrics.update(ranking_metrics(frame, scores))
    if probabilities:
        metrics["brier_score"] = float(brier_score_loss(frame["target"], scores))
    return metrics


def main():
    train = load_split("train")
    validation = load_split("validation")

    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("classifier", LogisticRegression(max_iter=1000)),
    ])
    model.fit(train[FEATURES], train["target"])

    def compare(frame):
        return {
            "frequency_baseline": evaluate(frame, frame["purchase_frequency"]),
            "logistic_regression": evaluate(
                frame, model.predict_proba(frame[FEATURES])[:, 1], True
            ),
        }

    validation_metrics = compare(validation)
    selected = max(
        validation_metrics,
        key=lambda name: validation_metrics[name]["average_precision"],
    )
    # Select using validation only; report the later holdout separately.
    test = load_split("test")
    report = {
        "prediction_horizon_days": 30,
        "selection_metric": "validation_average_precision",
        "selected_model": selected,
        "validation": validation_metrics,
        "test": compare(test),
        "ranking_scope": "previously purchased products in the 180-day lookback",
    }
    # Artifacts stay in ignored data/processed; do not publish household data.
    joblib.dump(model, DATA / "repeat_purchase_model.joblib")
    (DATA / "model_metrics.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
