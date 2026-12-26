"""Streamlit presentation for the financial decision-support workspace."""
import pandas as pd
import streamlit as st
from dataclasses import asdict, is_dataclass
import json
import math

from financial_model import (from_totals, load_costs, break_even_orders,
                             break_even_levers, change_pct)
from simulator_data import baseline, load_data, operational_metrics, store_baselines
from scenario_model import (ScenarioInputs, simulate, closure, fee_scenario,
                            comparison_row, comparison_frame, sensitivity_grid)
from simulator_charts import sensitivity_chart, comparison_chart, sensitivity_heatmap
from response_generator import csv_export

SECTIONS = ("Historical Baseline", "City Simulator", "Store Optimization",
            "Delivery Fee Optimization", "Rider Cost Analysis", "Demand Simulation",
            "Break-even Analysis", "Scenario Comparison")


def calculate_margin(delivery_fee, rider_cost, orders_per_night, fixed_cost,
                     gmv=None, discount=0.0, gross_margin=None):
    """Compatibility adapter for the original single-period calculator."""
    costs = load_costs()
    if gross_margin is not None:
        from dataclasses import replace
        costs = replace(costs, gross_margin=gross_margin)
    f = from_totals(orders_per_night, (gmv or 0) * orders_per_night,
                    discount * orders_per_night if gmv is not None else 0,
                    delivery_fee * orders_per_night, 0,
                    rider_cost * orders_per_night, fixed_cost, costs)
    return {"contribution_per_order": f.unit_before if f.unit_before is not None else
            (delivery_fee - rider_cost - costs.packaging if gmv is None else None),
            "nightly_margin": f.contribution, "break_even": f.break_even}


def money(value):
    return "—" if value is None else f"₹{value:,.2f}"


def percent(value):
    return "—" if value is None else f"{value:,.2f}%"


def reset_inputs(prefix):
    for key in list(st.session_state):
        if isinstance(key, str) and key.startswith(prefix):
            del st.session_state[key]


def scope_controls(section):
    _, ledger, _, stores = load_data()
    first, last = ledger.night_date.min().date(), ledger.night_date.max().date()
    prefix = f"scope_{section}_"
    a, b, c = st.columns(3)
    cities = sorted(ledger.city.unique())
    city = a.selectbox("City", (["All cities"] if section != "Store Optimization" else [])
                       + cities, key=prefix + "city")
    period = b.selectbox("Period", ["Full history", "Week", "Custom range"], key=prefix + "period")
    start, end = first, last
    if period == "Week":
        weeks = pd.date_range(pd.Timestamp(first), pd.Timestamp(last), freq="W-MON")
        week = c.selectbox("Week starting", [d.date() for d in weeks], key=prefix + "week")
        start, end = week, min((pd.Timestamp(week) + pd.Timedelta(days=6)).date(), last)
    elif period == "Custom range":
        dates = c.date_input("Date range", (first, last), min_value=first, max_value=last,
                             key=prefix + "dates")
        if len(dates) != 2:
            st.info("Select both dates to continue.")
            st.stop()
        start, end = dates
    store = "All stores"
    if section in ("Historical Baseline", "Demand Simulation"):
        d, e, f = st.columns(3)
        daypart = (d.selectbox("Daypart", ["Night", "Day", "Both"], key=prefix + "part")
                   if section == "Historical Baseline" else "Night")
        choices = stores if city == "All cities" else stores.loc[stores.city == city]
        store = e.selectbox("Store", ["All stores"] + sorted(choices.store_id), key=prefix + "store_" + city)
        band = f.selectbox("Hour band", ["All hours"] + [f"{h:02}:00–{h+1:02}:00" for h in range(24)],
                           key=prefix + "band")
    else:
        daypart = "Night"
        band = c.selectbox("Night hour band", ["Full night"] + [f"{h:02}:00–{h+1:02}:00" for h in range(4)],
                           key=prefix + "band")
    hours = tuple(range(24)) if band in {"All hours", "Full night"} else (int(band[:2]),)
    base = baseline(start, end, city, store, daypart, hours)
    st.caption(f"Observed period · {start:%d %b %Y} to {end:%d %b %Y} · "
               f"{city} · {store} · {daypart} · {band}")
    return base, f"{city} | {store} | {start}–{end} | {daypart} | {band}", city


