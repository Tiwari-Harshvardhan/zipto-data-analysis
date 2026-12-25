import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from metrics import (
    NIGHT_STORE_COST_PER_NIGHT,
    PACKAGING_COST_PER_ORDER,
)


APP_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = APP_ROOT.parent


def calculate_margin(delivery_fee, rider_cost, orders_per_night, fixed_cost,
                    gmv=None, discount=0.0, gross_margin=0.22):
    if gmv is None:
        contribution_per_order = delivery_fee - rider_cost - PACKAGING_COST_PER_ORDER
    else:
        contribution_per_order = (
            gross_margin * (gmv - discount)
            + delivery_fee
            - rider_cost
            - PACKAGING_COST_PER_ORDER
        )
    nightly_margin = orders_per_night * contribution_per_order - fixed_cost
    if contribution_per_order > 0:
        break_even = fixed_cost / contribution_per_order
    else:
        break_even = None
    return {
        "contribution_per_order": contribution_per_order,
        "nightly_margin": nightly_margin,
        "break_even": break_even,
    }


def render():
    st.title("Zippto — Night Operations Simulator")
    st.warning("Illustrative prototype / scenario tool — not a causal forecast.")

    with open(PROJECT_ROOT / "dataset" / "raw" / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    breakeven = pd.read_csv(
        PROJECT_ROOT / "outputs" / "breakeven" / "breakeven_by_city.csv"
    )
    cm_city = pd.read_csv(
        PROJECT_ROOT / "outputs" / "profitability" / "cm_by_city.csv"
    )

    illustrative = st.toggle(
        "Simplified Illustrative Mode",
        value=False,
        help="On: fee minus rider and packaging costs. Off: 22% margin on GMV minus discount.",
    )

    preset_names = ["Overall baseline"] + sorted(cm_city["city"].unique().tolist())
    preset = st.selectbox("Dataset-Grounded Preset", preset_names)

    if preset == "Overall baseline":
        rider_default = 58.0
        gmv_default = float(cm_city["night_revenue"].sum() / cm_city["night_orders"].sum())
        fee_default = 11.5
        fixed_default = NIGHT_STORE_COST_PER_NIGHT
        discount_default = 10.9
    else:
        city_row = cm_city.loc[cm_city["city"] == preset].iloc[0]
        city_break = breakeven.loc[breakeven["city"] == preset].iloc[0]
        rider_default = float(city_break["avg_rider_cost"])
        gmv_default = float(city_break["avg_gmv"])
        fee_default = float(city_break["avg_delivery_fee"])
        discount_default = float(city_break["avg_discount"])
        fixed_default = NIGHT_STORE_COST_PER_NIGHT

    fee = st.slider("Delivery fee (₹)", 0.0, 100.0, fee_default, 1.0)
    rider = st.slider("Rider cost per order (₹)", 0.0, 200.0, rider_default, 1.0)
    orders = st.slider("Orders per night", 0, 500, 50, 1)
    fixed = st.slider(
        "Fixed nightly costs (₹)",
        0.0,
        10000.0,
        fixed_default,
        100.0,
    )

    gross_margin = float(cost_sheet["gross_margin_on_goods"])
    packaging = float(cost_sheet["packaging_cost_per_order"])
    if illustrative:
        gmv_arg = None
        gross_margin_arg = gross_margin
    else:
        gmv_arg = gmv_default
        gross_margin_arg = gross_margin

    result = calculate_margin(
        fee,
        rider,
        orders,
        fixed,
        gmv=gmv_arg,
        discount=discount_default,
        gross_margin=gross_margin_arg,
    )

    k1, k2 = st.columns(2)
    k1.metric("Estimated nightly margin (₹)", f"{result['nightly_margin']:,.2f}")
    if result["break_even"] is None:
        k2.metric("Break-even orders", "Impossible / Negative unit margin")
    else:
        k2.metric("Break-even orders", f"{result['break_even']:,.1f}")
    st.metric("Contribution per order (₹)", f"{result['contribution_per_order']:,.2f}")

    order_range = list(range(0, 501, 10))
    margins = []
    for order_count in order_range:
        margins.append(
            calculate_margin(
                fee, rider, order_count, fixed,
                gmv=gmv_arg,
                discount=discount_default,
                gross_margin=gross_margin_arg,
            )["nightly_margin"]
        )

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=order_range, y=margins, mode="lines", name="Nightly margin"))
    fig.add_hline(y=0, line_dash="dash", line_color="red", annotation_text="Break-even margin")
    if result["break_even"] is not None:
        fig.add_vline(
            x=result["break_even"],
            line_dash="dot",
            line_color="green",
            annotation_text="Break-even",
        )
    fig.update_layout(
        title="Sensitivity: margin vs. orders per night",
        xaxis_title="Orders per night",
        yaxis_title="Estimated margin (₹)",
    )
    st.plotly_chart(fig, use_container_width=True)

    st.caption(
        "Slider math is illustrative and is not a causal estimate. Dataset mode uses the 22% "
        "cost-sheet margin and ₹7 packaging; fixed cost defaults to ₹2,300."
    )
