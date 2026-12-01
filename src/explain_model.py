"""Inspect standardized logistic-regression feature coefficients."""
import json
import joblib
import pandas as pd
from train_model import DATA


def feature_importance(model):
    names = model[:-1].get_feature_names_out()
    coefficients = model.named_steps["classifier"].coef_[0]
    result = pd.DataFrame({"feature": names, "coefficient": coefficients})
    result["absolute_importance"] = result["coefficient"].abs()
    return result.sort_values("absolute_importance", ascending=False)


def main():
    model_path = DATA / "repeat_purchase_model.joblib"
    metrics_path = DATA / "model_metrics.json"
    if not model_path.is_file() or not metrics_path.is_file():
        raise FileNotFoundError("Run src/train_model.py first to generate local model artifacts.")
    selected = json.loads(metrics_path.read_text(encoding="utf-8"))["selected_model"]
    model = joblib.load(model_path)
    importance = feature_importance(model)
    importance.to_csv(DATA / "feature_importance.csv", index=False)
    print(f"Selected ranking method: {selected}")
    print("Global coefficients for the logistic regression candidate:")
    print(importance.to_string(index=False))
    print("Coefficients describe associations in log-odds, not causal effects.")
    if selected == "frequency_baseline":
        print("The deployed ranking uses historical frequency, not these coefficients.")


if __name__ == "__main__":
    main()
