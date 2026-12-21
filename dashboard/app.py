from pathlib import Path
import sys

import streamlit as st
import duckdb
import plotly.express as px
import pandas as pd
import json

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard.sales_bridge import render_bridge
from dashboard.rea_schema import REA_VERSION, SCENARIOS, SNAPSHOT, validate_snapshot, widget_checks
from dashboard.release_review import LINEAGE_FILE, inspect_lineage, run_review

st.set_page_config(
    page_title="Retail Intelligence Lab",
    layout="wide"
)

st.title("Retail Intelligence Lab")
st.caption("Retail Analytics | Machine Learning | Decision Intelligence")

DB_PATH = ROOT / "data" / "processed" / "retail.duckdb"

DEMO_MODE = not DB_PATH.is_file()

if DEMO_MODE:
    st.warning(
        "Public demo: all sales and household records shown here are synthetic. "
        "They are not actual Kroger or Dunnhumby results."
    )


@st.cache_data(ttl=300)
def query(sql, params=None, demo_mode=DEMO_MODE):
    if not demo_mode:
        with duckdb.connect(str(DB_PATH), read_only=True) as con:
            return con.execute(sql, params or []).df()

    # Generate deterministic, fictional retail records; no downloads or credentials.
    with duckdb.connect(":memory:") as con:
        con.execute("""
            CREATE TABLE retail_sales AS
            WITH items AS (
                SELECT i, i // 3 AS basket_id,
                       (i * 17 + (i // 3) * 13) % 100 + 1 AS product_id
                FROM range(10000) AS t(i)
            )
            SELECT
                (basket_id * 7 + basket_id // 250) % 250 + 1 AS household_key,
                basket_id AS BASKET_ID,
                product_id AS PRODUCT_ID,
                basket_id % 52 + 1 AS WEEK_NO,
                CASE product_id % 4
                    WHEN 0 THEN 'GROCERY'
                    WHEN 1 THEN 'DAIRY'
                    WHEN 2 THEN 'PRODUCE'
                    ELSE 'BAKERY'
                END AS DEPARTMENT,
                CASE product_id % 4
                    WHEN 0 THEN 'CEREAL'
                    WHEN 1 THEN 'MILK'
                    WHEN 2 THEN 'FRUIT'
                    ELSE 'BREAD'
                END AS COMMODITY_DESC,
                ROUND(3 + ((i * 11) % 25) * 0.75, 2) AS SALES_VALUE
            FROM items
        """)
        return con.execute(sql, params or []).df()

departments = query("""
    SELECT DISTINCT DEPARTMENT
    FROM retail_sales
    WHERE DEPARTMENT IS NOT NULL
    ORDER BY DEPARTMENT
""")

department = st.sidebar.selectbox(
    "Select Department",
    ["All Departments"] + departments["DEPARTMENT"].tolist()
)

where = ""
params = []

if department != "All Departments":
    where = "WHERE DEPARTMENT = ?"
    params = [department]

kpis = query(f"""
    SELECT
        SUM(SALES_VALUE) AS revenue,
        COUNT(DISTINCT household_key) AS households,
        COUNT(DISTINCT BASKET_ID) AS baskets,
        COUNT(DISTINCT PRODUCT_ID) AS products
    FROM retail_sales
    {where}
""", params)

c1, c2, c3, c4 = st.columns(4)

c1.metric("Sales", f"${kpis.revenue.iloc[0]:,.2f}")
c2.metric("Households", f"{kpis.households.iloc[0]:,}")
c3.metric("Baskets", f"{kpis.baskets.iloc[0]:,}")
c4.metric("Products", f"{kpis.products.iloc[0]:,}")

weekly = query(f"""
    SELECT WEEK_NO, SUM(SALES_VALUE) AS revenue,
           COUNT(DISTINCT BASKET_ID) AS baskets,
           COUNT(*) FILTER (WHERE BASKET_ID IS NULL OR SALES_VALUE IS NULL) AS missing
    FROM retail_sales
    {where}
    GROUP BY WEEK_NO
    ORDER BY WEEK_NO
""", params)

st.plotly_chart(
    px.line(
        weekly,
        x="WEEK_NO",
        y="revenue",
        title="Weekly Sales Trends"
    ),
    use_container_width=True
)

render_bridge(weekly)

categories = query(f"""
    SELECT
        COMMODITY_DESC,
        SUM(SALES_VALUE) AS revenue
    FROM retail_sales
    {where}
    GROUP BY COMMODITY_DESC
    ORDER BY revenue DESC
    LIMIT 15
""", params)

st.plotly_chart(
    px.bar(
        categories,
        x="revenue",
        y="COMMODITY_DESC",
        orientation="h",
        title="Top 15 Product Categories"
    ),
    use_container_width=True
)

