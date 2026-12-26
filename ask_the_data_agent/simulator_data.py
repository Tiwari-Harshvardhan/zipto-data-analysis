"""Read historical orders and the store-night ledger for selected periods."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import duckdb
import pandas as pd

from financial_model import ROOT, CostConfig, Financials, from_totals, load_costs
from metrics import LAUNCH_TIMESTAMP_IST

ORDERS = ROOT / "dataset/processed/orders_delivered_clean.csv"
LEDGER = ROOT / "outputs/unit_economics/store_night_ledger.csv"
RIDERS = ROOT / "dataset/raw/cost_rider_by_hour.csv"
STORES = ROOT / "dataset/raw/stores.csv"


def signature(*paths):
    return tuple((p.stat().st_size, p.stat().st_mtime_ns) for p in paths)


@lru_cache(maxsize=2)
def _load_data(stamp):
    with duckdb.connect() as con:
        orders = con.execute("""
            SELECT customer_id, store_id, city, CAST(created_at_ist_naive AS DATE) AS date,
                   hour, gmv, discount, delivery_fee, COALESCE(refund_gmv_abs, 0) AS refund_gmv,
                   delivered_minutes, promised_minutes
            FROM read_csv_auto(?)
            WHERE created_at_ist_naive >= ?
        """, [str(ORDERS), LAUNCH_TIMESTAMP_IST]).df()
    orders["date"] = pd.to_datetime(orders["date"])
    ledger = pd.read_csv(LEDGER, parse_dates=["night_date"])
    riders = pd.read_csv(RIDERS).set_index("hour")["rider_cost_per_order"]
    stores = pd.read_csv(STORES)
    if riders.index.has_duplicates or not orders.hour.isin(riders.index).all():
        raise ValueError("The hourly rider schedule must cover every observed hour once.")
    orders["rider"] = orders.hour.map(riders)
    return orders, ledger, riders, stores


def load_data():
    return _load_data(signature(ORDERS, LEDGER, RIDERS, STORES))


@dataclass
class Baseline:
    financials: Financials
    hourly: pd.DataFrame
    orders: pd.DataFrame
    ledger: pd.DataFrame
    costs: CostConfig
    days: int
    night_fraction: float
    store_nights: float
    active_stores: int
    start: pd.Timestamp
    end: pd.Timestamp
    hours: tuple
    rider_schedule: dict


def baseline(start, end, city="All cities", store="All stores", daypart="Night",
             hours=tuple(range(24))):
    all_orders, all_ledger, riders, _ = load_data()
    costs = load_costs()
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    if end < start:
        raise ValueError("End date must follow start date.")
    selected = all_orders.loc[all_orders.date.between(start, end)]
    ledger = all_ledger.loc[all_ledger.night_date.between(start, end)]
    if city != "All cities":
        selected, ledger = selected.loc[selected.city == city], ledger.loc[ledger.city == city]
    if store != "All stores":
        selected, ledger = selected.loc[selected.store_id == store], ledger.loc[ledger.store_id == store]
    hours = set(hours)
    night_hours = hours.intersection(range(4)) if daypart != "Day" else set()
    fraction = len(night_hours) / 4
    if daypart == "Night":
        hours = night_hours
    elif daypart == "Day":
        hours = hours.difference(range(4))
    selected = selected.loc[selected.hour.isin(hours)].copy()
    if not fraction:
        ledger = ledger.iloc[:0]
    ledger = ledger.copy()
    fixed = float(ledger.night_store_cost.sum()) * fraction
    hourly = selected.groupby("hour").agg(
        orders=("customer_id", "size"), gmv=("gmv", "sum"),
        discount=("discount", "sum"), fee=("delivery_fee", "sum"),
        refund_gmv=("refund_gmv", "sum"), rider=("rider", "sum"),
    ).reset_index()
    f = from_totals(len(selected), float(selected.gmv.sum()), float(selected.discount.sum()),
                    float(selected.delivery_fee.sum()), float(selected.refund_gmv.sum()),
                    float(selected.rider.sum()), fixed, costs)
    return Baseline(f, hourly, selected, ledger, costs, (end - start).days + 1,
                    fraction, len(ledger) * fraction, ledger.store_id.nunique(), start, end,
                    tuple(sorted(hours)), riders.to_dict())


def operational_metrics(base):
    orders = base.orders
    count = len(orders)
    customers = orders.customer_id.nunique()
    night = orders.loc[orders.hour < 4]
    night_counts = night.groupby("customer_id").size()
    counts = orders.groupby("customer_id").size()
    timed = orders.dropna(subset=["delivered_minutes", "promised_minutes"])
    return {
        "delivered_orders": count, "night_orders": len(night), "day_orders": count - len(night),
        "orders_per_night": len(night) / base.days,
        "orders_per_store_night": len(night) / base.store_nights if base.store_nights else None,
        "avg_delivery_minutes": orders.delivered_minutes.mean() if count else None,
        "on_time_pct": 100 * (timed.delivered_minutes <= timed.promised_minutes).mean()
        if len(timed) else None,
        "unique_customers": customers, "repeat_customers": int((counts >= 2).sum()),
        "night_repeat_pct": 100 * (night_counts >= 2).mean() if len(night_counts) else None,
        "orders_per_customer": count / customers if customers else None,
        "night_customers": len(night_counts),
        "day_customers": orders.loc[orders.hour >= 4, "customer_id"].nunique(),
        "both_day_and_night_customers": len(set(night.customer_id) &
            set(orders.loc[orders.hour >= 4, "customer_id"])),
    }


def store_baselines(base):
    rows = []
    for store_id in sorted(base.ledger.store_id.unique()):
        l = base.ledger.loc[base.ledger.store_id == store_id]
        orders = base.orders.loc[base.orders.store_id == store_id]
        f = from_totals(len(orders), orders.gmv.sum(), orders.discount.sum(),
                        orders.delivery_fee.sum(), orders.refund_gmv.sum(),
                        orders.rider.sum(), l.night_store_cost.sum() * base.night_fraction,
                        base.costs)
        rows.append({"store_id": store_id, "city": l.city.iloc[0],
                     "store_nights": len(l), "zero_order_nights": int(l.is_zero_order_night.sum()),
                     **f.record()})
    return pd.DataFrame(rows)
