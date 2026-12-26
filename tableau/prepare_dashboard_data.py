"""Prepare display grains from the existing validated analysis outputs."""
from pathlib import Path
import json

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tableau" / "data"


def main():
    orders = pd.read_parquet(DATA / "orders_fact.parquet")
    assert orders.base_order_id.is_unique
    # Match unit_economics_analysis.ipynb's signed refund revenue calculation.
    orders["cm_before_fixed"] = (
        orders.gross_margin_on_goods + orders.delivery_fee
        + 0.22 * (orders.refund_gmv_signed - orders.refund_discount_signed)
        + orders.refund_delivery_fee_signed - orders.rider_cost - 7
    )
    orders["delivered_orders"] = 1
    orders["on_time_orders"] = orders.on_time.astype(int)
    orders["refunded_orders"] = orders.refund_rows_count.gt(0).astype(int)
    orders["experiment_group"] = orders.experiment_group.fillna("Unassigned")
    orders["week"] = orders.week.dt.strftime("%Y-%m-%d")
    keys = ["order_date", "week", "city", "store_id", "hour", "hour_band",
            "post_launch", "experiment_group"]
    values = ["delivered_orders", "gmv", "net_gmv", "on_time_orders",
              "refunded_orders", "rider_cost", "cm_before_fixed"]
    cube = orders.groupby(keys, dropna=False, as_index=False)[values].sum()
    cube["night_store_cost"] = 0.0
    cube["zero_order_store_nights"] = 0
    cube["record_type"] = "Orders"

    ledger = pd.read_csv(ROOT / "outputs/unit_economics/store_night_ledger.csv")
    assert not ledger.duplicated(["store_id", "night_date"]).any()
    night = cube[cube.post_launch & cube.hour_band.eq("Night")]
    assert int(night.delivered_orders.sum()) == int(ledger.orders.sum())
    assert abs(night.cm_before_fixed.sum() - ledger.cm_before_store_cost.sum()) < 0.05
    # Separate cost rows keep every eligible store-night, including zero-order nights.
    costs = pd.DataFrame({
        "order_date": ledger.night_date, "city": ledger.city,
        "store_id": ledger.store_id, "hour": -1, "hour_band": "Night",
        "post_launch": True, "experiment_group": "All groups",
        "night_store_cost": ledger.night_store_cost, "record_type": "Fixed cost",
        "zero_order_store_nights": ledger.is_zero_order_night.astype(int),
    })
    dates = pd.to_datetime(costs.order_date)
    costs["week"] = (dates - pd.to_timedelta(dates.dt.day_of_week, unit="D")).dt.strftime("%Y-%m-%d")
    for col in values:
        costs[col] = 0
    cube = pd.concat([cube, costs[cube.columns]], ignore_index=True)
    cube["period"] = cube.post_launch.map({True: "Post-launch", False: "Pre-launch"})
    cube.to_csv(DATA / "dashboard_order_cube.csv", index=False)
    ledger.to_csv(DATA / "dashboard_store_nights.csv", index=False)

    assignment = pd.read_csv(ROOT / "dataset/raw/experiment_assignment.csv")
    assert assignment.customer_id.is_unique
    summary = pd.read_csv(DATA / "experiment_summary.csv")
    rows = []
    for row in summary.to_dict("records"):
        for group, field in [("free_delivery", "treat_value"), ("control", "ctrl_value")]:
            rows.append({**row, "experiment_group": group, "value": row[field],
                         "assigned_users": int(assignment.experiment_group.eq(group).sum())})
    pd.DataFrame(rows).to_csv(DATA / "dashboard_experiment.csv", index=False)
    behavior = pd.read_csv(DATA / "night_vs_non_night_day_behavior.csv")
    behavior = behavior.melt(id_vars="Metric", var_name="customer_group", value_name="value")
    behavior.to_csv(DATA / "dashboard_behavior.csv", index=False)
    pd.DataFrame([
        {"note_id": "experiment", "note": "ITT uses all assigned users, including non-purchasers. AOV is purchaser-only. Statistical significance and business profitability are different concepts."},
        {"note_id": "customer", "note": "Unobserved cohort weeks are censored. Night versus non-night comparisons are observational and may reflect selection bias. Forecast intervals come from the existing model outputs."},
    ]).to_csv(DATA / "dashboard_notes.csv", index=False)
    checks = {
        "delivered_orders_all": int(cube.delivered_orders.sum()),
        "net_gmv_all": round(float(cube.net_gmv.sum()), 2),
        "post_launch_orders": int(cube.loc[cube.post_launch, "delivered_orders"].sum()),
        "night_orders": int(ledger.orders.sum()),
        "night_fixed_cost": float(ledger.night_store_cost.sum()),
        "night_cm_after_fixed": round(float(ledger.cm_after_store_cost.sum()), 2),
        "zero_order_store_nights": int(ledger.is_zero_order_night.sum()),
        "assigned_users": len(assignment),
    }
    (DATA / "dashboard_reconciliation.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