with st.expander("Retail KPI Change Impact Review"):
    st.caption(
        f"Synthetic SQLite fixture inspected with REA {REA_VERSION}. "
        "Compare stored SQL, dashboard field requirements, and DuckDB revenue."
    )
    try:
        schema_snapshot = validate_snapshot(json.loads(SNAPSHOT.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError):
        st.warning("Schema evidence is missing or differs from the bundled fixture.")
    else:
        schema_scenario = st.selectbox(
            "Schema scenario", list(SCENARIOS), format_func=SCENARIOS.get, key="rea_scenario"
        )
        schema_evidence = schema_snapshot["scenarios"][schema_scenario]
        try:
            lineage = inspect_lineage(json.loads(LINEAGE_FILE.read_text(encoding="utf-8")))
            review = run_review(schema_scenario)
            if review["widget_checks"] != widget_checks(schema_evidence["view_columns"]):
                raise ValueError("SQLite and DuckDB disagree on required widget fields")
        except (OSError, ValueError, TypeError, KeyError, duckdb.Error):
            st.warning("Change review could not verify its evidence. Recheck the fixture and lineage.")
        else:
            if review["review_required"]:
                st.warning("Review required before release.")
            else:
                st.success("Synthetic widget and revenue checks pass.")
            actual = review["actual_revenue"]
            st.metric("Synthetic revenue", f"${actual:,.2f}" if actual is not None else "Unavailable")
            st.caption(f"Expected revenue: ${review['expected_revenue']:,.2f}. Metric check: {review['metric_status']}.")
            st.dataframe(review["widget_checks"], hide_index=True)
            st.markdown("**Graphify lineage for the shared view**")
            st.dataframe(lineage, hide_index=True)
        st.caption("Stored view SQL recovered by REA. View output columns checked by SQLite.")
        st.code(schema_evidence["objects"]["retail_sales"]["sql"], language="sql")

# Keep private model artifacts out of the public demonstration entirely.
if DEMO_MODE:
    st.divider()
    st.header("Demo: Product Recommendations")
    st.caption("Frequency-based ranking of fictional purchases; not ML probabilities.")
    households = query("SELECT DISTINCT household_key FROM retail_sales ORDER BY household_key")
    household = st.selectbox("Select a synthetic household", households["household_key"].tolist())
    ranked = query("""
        SELECT PRODUCT_ID AS PRODUCT_ID, COMMODITY_DESC AS COMMODITY_DESC,
               COUNT(DISTINCT BASKET_ID) AS purchase_frequency
        FROM retail_sales
        WHERE household_key = ?
        GROUP BY PRODUCT_ID, COMMODITY_DESC
        ORDER BY purchase_frequency DESC, PRODUCT_ID
        LIMIT 10
    """, [int(household)])
    st.dataframe(ranked, hide_index=True, use_container_width=True)
    st.plotly_chart(
        px.bar(
            ranked, x="PRODUCT_ID", y="purchase_frequency",
            color="COMMODITY_DESC", title="Synthetic Repeat-Purchase Ranking",
        ).update_xaxes(type="category"),
        use_container_width=True,
    )
    st.info(
        "Trained-model evaluation, explainability and governance reports require "
        "the local dataset and ML artifacts. No real model metrics are presented "
        "in this public demo."
    )
    st.stop()

st.subheader("Machine Learning Pipelines")
st.divider()
st.header("Predictive Retail Intelligence")

DATA = DB_PATH.parent

recommendation_path = DATA / "enriched_recommendations.parquet"
metrics_path = DATA / "model_metrics.json"
importance_path = DATA / "feature_importance.csv"

@st.cache_data(ttl=300)
def load_recommendations(path, modified_time):
    return pd.read_parquet(path)

tab1, tab2, tab3 = st.tabs([
    "Product Recommendations",
    "Model Performance",
    "Model Explainability"
])

with tab1:

    st.subheader("Personalized Product Recommendations")

    if recommendation_path.exists():

        recommendations = load_recommendations(
            str(recommendation_path),
            recommendation_path.stat().st_mtime
        )

        household = st.selectbox(
            "Select Household",
            sorted(recommendations["household_key"].unique())
        )

        selected = recommendations[
            recommendations["household_key"] == household
        ].sort_values("rank")

        method = selected["ranking_method"].iloc[0]

        st.caption(f"Selected ranking method: {method}")

        score_label = (
            "Purchase Probability"
            if method == "logistic_regression"
            else "Historical Purchase Frequency"
        )

        st.plotly_chart(
            px.bar(
                selected,
                x="PRODUCT_ID",
                y="ranking_score",
                color="ranking_score",
                title="Top Recommended Products",
                labels={"ranking_score": score_label}
            ).update_xaxes(type="category"),
            use_container_width=True
        )

        st.dataframe(
            selected[[
                "rank",
                "PRODUCT_ID",
                "purchase_frequency",
                "recency",
                "ranking_score"
            ]],
            hide_index=True,
            use_container_width=True
        )

    else:
        st.warning("Run src/recommend_products.py first.")

with tab2:

    st.subheader("Model Evaluation")

    if metrics_path.exists():

        metrics = json.loads(
            metrics_path.read_text()
        )

        st.metric(
            "Selected Model",
            metrics["selected_model"]
        )

        evaluation = pd.DataFrame(
            metrics["test"]
        ).T.reset_index()

        evaluation = evaluation.rename(
            columns={"index": "Model"}
        )

        st.dataframe(
            evaluation,
            hide_index=True,
            use_container_width=True
        )

        st.plotly_chart(
            px.bar(
                evaluation,
                x="Model",
                y="average_precision",
                color="Model",
                title="Holdout Average Precision Comparison"
            ),
            use_container_width=True
        )

    else:
        st.warning("Run src/train_model.py first.")

with tab3:

    st.subheader("Global Model Explainability")

    if importance_path.exists():

        importance = pd.read_csv(importance_path)

        st.plotly_chart(
            px.bar(
                importance,
                x="coefficient",
                y="feature",
                orientation="h",
                color="coefficient",
                title="Logistic Regression Feature Contributions",
                color_continuous_scale="RdBu"
            ),
            use_container_width=True
        )

        st.caption(
            "Coefficients explain global associations "
            "with repeat-purchase likelihood, not causal effects. "
            "They describe the logistic regression candidate."
        )

    else:
        st.warning("Run src/explain_model.py first.")
st.info("""
Coming next:
- Purchase probability predictions
- Personalized product recommendations- Customer segmentation
- Demand forecasting
- Explainable AI
""")

# Governance reports are generated offline by the benchmarking and quality-gate scripts.
st.divider()
st.header("Model Governance and Benchmarking")
st.caption("Validation-set comparisons for the same retail prediction task.")

benchmark_path = DATA / "model_benchmark.csv"
decision_path = DATA / "model_decision.json"

if benchmark_path.is_file():
    try:
        benchmark = pd.read_csv(benchmark_path)
        required_columns = {
            "model", "average_precision", "precision_at_10",
            "training_seconds", "inference_seconds",
        }
        if benchmark.empty or not required_columns.issubset(benchmark.columns):
            st.warning("Benchmark report is incomplete. Rerun src/benchmark_models.py.")
        else:
            st.dataframe(benchmark, hide_index=True, use_container_width=True)

            chart_metric = st.selectbox(
                "Compare models by",
                ["average_precision", "precision_at_10",
                 "training_seconds", "inference_seconds"],
                format_func=lambda value: {
                    "average_precision": "Average precision",
                    "precision_at_10": "Precision@10",
                    "training_seconds": "Training time (seconds)",
                    "inference_seconds": "Batch inference time (seconds)",
                }[value],
                key="governance_metric",
            )

            chart_data = benchmark.dropna(subset=[chart_metric])
            st.plotly_chart(
                px.bar(
                    chart_data, x="model", y=chart_metric, color="model",
                    title="Validation Benchmark Comparison",
                ),
                use_container_width=True,
            )
            st.caption(
                "Higher precision is better; lower runtime is better. "
                "Missing timings are unmeasured, not zero. Runtime depends on "
                "the validation batch size and hardware."
            )
    except (OSError, ValueError, KeyError) as exc:
        st.warning(f"Unable to read benchmark report: {exc}")
else:
    st.info("Run python src/benchmark_models.py to generate the benchmark report.")

if not decision_path.is_file():
    st.info("Run python src/model_quality_gate.py to generate the decision report.")
elif not benchmark_path.is_file() or (
    decision_path.stat().st_mtime_ns < benchmark_path.stat().st_mtime_ns
):
    st.warning("The decision report may be stale. Regenerate it before reviewing.")
else:
    try:
        decision = json.loads(decision_path.read_text(encoding="utf-8"))
        st.subheader("Challenger Evaluation")
        champion_col, challenger_col = st.columns(2)
        champion_col.metric("Benchmark Champion", decision["champion"])
        challenger_col.metric("Challenger", decision["challenger"])

        ap_col, precision_col = st.columns(2)
        ap_col.metric(
            "Average precision change",
            f"{100 * decision['average_precision_improvement']:+.2f} pp",
        )
        precision_col.metric(
            "Precision@10 change",
            f"{100 * decision['precision_at_10_improvement']:+.2f} pp",
        )

        check_labels = {
            "average_precision_improvement": "Minimum average precision improvement",
            "recommendation_quality": "No regression in precision@10",
            "inference_budget": "Batch inference budget",
        }
        for name, passed in decision["quality_checks"].items():
            label = check_labels.get(name, name)
            if passed is True:
                st.success(f"PASS: {label}")
            else:
                st.error(f"FAIL: {label}")

        if (
            decision["decision"] == "ELIGIBLE_FOR_REVIEW"
            and decision["quality_checks"]
            and all(value is True for value in decision["quality_checks"].values())
        ):
            st.success("Eligible for further review — not automatically deployed.")
        else:
            st.warning("Retain the existing approach pending review.")
        st.caption(
            "A validation gate does not authorize deployment. "
            "Fresh holdout evaluation and human approval are still required."
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        st.warning(f"Unable to read decision report: {exc}")