def financial_table(f):
    return {
        "Orders": f"{f.orders:,.1f}", "GMV": money(f.gmv), "Discount": money(f.discount),
        "Delivery revenue": money(f.delivery_revenue), "Refund adjustment": money(f.refund_adjustment),
        "Net revenue": money(f.net_revenue), "Rider costs": money(f.rider_cost),
        "Packaging costs": money(f.packaging_cost), "Night store costs": money(f.fixed_cost),
        "Contribution before fixed costs": money(f.before_fixed),
        "Contribution after fixed costs": money(f.contribution),
        "Contribution per order": money(f.unit_after), "Margin / net revenue": percent(f.margin_pct),
    }


def show_comparison(base, result):
    old, new = base.financials, result
    a, b, c = st.columns(3)
    a.metric("Historical contribution", money(old.contribution))
    b.metric("Scenario contribution", money(new.contribution), money(new.contribution - old.contribution))
    c.metric("30-day run rate", money(new.contribution / base.days * 30))
    st.caption("Selected-period totals. The 30-day run rate assumes the same average daily activity.")
    table = pd.DataFrame({"Historical": financial_table(old), "Scenario": financial_table(new)})
    st.dataframe(table, use_container_width=True)
    pct = change_pct(new.contribution, old.contribution)
    st.caption("Change relative to the absolute historical contribution: " + percent(pct))


def save_scenario(base, result, scope, default_name, key, assumptions=None):
    name = st.text_input("Scenario name", value=default_name, key="name_" + key)
    if st.button("Save to comparison", key="save_" + key) and name.strip():
        rows = st.session_state.setdefault("financial_scenarios", {})
        if is_dataclass(assumptions):
            assumptions = asdict(assumptions)
        rows[name.strip()] = {**comparison_row(name.strip(), result, base.financials), "scope": scope,
                              "assumptions": json.dumps(assumptions or {}, default=str)}
        st.success("Scenario saved for this session. Saving the same name replaces it.")


def historical(base):
    st.subheader("Historical operating performance")
    metrics = operational_metrics(base)
    a, b, c, d = st.columns(4)
    a.metric("Delivered orders", f"{metrics['delivered_orders']:,}")
    b.metric("Unique customers", f"{metrics['unique_customers']:,}")
    c.metric("Night repeat rate", percent(metrics["night_repeat_pct"]))
    d.metric("On-time delivery", percent(metrics["on_time_pct"]))
    f = base.financials
    st.dataframe(pd.DataFrame({"Financial metric": financial_table(f).keys(),
                               "Observed": financial_table(f).values()}), hide_index=True,
                 use_container_width=True)
    st.caption(f"Night store-night equivalents: {base.store_nights:,.1f} · "
               f"Zero-order store-nights: {int(base.ledger.is_zero_order_night.sum()):,}")
    st.caption("Partial night hour bands allocate fixed cost evenly across the four night hours.")
    with st.expander("Operations and customer detail"):
        detail = {**metrics, "average_order_value": f.gmv / f.orders if f.orders else None,
                  "average_discount": f.discount / f.orders if f.orders else None,
                  "average_delivery_fee": f.delivery_revenue / f.orders if f.orders else None}
        st.dataframe(pd.DataFrame(detail.items(), columns=["Metric", "Value"]), hide_index=True)
    st.caption("Sources · cleaned delivered orders, hourly rider schedule, cost sheet and store-night ledger.")


def input_defaults(base):
    f = base.financials
    return (f.gmv / f.orders, f.discount / f.orders, f.delivery_revenue / f.orders,
            f.orders / base.days) if f.orders else (0., 0., 0., 0.)


