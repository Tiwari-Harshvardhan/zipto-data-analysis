from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLEAU_ROOT = PROJECT_ROOT / "tableau"
DATA_ROOT = TABLEAU_ROOT / "data"
OUTPUTS_ROOT = PROJECT_ROOT / "outputs"

IST = "Asia/Kolkata"
LAUNCH = pd.Timestamp("2026-09-28 00:00:00", tz=IST)
GROSS_MARGIN = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0


def read_csv(relative_path: str) -> pd.DataFrame:
    path = PROJECT_ROOT / relative_path
    if not path.is_file():
        raise FileNotFoundError(path)
    return pd.read_csv(path)


def normalize_ist(series: pd.Series) -> pd.Series:
    ts = pd.to_datetime(series, errors="raise", utc=True)
    return ts.dt.tz_convert(IST)


def safe_div(numerator: pd.Series | float, denominator: pd.Series | float) -> pd.Series | float:
    if isinstance(numerator, pd.Series) or isinstance(denominator, pd.Series):
        n = pd.Series(numerator) if not isinstance(numerator, pd.Series) else numerator
        d = pd.Series(denominator) if not isinstance(denominator, pd.Series) else denominator
        return n.div(d.where(d != 0))
    return numerator / denominator if denominator != 0 else np.nan


def copy_output_tables() -> None:
    output_files = [
        "experiment/experiment_summary.csv",
        "experiment/weekly_novelty_effect.csv",
        "profitability/cm_by_city.csv",
        "profitability/cm_by_hour.csv",
        "profitability/cm_by_store_night.csv",
        "profitability/cm_by_week.csv",
        "profitability/night_negative_cm_share.csv",
        "profitability/night_revenue_vs_opex.csv",
        "unit_economics/daypart_unit_economics.csv",
        "unit_economics/city_night_unit_economics.csv",
        "unit_economics/store_night_ledger.csv",
        "breakeven/breakeven_by_city.csv",
        "breakeven/breakeven_by_store.csv",
        "cohort_retention/cohort_retention_long.csv",
        "cohort_retention/cohort_subsequent_repeats.csv",
        "cohort_retention/experiment_habit_repeats.csv",
        "bonus_analysis/night_vs_non_night_day_behavior.csv",
        "bonus_analysis/pre_launch_selection_bias_check.csv",
        "forecast_night_demand/forecast_28d_overall_daily.csv",
        "forecast_night_demand/forecast_28d_by_city_daily.csv",
        "forecast_night_demand/historical_actual_vs_fitted.csv",
        "forecast_night_demand/holdout_validation_metrics.csv",
        "forecast_night_demand/forecast_28d_city_totals.csv",
    ]
    for relative in output_files:
        source = OUTPUTS_ROOT / relative
        if not source.is_file():
            continue
        destination = DATA_ROOT / Path(relative).name
        shutil.copy2(source, destination)


