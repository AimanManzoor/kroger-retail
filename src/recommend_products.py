"""Generate local top-K repurchase recommendations from the latest snapshot."""
import json
import joblib
import duckdb
from build_features import PROCESSED, LOOKBACK, QUERY
from train_model import FEATURES

TOP_K = 10


def rank_products(features, selected, model=None, k=TOP_K):
    if features.empty:
        raise ValueError("No eligible historical purchases found.")
    if k < 1:
        raise ValueError("k must be positive")
    result = features.copy()
    if selected == "logistic_regression":
        result["purchase_probability"] = model.predict_proba(result[FEATURES])[:, 1]
        result["ranking_score"] = result["purchase_probability"]
    elif selected == "frequency_baseline":
        result["purchase_probability"] = float("nan")
        result["ranking_score"] = result["purchase_frequency"]
    else:
        raise ValueError(f"Unknown selected model: {selected}")
    result["ranking_method"] = selected
    result = result.sort_values(
        ["household_key", "ranking_score", "PRODUCT_ID"],
        ascending=[True, False, True],
    ).groupby("household_key", sort=False).head(k).copy()
    result["rank"] = result.groupby("household_key").cumcount() + 1
    return result


def main():
    required = ["retail.duckdb", "model_metrics.json", "repeat_purchase_model.joblib"]
    missing = [name for name in required if not (PROCESSED / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing local artifacts: {missing}. Build the database and run "
            "src/build_features.py and src/train_model.py first."
        )
    report = json.loads((PROCESSED / "model_metrics.json").read_text(encoding="utf-8"))
    selected = report["selected_model"]
    model = (
        joblib.load(PROCESSED / "repeat_purchase_model.joblib")
        if selected == "logistic_regression" else None
    )
    with duckdb.connect(str(PROCESSED / "retail.duckdb"), read_only=True) as con:
        cutoff = con.execute("SELECT MAX(DAY) FROM transaction_data").fetchone()[0]
        if cutoff is None:
            raise ValueError("Transaction table is empty.")
        # Reuse the training feature query with an empty future window.
        features = con.execute(
            QUERY, [cutoff, cutoff, LOOKBACK, cutoff, cutoff, cutoff]
        ).df().drop(columns=["target"])
    recommendations = rank_products(features, selected, model)
    recommendations["as_of_day"] = cutoff
    recommendations.to_parquet(PROCESSED / "recommendations.parquet", index=False)
    print(f"Ranking method: {selected}")
    print(f"As-of day: {cutoff}")
    print(f"Households: {recommendations.household_key.nunique():,}")
    print(f"Recommendations: {len(recommendations):,}")


if __name__ == "__main__":
    main()