def editable_scenario(base, section, scope):
    if not base.financials.orders:
        st.warning("No observed orders in this scope. Unit economics cannot be estimated.")
        return
    f, costs = base.financials, base.costs
    prefix = "siminputs_" + section.replace(" ", "_") + "_" + scope + "_"
    st.button("Reset inputs to historical baseline", key=prefix + "reset",
              on_click=reset_inputs, args=(prefix,))
    gmv, discount, fee, nightly_orders = input_defaults(base)
    a, b, c = st.columns(3)
    g = a.number_input("GMV per order (₹)", min_value=0., value=float(gmv), key=prefix + "gmv")
    dis = b.number_input("Discount per order (₹)", min_value=0., value=float(discount), key=prefix + "discount")
    fe = c.number_input("Delivery fee per order (₹)", min_value=0., value=float(fee), key=prefix + "fee")
    a, b, c = st.columns(3)
    vol = a.number_input("Orders per night", min_value=0., value=float(nightly_orders), key=prefix + "volume")
    pack = b.number_input("Packaging per order (₹)", min_value=0., value=float(costs.packaging), key=prefix + "pack")
    fixed = c.number_input("Fixed cost / store-night (₹)", min_value=0., value=float(costs.store_night),
                           key=prefix + "fixed")
    a, b = st.columns(2)
    active = a.number_input("Active night stores", min_value=0, value=int(base.active_stores),
                            key=prefix + "stores")
    shift = b.number_input("Rider cost change per order (₹)", value=0., key=prefix + "rider")
    st.caption("Order volume and active stores are independent assumptions. Refund GMV per order "
               "and the historical hourly mix remain constant unless adjusted below.")
    weights, rates = None, None
    if section == "City Simulator":
        operating_hours = st.multiselect("Operating hours in scenario", list(base.hours),
                                         default=list(base.hours), key=prefix + "hours")
        if not operating_hours:
            st.warning("Select at least one operating hour, or use Store Optimization for a shutdown.")
            return
        counts = base.hourly.set_index("hour")["orders"].to_dict()
        weights = {h: float(counts.get(h, 0)) if h in operating_hours else 0 for h in base.hours}
        st.caption("The entered order volume is distributed across selected hours in historical "
                   "proportions. Fixed costs remain unless the fixed-cost input is changed.")
    if section == "Rider Cost Analysis":
        with st.expander("Edit hourly rider rates and order mix", expanded=True):
            counts = base.hourly.set_index("hour")["orders"].to_dict()
            hourly = pd.DataFrame([{"hour": h, "rider_cost": base.rider_schedule[h],
                                    "weight": float(counts.get(h, 0))} for h in base.hours])
            edited = st.data_editor(hourly, disabled=["hour"], hide_index=True, key=prefix + "hourly")
            rates = dict(zip(edited.hour, edited.rider_cost))
            weights = dict(zip(edited.hour, edited.weight))
    inputs = ScenarioInputs(orders=vol * base.days, gmv_per_order=g, discount_per_order=dis,
                            fee_per_order=fe, packaging_per_order=pack, rider_shift=shift,
                            rider_by_hour=rates, hour_weights=weights,
                            fixed_per_store_night=fixed, active_stores=active)
    try:
        result = simulate(base, inputs)
    except (ValueError, KeyError) as exc:
        st.warning(str(exc))
        return
    show_comparison(base, result)
    if section == "Rider Cost Analysis":
        hours = []
        for h in base.hours:
            schedule = (rates or base.rider_schedule)[h] + shift
            hours.append((h, schedule))
        st.caption("Hourly rider cost assumptions")
        st.dataframe(pd.DataFrame(hours, columns=["Hour", "Rider cost / order (₹)"]), hide_index=True)
        from dataclasses import replace
        raw_weights = weights or base.hourly.set_index("hour")["orders"].to_dict()
        total_weight = sum(raw_weights.values())
        if total_weight:
            hourly_results = []
            for h in base.hours:
                quantity = result.orders * raw_weights.get(h, 0) / total_weight
                part = simulate(base, replace(inputs, orders=quantity, hour_weights={h: 1},
                                              active_stores=0, fixed_per_store_night=0))
                hourly_results.append({"hour": h, "orders": quantity,
                                       "unit_before": part.unit_before,
                                       "contribution": part.before_fixed - result.fixed_cost / len(base.hours)})
            hourly = pd.DataFrame(hourly_results)
            st.caption("Hourly contribution uses an equal share of fixed costs per selected hour.")
            st.dataframe(hourly, hide_index=True)
            st.write("Most profitable hour:", int(hourly.loc[hourly.contribution.idxmax(), "hour"]),
                     " · Least profitable hour:", int(hourly.loc[hourly.contribution.idxmin(), "hour"]))
        st.metric("Maximum tolerable average rider cost / order",
                  money(break_even_levers(result, costs).get("Maximum rider cost per order")))
    show_volume_chart(base, inputs)
    save_scenario(base, result, scope, section, prefix, inputs)


def show_volume_chart(base, inputs=None):
    f = base.financials
    if not f.orders:
        return
    from dataclasses import replace
    inputs = inputs or ScenarioInputs()
    if inputs.hour_weights is not None and not sum(inputs.hour_weights.values()):
        st.info("Select hours with observed orders to chart volume sensitivity.")
        return
    volumes = [f.orders * x / 100 for x in range(0, 201, 10)]
    values = [simulate(base, replace(inputs, orders=v)).contribution for v in volumes]
    st.plotly_chart(sensitivity_chart([v / base.days for v in volumes], values,
                                     "Orders per night", "Period contribution (₹)"),
                    use_container_width=True)


