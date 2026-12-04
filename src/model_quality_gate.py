import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"

MIN_AP_IMPROVEMENT = 0.01
MAX_INFERENCE_SECONDS = 5.0

benchmark_path = DATA / "model_benchmark.csv"

if not benchmark_path.exists():
    raise FileNotFoundError(
        "Run src/benchmark_models.py first."
    )

results = pd.read_csv(benchmark_path)

# Choose the stronger existing approach.
champion = results[
    results["model"].isin([
        "Frequency Baseline",
        "Logistic Regression"
    ])
].sort_values(
    "average_precision",
    ascending=False
).iloc[0]

challenger = results[
    results["model"] == "Gradient Boosting"
].iloc[0]

ap_improvement = float(
    challenger["average_precision"]
    - champion["average_precision"]
)

precision_improvement = float(
    challenger["precision_at_10"]
    - champion["precision_at_10"]
)

checks = {
    "average_precision_improvement": (
        ap_improvement >= MIN_AP_IMPROVEMENT
    ),

    "recommendation_quality": (
        precision_improvement >= 0
    ),

    "inference_budget": (
        float(challenger["inference_seconds"])
        <= MAX_INFERENCE_SECONDS
    )
}

checks = {
    name: bool(value)
    for name, value in checks.items()
}

approved = all(checks.values())

decision = {
    "champion": str(champion["model"]),
    "challenger": str(challenger["model"]),
    "average_precision_improvement": ap_improvement,
    "precision_at_10_improvement": precision_improvement,
    "quality_checks": checks,
    "decision": (
        "ELIGIBLE_FOR_REVIEW"
        if approved
        else "RETAIN_CHAMPION"
    )
}

print(json.dumps(decision, indent=2))

(DATA / "model_decision.json").write_text(
    json.dumps(decision, indent=2)
)

print("\nModel decision report generated.")
