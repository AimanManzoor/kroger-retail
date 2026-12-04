import json
import time

import pandas as pd

from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

from train_model import (
    DATA,
    FEATURES,
    load_split,
    evaluate
)

train = load_split("train")
validation = load_split("validation")

X_train = train[FEATURES]
y_train = train["target"]

X_val = validation[FEATURES]

models = {
    "Logistic Regression": Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("classifier", LogisticRegression(max_iter=1000))
    ]),

    "Gradient Boosting": HistGradientBoostingClassifier(
        learning_rate=0.08,
        max_iter=150,
        max_leaf_nodes=31,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=42
    )
}

results = []

baseline = evaluate(
    validation,
    validation["purchase_frequency"]
)

baseline["model"] = "Frequency Baseline"
baseline["training_seconds"] = 0.0

results.append(baseline)

for name, model in models.items():

    print(f"\nTraining {name}...")

    start = time.perf_counter()

    model.fit(X_train, y_train)

    training_time = time.perf_counter() - start

    start = time.perf_counter()

    probabilities = model.predict_proba(X_val)[:, 1]

    inference_time = time.perf_counter() - start

    metrics = evaluate(
        validation,
        probabilities,
        probabilities=True
    )

    metrics["model"] = name
    metrics["training_seconds"] = training_time
    metrics["inference_seconds"] = inference_time

    results.append(metrics)

comparison = pd.DataFrame(results)

comparison = comparison.sort_values(
    "average_precision",
    ascending=False
)

print("\nMODEL BENCHMARK RESULTS")

print(comparison.to_string(index=False))

winner = comparison.iloc[0]["model"]

print(f"\nBest validation candidate: {winner}")

comparison.to_csv(
    DATA / "model_benchmark.csv",
    index=False
)

print("\nBenchmark report saved.")