def store_optimization(base, scope):
    rows = store_baselines(base)
    if rows.empty:
        st.info("No historical night-enabled stores in this scope.")
        return
    display = rows[["store_id", "city", "orders", "net_revenue", "rider_cost", "packaging_cost",
                    "fixed_cost", "before_fixed", "contribution", "unit_after",
                    "zero_order_nights"]].copy()
    st.dataframe(display.style.map(lambda v: "color: #16836b" if v > 0 else
                                  "color: #c2413b" if v < 0 else "",
                                  subset=["contribution"]), hide_index=True, use_container_width=True)
    prefix = "closure_" + scope
    st.button("Reset closure assumptions", key=prefix + "reset", on_click=reset_inputs, args=(prefix,))
    selected = st.multiselect("Stores to stop operating at night", rows.store_id.tolist(),
                              key=prefix + "stores")
    avoid = st.slider("Fixed costs actually avoidable (%)", 0, 100, 0, key=prefix + "avoid")
    redistribute = st.slider("Closed-store orders redistributed to remaining stores (%)",
                             0, 100, 0, key=prefix + "redistribute")
    try:
        result, detail = closure(base, selected, avoid / 100, redistribute / 100)
    except ValueError as exc:
        st.warning(str(exc))
        return
    a, b = st.columns(2)
    a.metric("Contribution before fixed-cost savings", money(detail["contribution_before_savings"]))
    b.metric("Achievable fixed-cost savings", money(detail["fixed_saved"]))
    st.caption("Unavoidable fixed costs remain. Redistributed demand uses the remaining stores’ "
               "observed average variable economics and adds no fixed store-nights.")
    st.caption("Only stores with historical night operations are available. Deselect a store "
               "to restore its observed operations.")
    show_comparison(base, result)
    save_scenario(base, result, scope, "Store closure", prefix,
                  {"closed_stores": selected, "fixed_cost_avoidability": avoid / 100,
                   "redistribution": redistribute / 100})


def fee_optimization(base, scope):
    if not base.financials.orders:
        st.info("No observed orders in this scope.")
        return
    prefix = "fee_" + scope
    st.button("Reset fee assumptions", key=prefix + "reset", on_click=reset_inputs, args=(prefix,))
    response = st.slider("Order change per ₹5 fee increase (%)", -100, 100, 0, key=prefix)
    st.caption("User assumption. Demand changes linearly relative to the observed average fee "
               "and is floored at zero. Static demand holds order volume constant.")
    custom_fee = st.number_input("Additional fee to test (₹)", min_value=0., value=15., key=prefix + "custom")
    fees = sorted(set(range(0, 31, 5)) | {custom_fee})
    rows = []
    for fee in fees:
        for mode, rate in [("Static", 0), ("Demand-sensitive", response / 100)]:
            f = fee_scenario(base, fee, rate)
            rows.append({"fee": fee, "mode": mode, "orders": f.orders,
                         "delivery_revenue": f.delivery_revenue, "unit_before": f.unit_before,
                         "contribution": f.contribution, "break_even": f.break_even})
    frame = pd.DataFrame(rows)
    st.dataframe(frame, hide_index=True, use_container_width=True)
    for mode in ("Static", "Demand-sensitive"):
        data = frame.loc[frame["mode"] == mode]
        st.caption(f"{mode} · Best tested fee: ₹{data.loc[data.contribution.idxmax(), 'fee']:.0f}")
        st.plotly_chart(sensitivity_chart(data.fee, data.contribution, "Delivery fee (₹)"),
                        use_container_width=True, key="fee_chart_" + mode + scope)
    fee = st.selectbox("Fee to save", fees, key=prefix + "selected")
    save_scenario(base, fee_scenario(base, fee, response / 100), scope, f"Fee ₹{fee}", prefix,
                  {"fee": fee, "order_change_per_five_rupees_pct": response})


def demand_simulation(base, scope):
    prefix = "demand_" + scope
    st.button("Reset demand assumptions", key=prefix + "reset", on_click=reset_inputs, args=(prefix,))
    mode = st.radio("Volume adjustment", ["Percentage", "Absolute orders"], horizontal=True, key=prefix + "mode")
    if mode == "Percentage":
        change = st.slider("Demand change (%)", -100, 200, 0, key=prefix + "pct")
        orders = base.financials.orders * (1 + change / 100)
    else:
        change = st.number_input("Additional orders over selected period", value=0., key=prefix + "abs")
        orders = base.financials.orders + change
    try:
        inputs = ScenarioInputs(orders=orders)
        result = simulate(base, inputs)
    except ValueError as exc:
        st.warning(str(exc))
        return
    show_comparison(base, result)
    show_volume_chart(base, inputs)
    save_scenario(base, result, scope, "Demand change", prefix, inputs)


