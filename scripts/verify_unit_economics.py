"""Validate published daypart, city, hour and store economics against source orders."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    raw = ROOT / "dataset/raw"
    out = ROOT / "outputs"
    costs = json.loads((raw / "cost_sheet.json").read_text())
    riders = pd.read_csv(raw / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
    stores = pd.read_csv(raw / "stores.csv")
    orders = pd.read_csv(ROOT / "dataset/processed/orders_delivered_clean.csv")
    assert orders.order_id.is_unique and not orders.is_test.any()
    orders["date"] = pd.to_datetime(orders.created_at_ist_naive).dt.date
    orders = orders[orders.date >= pd.Timestamp("2026-09-28").date()].copy()
    orders["revenue"] = (costs["gross_margin_on_goods"] *
        (orders.gmv - orders.discount + orders.refund_gmv_signed - orders.refund_discount_signed)
        + orders.delivery_fee)
    orders["rider"] = orders.hour.map(riders)
    assert orders.rider.notna().all()
    orders["pack"] = costs["packaging_cost_per_order"]
    orders["variable_cm"] = orders.revenue - orders.rider - orders.pack
    night = orders[orders.is_night]
    days = pd.date_range("2026-09-28", orders.date.max()).date
    eligible = stores[stores.night_enabled][["store_id", "city"]].merge(
        pd.DataFrame({"night_date": days}), how="cross")
    ledger = pd.read_csv(out / "unit_economics/store_night_ledger.csv")
    keys = ["store_id", "night_date"]
    eligible["night_date"] = eligible.night_date.astype(str)
    assert set(map(tuple, eligible[keys].to_numpy())) == set(map(tuple, ledger[keys].to_numpy()))
    assert not ledger.duplicated(keys).any()
    fixed = costs["night_store_cost_per_store_per_night_inr"]
    np.testing.assert_allclose(ledger.night_store_cost, fixed)
    grouped = night.groupby(["store_id", "date"]).agg(
        n=("order_id", "size"), cm=("variable_cm", "sum")).reset_index()
    grouped["date"] = grouped.date.astype(str)
    joined = ledger.merge(grouped, left_on=keys, right_on=["store_id", "date"], how="left")
    np.testing.assert_allclose(joined.orders, joined.n.fillna(0))
    np.testing.assert_allclose(joined.cm_before_store_cost, joined.cm.fillna(0), atol=1e-7)
    np.testing.assert_allclose(joined.cm_after_store_cost, joined.cm.fillna(0)-fixed, atol=1e-7)
    city = pd.read_csv(out / "profitability/cm_by_city.csv").set_index("city")
    actual = night.groupby("city").variable_cm.sum() - ledger.groupby("city").night_store_cost.sum()
    np.testing.assert_allclose(city.loc[actual.index, "night_cm"], actual, atol=1e-6)
    store = pd.read_csv(out / "profitability/cm_by_store_night.csv").set_index("store_id")
    actual = night.groupby("store_id").variable_cm.sum() - ledger.groupby("store_id").night_store_cost.sum()
    np.testing.assert_allclose(store.loc[actual.index, "night_cm"], actual, atol=1e-6)
    hour = pd.read_csv(out / "profitability/cm_by_hour.csv").set_index("hour")
    actual = orders.groupby("hour").variable_cm.sum()
    np.testing.assert_allclose(hour.loc[actual.index, "cm_before_store"], actual, atol=1e-6)
    np.testing.assert_allclose(hour.cm_after_store, hour.cm_before_store-hour.allocated_night_store_cost, atol=1e-6)
    np.testing.assert_allclose(hour.allocated_night_store_cost.sum(), ledger.night_store_cost.sum(), atol=1e-6)
    daypart = pd.read_csv(out / "unit_economics/daypart_unit_economics.csv").set_index("daypart")
    np.testing.assert_allclose(daypart.loc["day", "contribution_margin"],
                               orders.loc[~orders.is_night, "variable_cm"].sum(), atol=1e-6)
    np.testing.assert_allclose(daypart.loc["night", "contribution_margin"],
                               night.variable_cm.sum()-ledger.night_store_cost.sum(), atol=1e-6)
    result = dict(status="passed", eligible_store_nights=len(ledger),
                  zero_order_store_nights=int((ledger.orders == 0).sum()),
                  fixed_cost=float(ledger.night_store_cost.sum()),
                  night_variable_cm=float(night.variable_cm.sum()),
                  night_cm_after_fixed=float(daypart.loc["night", "contribution_margin"]),
                  checked=["order eligibility", "hourly rider schedule", "store-night calendar",
                           "city", "store", "hour", "daypart", "fixed allocation"])
    (ROOT / "submission/unit_economics_verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
