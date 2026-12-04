from pathlib import Path

import streamlit as st
import duckdb
import plotly.express as px
import pandas as pd
import json
st.set_page_config(
    page_title="Retail Intelligence Lab",
    layout="wide"
)

st.title("Retail Intelligence Lab")
st.caption("Retail Analytics | Machine Learning | Decision Intelligence")

DB_PATH = (
    Path(__file__).resolve().parents[1]
    / "data/processed/retail.duckdb"
)

@st.cache_data(ttl=300)
def query(sql, params=None):
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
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
    SELECT WEEK_NO, SUM(SALES_VALUE) AS revenue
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
