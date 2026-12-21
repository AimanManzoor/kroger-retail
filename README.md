# Kroger Retail Intelligence

Independent retail analytics and machine learning project using Dunnhumby — The Complete Journey. Not affiliated with Kroger.

## Live Interactive Dashboard

[![Launch Streamlit dashboard](https://img.shields.io/badge/Streamlit-Launch%20Dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://aimanmanzoor-kroger-retail-dashboardapp-irlbxu.streamlit.app/)

[Open the Retail Intelligence Lab](https://aimanmanzoor-kroger-retail-dashboardapp-irlbxu.streamlit.app/) — explore sales KPIs, department filters, weekly trends, product categories and frequency-based product rankings for synthetic households.

**Public demo:** all records are synthetic, generated in memory without access to the original retail database. Rankings are illustrative frequency scores, not trained-model probabilities or measured business outcomes. The full local application additionally supports model evaluation, explainability and governance using locally generated artifacts.

## What changed weekly sales?

Below the weekly trend, pick two consecutive weeks and change the department.
The waterfall splits the sales difference into a basket count effect and a
spend per basket effect. The first equals the change in distinct basket count
times the average of the two weekly spend-per-basket values. The second takes
the remaining change, including cent rounding. This splits the interaction
equally. For example, 10 baskets at $10 followed by 12 at $12 adds $22 from
volume and $22 from spend. Department spend counts only matching items.
Check partial weeks and missing transactions before interpreting changes.
This breakdown cannot establish what caused a change.

Run the checks with `python -m unittest discover -s tests`.

## Retail KPI Change Impact Review

Expand **Retail KPI Change Impact Review** in Streamlit and choose a scenario.

| Scenario | Widget checks | Synthetic revenue |
| --- | --- | --- |
| Current SQL | All five pass | $40 |
| Rename `sales_value` to `revenue` | Three widgets need review | Unavailable |
| Replace `LEFT JOIN` with `INNER JOIN` | All five pass | $35, below the expected $40 |

The join change drops the $5 sale with no matching catalog row. This is a
metric regression that a field check alone would miss. Both proposed changes
are evaluated in memory against a four-row synthetic dataset.

REA recovers stored declarations from three empty, synthetic SQLite fixtures.
SQLite checks their output fields. Graphify records table dependencies and
source lines for the shared DuckDB view in `sql/retail_sales.sql`. The app
validates the saved graph against the SQL fingerprint and checks the observed
DuckDB fields against the widget requirements.

Run the bundled evidence check and launch the dashboard from the repository root:

```bash
python -m dashboard.rea_schema verify
python -m dashboard.release_review
python -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

To reproduce the capture, use Node.js with native SQLite limits support
(verified here with Node.js 24.22.3) and npm. The command runs the pinned
`rea-agents@6.9.0` CLI over temporary SQLite databases and projects the
inspection into JSON containing SQL and column names.

```bash
mkdir -p data/processed
python -m dashboard.rea_schema capture --output data/processed/rea-schema-recheck.json
diff -u examples/rea/retail_schema.json data/processed/rea-schema-recheck.json
```

To regenerate the Graphify evidence locally:

```bash
python -m pip install graphifyy==0.9.109 tree-sitter-sql==0.3.13
python -m dashboard.release_review --capture-lineage
```

The hosted dashboard reads the checked-in synthetic evidence. [REA upstream](https://github.com/morluto/rea)
provides SQLite inspection. [Aiman's REA fork](https://github.com/AimanManzoor/rea)
is a place to study the implementation. [Graphify](https://github.com/Graphify-Labs/graphify)
provides SQL dependency extraction. [BI Change Impact Lab](https://github.com/AimanManzoor/BI-change-impact-lab-)
provides the reference pattern for verified dependency evidence.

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