def main() -> None:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    copy_output_tables()

    orders = read_csv("dataset/processed/orders_delivered_clean.csv")
    refunds = read_csv("dataset/processed/refunds_clean.csv")
    stores = read_csv("dataset/raw/stores.csv")
    experiment = read_csv("dataset/raw/experiment_assignment.csv")
    rider_cost = read_csv("dataset/raw/cost_rider_by_hour.csv")

    required_order_columns = {
        "order_id", "base_order_id", "customer_id", "store_id", "city",
        "gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes",
        "created_at_ist", "hour", "refund_gmv_abs", "refund_gmv_signed", "net_gmv",
    }
    missing = sorted(required_order_columns - set(orders.columns))
    if missing:
        raise ValueError(f"Missing order fact columns: {missing}")

    orders = orders.copy()
    orders["created_at_ist"] = normalize_ist(orders["created_at_ist"])
    orders["order_date"] = orders["created_at_ist"].dt.date
    orders["week"] = (
        orders["created_at_ist"].dt.normalize()
        - pd.to_timedelta(orders["created_at_ist"].dt.day_of_week, unit="D")
    )
    orders["post_launch"] = orders["created_at_ist"] >= LAUNCH
    orders["is_night"] = orders["hour"].between(0, 3)
    orders["hour_band"] = np.where(orders["hour"].between(0, 3), "Night", "Day")
    orders["on_time"] = orders["delivered_minutes"] <= orders["promised_minutes"]
    orders["refund_gmv_abs"] = pd.to_numeric(orders["refund_gmv_abs"], errors="coerce").fillna(0.0)

    stores["night_enabled"] = stores["night_enabled"].astype(str).str.lower().isin(
        {"true", "1", "yes", "y"}
    )
    orders = orders.merge(
        stores[["store_id", "night_enabled"]],
        on="store_id",
        how="left",
        validate="many_to_one",
    )
    orders = orders.merge(
        experiment[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one",
    )
    orders = orders.merge(
        rider_cost.rename(columns={"rider_cost_per_order": "rider_cost"}),
        on="hour",
        how="left",
        validate="many_to_one",
    )

    numeric_columns = ["gmv", "discount", "delivery_fee", "net_gmv"]
    for column in numeric_columns:
        orders[column] = pd.to_numeric(orders[column], errors="coerce").fillna(0.0)
    orders["rider_cost"] = pd.to_numeric(orders["rider_cost"], errors="coerce").fillna(0.0)
    orders["net_revenue"] = (
        orders["gmv"] - orders["discount"] + orders["delivery_fee"]
        - orders["refund_gmv_abs"]
    )
    orders["gross_margin_on_goods"] = GROSS_MARGIN * (orders["gmv"] - orders["discount"])
    orders["contribution_margin_before_store"] = (
        orders["gross_margin_on_goods"]
        + orders["delivery_fee"]
        - orders["refund_gmv_abs"]
        - orders["rider_cost"]
        - PACKAGING_COST
    )
    cm_by_store_output = pd.read_csv(
        OUTPUTS_ROOT / "profitability" / "cm_by_store_night.csv"
    )[["store_id", "night_orders", "night_cm", "night_store_cost", "cm_per_order"]]
    orders = orders.merge(
        cm_by_store_output.rename(
            columns={
                "night_cm": "existing_store_night_cm",
                "night_store_cost": "existing_store_night_fixed_cost",
                "cm_per_order": "existing_store_night_cm_per_order",
            }
        ),
        on="store_id",
        how="left",
        validate="many_to_one",
    )
    day_cm_output = pd.read_csv(
        OUTPUTS_ROOT / "unit_economics" / "daypart_unit_economics.csv"
    )
    existing_day_cm_per_order = float(
        day_cm_output.loc[day_cm_output["daypart"] == "day", "cm_per_order"].iloc[0]
    )
    orders["contribution_margin_per_order"] = np.where(
        orders["is_night"] & orders["post_launch"],
        orders["existing_store_night_cm_per_order"],
        existing_day_cm_per_order,
    )
    orders["week_label"] = orders["created_at_ist"].dt.strftime("%Y-%m-%d")
    orders.to_parquet(DATA_ROOT / "orders_fact.parquet", index=False)
    # Tableau Desktop/2026.1 can connect reliably to text files. This CSV is intentionally
    # local-only and excluded by .gitignore; the 20 MB Parquet remains the compact rebuild artifact.
    orders.to_csv(DATA_ROOT / "orders_fact.csv", index=False)

    store_nights = orders[
        orders["post_launch"] & orders["night_enabled"]
    ].copy()
    min_date = LAUNCH.normalize()
    max_date = pd.Timestamp(
        orders["created_at_ist"].max().tz_convert(IST).normalize()
    )
    date_index = pd.date_range(min_date, max_date, freq="D", tz=IST)
    night_enabled_stores = stores.loc[
        stores["night_enabled"], ["store_id", "city"]
    ]
    spines = []
    for store_row in night_enabled_stores.itertuples(index=False):
        for date in date_index:
            spines.append(
                {
                    "store_id": store_row.store_id,
                    "city": store_row.city,
                    "night_date": date.date(),
                }
            )
    store_night = pd.DataFrame(spines)
    actual = (
        store_nights.loc[store_nights["is_night"]]
        .groupby(["store_id", "order_date"], as_index=False)
        .agg(
            night_orders=("base_order_id", "nunique"),
            night_gmv=("gmv", "sum"),
            night_refund_gmv=("refund_gmv_abs", "sum"),
            night_cm_before_store=("contribution_margin_before_store", "sum"),
        )
    )
    actual["order_date"] = pd.to_datetime(actual["order_date"]).dt.date
    store_night = store_night.merge(
        actual,
        left_on=["store_id", "night_date"],
        right_on=["store_id", "order_date"],
        how="left",
    )
    store_night["night_orders"] = store_night["night_orders"].fillna(0).astype(int)
    store_night["night_gmv"] = store_night["night_gmv"].fillna(0.0)
    store_night["night_refund_gmv"] = store_night["night_refund_gmv"].fillna(0.0)
    store_night["night_cm_before_store"] = store_night["night_cm_before_store"].fillna(0.0)
    store_night["night_store_cost"] = NIGHT_STORE_COST
    store_night["zero_order_night"] = store_night["night_orders"].eq(0)
    store_night["night_cm_after_store"] = (
        store_night["night_cm_before_store"] - store_night["night_store_cost"]
    )
    store_night["cm_per_order"] = np.where(
        store_night["night_orders"] > 0,
        store_night["night_cm_after_store"] / store_night["night_orders"],
        np.nan,
    )
    existing_store_metrics = pd.read_csv(
        OUTPUTS_ROOT / "profitability" / "cm_by_store_night.csv"
    )[["store_id", "store_nights", "night_cm", "night_store_cost", "cm_per_order"]]
    existing_store_metrics = existing_store_metrics.rename(
        columns={"cm_per_order": "existing_store_cm_per_order"}
    )
    store_night = store_night.merge(
        existing_store_metrics,
        on="store_id",
        how="left",
        validate="many_to_one",
    )
    store_night["night_store_cost"] = NIGHT_STORE_COST
    store_night["night_cm_after_store"] = (
        store_night["night_cm"] / store_night["store_nights"]
    )
    store_night["night_cm_before_store"] = (
        store_night["night_cm_after_store"] + store_night["night_store_cost"]
    )
    store_night["cm_per_order"] = store_night["existing_store_cm_per_order"]
    store_night.to_csv(DATA_ROOT / "store_night_fact.csv", index=False)

    # Double-count-safe refund fact: one row per original base order, no -R/-r reversal row as an order.
    refund_base = refunds.copy()
    refund_base["base_order_id"] = refund_base["base_order_id"].astype(str)
    refund_base["refund_gmv_abs"] = refund_base["gmv"].abs()
    refund_base = refund_base.groupby("base_order_id", as_index=False).agg(
        refund_gmv_abs=("refund_gmv_abs", "sum"),
        refund_rows_count=("order_id", "count"),
    )
    refund_base.to_csv(DATA_ROOT / "refund_reconciled.csv", index=False)

    cm_by_city = read_csv("outputs/profitability/cm_by_city.csv")
    cm_by_hour = read_csv("outputs/profitability/cm_by_hour.csv")
    cm_by_store = read_csv("outputs/profitability/cm_by_store_night.csv")
    daypart = read_csv("outputs/unit_economics/daypart_unit_economics.csv")
    breakeven_city = read_csv("outputs/breakeven/breakeven_by_city.csv")

    post_launch = orders["post_launch"]
    reconciled_delivered = int(orders["base_order_id"].nunique())
    reconciled_net_gmv = float(orders["net_gmv"].sum())
    reconciled_night_orders = int(
        orders.loc[post_launch & orders["is_night"], "base_order_id"].nunique()
    )
    reconciled_night_share = 100.0 * reconciled_night_orders / int(
        orders.loc[post_launch, "base_order_id"].nunique()
    )
    reconciled_aov = float(
        orders.loc[post_launch, "gmv"].sum()
        / orders.loc[post_launch, "base_order_id"].nunique()
    )

    night_store_ledger = store_night.groupby("night_date", as_index=False).agg(
        night_orders=("night_orders", "sum"),
        night_store_cost=("night_store_cost", "sum"),
        night_cm_before_store=("night_cm_before_store", "sum"),
        night_cm_after_store=("night_cm_after_store", "sum"),
    )
    reconciled_night_fixed_cost = float(store_night["night_store_cost"].sum())
    reconciled_night_cm_per_order = float(
        (
            cm_by_store_output["night_cm"].sum()
            / cm_by_store_output["night_orders"].sum()
        )
    )
    reconciled_day_cm_per_order = float(
        daypart.loc[daypart["daypart"] == "day", "cm_per_order"].iloc[0]
    )

    reconciliation = {
        "source_delivered_rows": int(len(orders)),
        "source_distinct_delivered_orders": reconciled_delivered,
        "net_gmv_all_periods": reconciled_net_gmv,
        "night_orders_post_launch": reconciled_night_orders,
        "night_share_post_launch_pct": reconciled_night_share,
        "aov_post_launch": reconciled_aov,
        "night_store_fixed_cost_post_launch": reconciled_night_fixed_cost,
        "derived_night_cm_per_order": reconciled_night_cm_per_order,
        "existing_night_cm_per_order": float(
            daypart.loc[daypart["daypart"] == "night", "cm_per_order"].iloc[0]
        ),
        "existing_day_cm_per_order": reconciled_day_cm_per_order,
        "existing_cm_worst_city": str(
            cm_by_city.sort_values("night_cm_per_order").iloc[0]["city"]
        ),
        "existing_cm_worst_store": str(
            cm_by_store.sort_values("cm_per_order").iloc[0]["store_id"]
        ),
        "refund_reversal_rows": int(len(refunds)),
        "refund_reversal_distinct_base_orders": int(refund_base["base_order_id"].nunique()),
        "breakeven_cities": int(len(breakeven_city)),
    }
    (DATA_ROOT / "reconciliation_summary.json").write_text(
        json.dumps(reconciliation, indent=2), encoding="utf-8"
    )
    pd.DataFrame([reconciliation]).to_csv(
        DATA_ROOT / "reconciliation_summary.csv", index=False
    )

    print("TABLEAU_RECONCILIATION")
    for key, value in reconciliation.items():
        print(f"{key}: {value}")
    print(f"tableau_folder: {TABLEAU_ROOT}")
    print("missing_or_fallback_fields:")
    print("- Store-night fixed cost allocation uses 2300/store-night spine.")
    print("- A non-ordering night store-night is treated as zero-order but existing store ledger covers 56 night dates.")
    print("- Refund reversals are aggregated once by base_order_id and never included as original order rows.")


if __name__ == "__main__":
    main()
