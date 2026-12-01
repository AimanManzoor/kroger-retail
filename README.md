# Kroger Retail Intelligence

Independent retail analytics and machine learning project using Dunnhumby — The Complete Journey. Not affiliated with Kroger.

## Business objective

Rank previously purchased products by likelihood of repeat purchase within 30 days, supporting personalized recommendations and replenishment reminders. Demand forecasting and search discoverability are future extensions; genuine SEO measurement requires search and catalog data.

## Architecture

```mermaid
flowchart TD
    A[Local retail data] --> B[DuckDB]
    B --> C[180-day feature snapshots]
    C --> D[Chronological model training]
    D --> E[Baseline comparison and evaluation]
    E --> F[Selected-model ranking and explainability]
    F --> H[Future recommendation dashboard integration]
    B --> G[Streamlit sales dashboard]
```

## Milestone: Repeat-purchase ML pipeline

- Builds chronological training, validation and test snapshots with 30-day outcome windows.
- Uses historical recency, purchase frequency, quantities, spending and discount exposure.
- Trains logistic regression with median imputation and feature scaling.
- Benchmarks against historical purchase frequency; selects by validation average precision.
- Reports later holdout average precision, ROC-AUC, precision@10 and recall@10; also reports Brier score for logistic regression.
- Keeps model artifacts and metrics local in `data/processed/`.

## Milestone: Recommendations and explainability

- Generates top 10 eligible products per household using the latest available historical day and the same feature definition as training.
- Honors validation-based model selection: logistic regression probabilities or frequency-based ranking scores (not probabilities).
- Exports local recommendations and global standardized logistic regression coefficients; coefficients are associations, not causal impacts.

## Run locally

With the local DuckDB database already built at `data/processed/retail.duckdb`:

```bash
python -m pip install -r requirements.txt
python src/build_features.py
python src/train_model.py
python src/recommend_products.py
python src/explain_model.py
python -m streamlit run dashboard/app.py
```

The dashboard requires the local `retail_sales` analytical view. Model predictions are not yet integrated into the dashboard.

## Validation status

Training, evaluation, ranking and coefficient extraction logic smoke-tested using synthetic feature frames; full execution on the local retail dataset and measured model performance are pending. Raw data, household-level features and trained artifacts are excluded from version control. No measured business uplift is claimed.

## Next steps

Evaluate measured model results, add individual prediction explanations, and integrate ranked recommendations into the dashboard. Share only permitted, privacy-safe demo data.
