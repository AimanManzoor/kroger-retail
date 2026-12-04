# Kroger Retail Intelligence

Independent retail analytics and machine learning project using Dunnhumby — The Complete Journey. Not affiliated with Kroger.

## Live Interactive Dashboard

[![Launch Streamlit dashboard](https://img.shields.io/badge/Streamlit-Launch%20Dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://aimanmanzoor-kroger-retail-dashboardapp-irlbxu.streamlit.app/)

[Open the Retail Intelligence Lab](https://aimanmanzoor-kroger-retail-dashboardapp-irlbxu.streamlit.app/) — explore sales KPIs, department filters, weekly trends, product categories and frequency-based product rankings for synthetic households.

**Public demo:** all records are synthetic, generated in memory without access to the original retail database. Rankings are illustrative frequency scores, not trained-model probabilities or measured business outcomes. The full local application additionally supports model evaluation, explainability and governance using locally generated artifacts.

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
    F --> H[Local recommendation dashboard]
    B --> G[Local Streamlit sales dashboard]
    I[Synthetic demo data] --> J[Public Streamlit dashboard]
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

For full local mode, the database must contain the `retail_sales` analytical view. Run `src/explain_predictions.py` and `src/enrich_recommendations.py` to prepare enriched recommendations, and `src/benchmark_models.py` followed by `src/model_quality_gate.py` for governance reports. If the local database is absent, the dashboard automatically enters synthetic public demo mode.

## Validation status

Training, evaluation, ranking and coefficient extraction logic smoke-tested using synthetic feature frames; full execution on the local retail dataset and measured model performance are pending. Raw data, household-level features and trained artifacts are excluded from version control. No measured business uplift is claimed.

## Next steps

Evaluate measured model results, expand the public demo with clearly labeled model evaluation, explainability and A/B experimentation, and add drift monitoring. Share only permitted, privacy-safe demo data.