def break_even_view(base, scope):
    f = base.financials
    st.metric("Break-even orders over selected period",
              "No finite break-even" if f.break_even is None else f"{f.break_even:,.1f}")
    if f.break_even is not None:
        st.caption(f"Whole orders to reach break-even: {math.ceil(f.break_even):,} · "
                   f"To exceed break-even: {math.floor(f.break_even) + 1:,}")
    st.metric("Contribution before fixed costs / order", money(f.unit_before))
    st.caption("Break-even assumes constant unit economics and fixed store-night costs.")
    levers = break_even_levers(f, base.costs)
    st.dataframe(pd.DataFrame([(k, money(v)) for k, v in levers.items()],
                              columns=["Required threshold", "Value"]), hide_index=True)
    st.caption("Negative maximum rider cost or discount means the target is infeasible at the "
               "current scale. Required fixed-cost reduction may exceed available fixed costs.")
    show_volume_chart(base)
    prefix = "avoid_chart_" + scope
    if base.active_stores:
        values = list(range(0, 101, 10))
        from scenario_model import closure
        rows = store_baselines(base)
        selected = st.multiselect("Stores for avoidability sensitivity", rows.store_id.tolist(),
                                  key=prefix)
        if selected:
            ys = [closure(base, selected, v / 100)[0].contribution for v in values]
            st.plotly_chart(sensitivity_chart(values, ys, "Avoidable fixed costs (%)"),
                            use_container_width=True)
    if f.orders:
        with st.expander("Two-variable profitability sensitivity"):
            fee = f.delivery_revenue / f.orders
            min_rider = min(base.rider_schedule[h] for h in base.hours)
            axes = {
                "Delivery fee (₹)": ("fee", [round(max(0, fee + x), 2) for x in range(-10, 11, 2)]),
                "Volume change (%)": ("volume_pct", list(range(-50, 51, 10))),
                "Rider cost change (₹)": ("rider_shift", list(range(-int(min(10, min_rider)), 11, 2))),
                "Fixed cost / store-night (₹)": ("fixed", [
                    round(base.costs.store_night * x / 5, 2) for x in range(11)]),
            }
            x_label = st.selectbox("Horizontal variable", list(axes), key="heat_x_" + scope)
            y_label = st.selectbox("Vertical variable", [a for a in axes if a != x_label],
                                   key="heat_y_" + scope)
            x_name, xs = axes[x_label]
            y_name, ys = axes[y_label]
            values = sensitivity_grid(base, x_name, xs, y_name, ys)
            st.plotly_chart(sensitivity_heatmap(xs, ys, values, x_label, y_label),
                            use_container_width=True)


def comparison_workspace():
    rows = st.session_state.get("financial_scenarios", {})
    if not rows:
        st.info("Save scenarios from the other sections to compare them here.")
        return
    frame = comparison_frame(list(rows.values()))
    st.caption("Ranked by selected-period contribution. Compare like periods and scopes.")
    st.plotly_chart(comparison_chart(frame), use_container_width=True)
    st.dataframe(frame, hide_index=True, use_container_width=True)
    st.download_button("Export comparison CSV", csv_export(frame), "scenario_comparison.csv", "text/csv")
    remove = st.selectbox("Scenario to remove", list(rows))
    if st.button("Remove saved scenario"):
        del rows[remove]
        st.rerun()


def render():
    st.markdown('<div class="eyebrow">ZIPTTO / FINANCIAL PLANNING</div>', unsafe_allow_html=True)
    st.title("Night Operations Simulator")
    st.info("Historical performance is observed. Scenarios are deterministic calculations using "
            "editable assumptions. Demand responses are not causal forecasts.")
    section = st.selectbox("Planning workspace", SECTIONS)
    if section == "Scenario Comparison":
        comparison_workspace()
        return
    base, scope, _ = scope_controls(section)
    if st.button("Add historical baseline to comparison", key="save_baseline_" + section):
        rows = st.session_state.setdefault("financial_scenarios", {})
        name = "Baseline · " + scope
        rows[name] = {**comparison_row(name, base.financials, base.financials),
                      "scope": scope, "assumptions": "Observed baseline"}
        st.success("Historical baseline saved for this session.")
    if section == "Historical Baseline":
        historical(base)
    elif section in ("City Simulator", "Rider Cost Analysis"):
        editable_scenario(base, section, scope)
    elif section == "Store Optimization":
        store_optimization(base, scope)
    elif section == "Delivery Fee Optimization":
        fee_optimization(base, scope)
    elif section == "Demand Simulation":
        demand_simulation(base, scope)
    elif section == "Break-even Analysis":
        break_even_view(base, scope)
