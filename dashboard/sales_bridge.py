"""Split sales changes symmetrically between volume and spend."""
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def decompose(old_sales, old_count, new_sales, new_count):
    if any(type(n) is not int or n <= 0 for n in (old_count, new_count)):
        raise ValueError("Each week needs at least one basket.")
    values = [Decimal(str(v)) for v in (old_sales, new_sales)]
    if not all(v.is_finite() for v in values):
        raise ValueError("Each week needs finite sales.")
    old, new = [v.quantize(CENT, rounding=ROUND_HALF_UP) for v in values]
    delta = new - old
    mean_spend = (old / old_count + new / new_count) / 2
    volume = ((new_count - old_count) * mean_spend).quantize(CENT, rounding=ROUND_HALF_UP)
    return delta, volume, delta - volume


def consecutive_pairs(weekly):
    weeks = sorted(set(weekly))
    return [(a, b) for a, b in zip(weeks, weeks[1:]) if b == a + 1]


def render_bridge(weekly):
    import streamlit as st
    import plotly.graph_objects as go

    st.subheader("What changed weekly sales?")
    rows = weekly.dropna(subset=["WEEK_NO"]).set_index("WEEK_NO")
    pairs = consecutive_pairs(rows.index)
    if not pairs:
        st.info("Select a department with two consecutive weeks of data.")
        return
    options = {f"Week {a} → Week {b}": (a, b) for a, b in reversed(pairs)}
    a, b = options[st.selectbox("Compare consecutive weeks", list(options))]
    old, new = rows.loc[a], rows.loc[b]
    if old["missing"] or new["missing"]:
        st.warning("Some sales or basket IDs are missing. Check both weeks before comparing.")
        return
    try:
        delta, volume, spend = decompose(old.revenue, int(old.baskets), new.revenue, int(new.baskets))
    except ValueError as error:
        st.warning(str(error))
        return
    cols = st.columns(3)
    for col, label, value in zip(cols, ["Sales change", "Basket count effect", "Spend per basket effect"],
                                 [delta, volume, spend]):
        col.metric(label, f"{value:+,.2f} USD")
    chart = go.Figure(go.Waterfall(
        x=[f"Week {a}", "Basket count", "Spend per basket", f"Week {b}"],
        measure=["absolute", "relative", "relative", "total"],
        y=[float(old.revenue), float(volume), float(spend), 0],
        text=[f"${v:,.2f}" for v in (old.revenue, volume, spend, new.revenue)],
        textposition="auto", connector={"line": {"color": "#8290A3"}}))
    chart.update_layout(height=340, yaxis_tickprefix="$", margin=dict(t=25, b=20))
    st.plotly_chart(chart, use_container_width=True)
    st.caption(f"Baskets {int(old.baskets):,} → {int(new.baskets):,} · "
               f"Average spend ${old.revenue/old.baskets:,.2f} → ${new.revenue/new.baskets:,.2f}. "
               "The selected department determines which sales and baskets count. "
               "The two effects split the interaction equally. This is an accounting breakdown. "
               "Partial weeks and promotions can influence both figures.")
