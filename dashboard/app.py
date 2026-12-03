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
"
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
