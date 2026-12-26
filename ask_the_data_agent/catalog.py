"""Discover analytical files and describe their schemas for the analyst."""
from collections import defaultdict
from dataclasses import dataclass, asdict
from functools import lru_cache
from pathlib import Path
import json
import re

import duckdb

ROOT = Path(__file__).resolve().parent.parent
AREAS = ("dataset/raw", "dataset/processed", "dataset/cleaned", "outputs")
DESCRIPTIONS = {
    "orders_delivered_clean": "Clean delivered original orders, one row per order.",
    "orders": "Raw orders before cleaning; may contain duplicates, tests and reversals.",
    "refunds_clean": "Refund and reversal records linked by base order ID.",
    "cm_by_store_night": "Store-level historical night totals. night_cm includes fixed night-store costs.",
    "cm_by_city": "Historical city-level day and night contribution margins.",
    "cm_by_hour": "Historical contribution margins by hour.",
    "cm_by_week": "Historical contribution margins by week.",
    "experiment_assignment": "Experiment assignment at customer level, including non-ordering users.",
    "cost_sheet": "Financial assumptions for goods margin, packaging and nightly store costs.",
    "store_night_ledger": "Store-night ledger including fixed costs and zero-order nights.",
    "night_vs_non_night_day_behavior": "Daytime ordering behavior for night and non-night customer cohorts.",
    "breakeven_by_city": "City averages and break-even orders per store-night.",
    "breakeven_by_store": "Store-level unit economics and break-even order requirements.",
    "city_night_unit_economics": "City night economics including refund reversals and unallocated costs.",
    "daypart_unit_economics": "Day and night economics including refund reversals and fixed costs.",
    "cm_by_hour": "Hourly orders, variable contribution and allocated store costs.",
    "cm_by_week": "Weekly day and night profitability totals.",
    "night_negative_cm_share": "Share of night orders with negative contribution under each reported metric.",
    "night_revenue_vs_opex": "Total night revenue and operating cost breakdown.",
    "customers": "Customer dimension with city and signup date.",
    "stores": "Store dimension with city and night-enabled status.",
    "riders": "Rider dimension with city.",
    "cost_rider_by_hour": "Rider cost per order by hour.",
    "experiment_summary": "Experiment treatment/control estimates, confidence intervals and tests by metric.",
    "weekly_novelty_effect": "Weekly treatment and control night-order and conversion metrics.",
    "experiment_habit_repeats": "Repeat purchasing by experiment group.",
    "cohort_retention_long": "Cohort retention by cohort week and week lag, with observation status.",
    "cohort_retention_heatmap": "Wide presentation of weekly cohort retention.",
    "cohort_subsequent_repeats": "Subsequent repeat purchasing by cohort.",
    "pre_launch_selection_bias_check": "Pre-launch daytime behavior for customer segments.",
    "anomalous_spikes": "City and date night-order observations flagged as spikes.",
    "daily_city_night_panel": "Historical daily night orders and anomaly statistics by city.",
    "forecast_28d_by_city_daily": "Daily 28-day night demand forecast by city with intervals.",
    "forecast_28d_city_totals": "28-day night demand forecast totals by city.",
    "forecast_28d_overall_daily": "Daily overall night demand forecast with intervals.",
    "historical_actual_vs_fitted": "Historical actual and fitted night orders by city and date.",
    "holdout_validation_metrics": "Forecast holdout errors by city and model.",
    "weekly_seasonality_by_city": "Historical night-order seasonality by city and day of week.",
    "order_city_cleaned": "Order records with cleaned city assignments.",
    "cleaned_order": "Processed order records with local time and daypart fields.",
    "cleaned_with_real_orders": "Processed order records with test orders removed.",
    "time_id_city_cleaned": "Processed order records with normalized time and city fields.",
    "cleaning_summary": "Summary counts from the order-cleaning process.",
}
KEY_DESCRIPTIONS = {
    "night_cm": "Night margin after allocated night-store costs",
    "night_store_cost": "Fixed night-store costs",
    "cm_per_order": "Margin per order, not total margin",
    "customer_id": "Customer identifier",
    "store_id": "Store identifier",
    "order_id": "Order identifier",
    "base_order_id": "Original order identifier for reversals",
    "city": "City name",
}

TERM_EXPANSIONS = {
    "profit": ("margin", "contribution", "cm"),
    "profitability": ("margin", "contribution", "cm"),
    "loss": ("negative", "margin", "contribution"),
    "aov": ("gmv", "order", "average"),
    "refund": ("reversal", "refunds"),
    "retention": ("cohort", "repeat"),
    "lift": ("experiment", "treatment", "control"),
    "itt": ("experiment", "assignment", "assigned"),
    "forecast": ("demand", "forecast"),
    "breakeven": ("break", "even", "unit"),
    "hyderabad": ("city",), "gurugram": ("city",),
    "bengaluru": ("city",), "mumbai": ("city",),
}
SEARCH_TAGS = {
    "orders": "raw audit ingestion utc timestamp duplicate reversal",
    "order_city_cleaned": "intermediate raw city normalization duplicate audit",
    "cm_by_city": "city night day profitability margin contribution ranking",
    "cm_by_store_night": "store night profitability margin contribution closure shutdown negative loss",
    "cm_by_hour": "hour hourly profitability margin contribution ranking",
    "cm_by_week": "week weekly trend profitability margin contribution",
    "store_night_ledger": "store date fixed cost zero order night ledger",
    "experiment_summary": "experiment free_delivery lift itt assigned treatment control significance",
    "experiment_assignment": "experiment assigned customer itt denominator treatment control",
    "weekly_novelty_effect": "experiment weekly novelty treatment control trend",
    "experiment_habit_repeats": "experiment repeat habit treatment control",
    "night_vs_non_night_day_behavior": "customer segment day night behavior comparison",
    "cohort_retention_long": "cohort retention weekly repeat customer",
    "breakeven_by_city": "city break_even unit economics required orders",
    "breakeven_by_store": "store break_even unit economics required orders",
    "orders_delivered_clean": "canonical order customer aov gmv discount refund custom date",
    "refunds_clean": "refund reversal audit base_order",
    "forecast_28d_by_city_daily": "forecast city daily demand prediction",
    "forecast_28d_city_totals": "forecast city total demand prediction",
    "daily_city_night_panel": "historical daily city demand night",
}
SINGULAR = {"stores": "store", "orders": "order", "cities": "city",
            "customers": "customer", "margins": "margin", "profits": "profit",
            "hours": "hour", "weeks": "week", "refunds": "refund"}
STOP_WORDS = {"the", "a", "an", "is", "are", "of", "in", "by", "to", "and",
              "for", "what", "which", "how", "show", "with", "at", "from", "does"}


def terms(text):
    words = set(re.findall(r"[a-z0-9]+", text.lower())) - STOP_WORDS
    words = {SINGULAR.get(word, word) for word in words}
    if "free delivery" in text.lower() or "free_delivery" in text.lower():
        words.add("experiment")
    return words | {extra for word in words for extra in TERM_EXPANSIONS.get(word, ())}


def ranked_catalog(question, history=""):
    catalog = get_catalog()
    current = terms(question)
    previous_questions = re.findall(r"Turn \d+: User: ([^\n]+)", history)
    previous = terms(previous_questions[-1]) if previous_questions else set()
    audit = bool(current & {"audit", "raw", "duplicate", "duplicates", "utc", "lineage", "cleaning"})

    def score(item):
        name = terms(item.name.replace("_", " "))
        cols = terms(" ".join(item.columns).replace("_", " "))
        desc = terms(item.description + " " + item.path.replace("/", " ").replace("_", " "))
        tags = terms(SEARCH_TAGS.get(item.name, "").replace("_", " "))
        value = (4 * len(current & name) + 2 * len(current & cols) + len(current & desc)
                 + 4 * len(current & tags)
                 + 0.5 * len(previous & name) + 0.25 * len(previous & cols))
        if item.name == "orders_delivered_clean" and not audit:
            value += 2
        if item.layer == "raw" and not audit:
            value -= 3
        if item.path.startswith("dataset/cleaned/") and not audit:
            value -= 5
        return (-value, item.name)

    return sorted(catalog.values(), key=score)


@dataclass
class Dataset:
    name: str
    path: str
    layer: str
    description: str
    columns: dict
    rows: int
    relationships: list


def files(root=ROOT):
    found = []
    for area in AREAS:
        folder = root / area
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            parts = path.relative_to(root).parts
            if (path.is_file() and path.suffix.lower() in {".csv", ".json"}
                    and not any(p.startswith((".", "~")) or p.lower() in
                                {"tests", "test", "tmp", "temp", "__pycache__"} for p in parts)):
                found.append(path)
    return sorted(found, key=lambda p: p.relative_to(root).as_posix())


def table_names(paths, root=ROOT):
    groups = defaultdict(list)
    for path in paths:
        stem = re.sub(r"[^a-z0-9_]+", "_", path.stem.lower()).strip("_")
        if not stem or stem[0].isdigit():
            stem = "data_" + stem
        groups[stem].append(path)
    result = {}
    for stem, group in groups.items():
        for path in group:
            name = stem if len(group) == 1 else "_".join(
                [*path.relative_to(root).parts[:-1], stem])
            name = re.sub(r"[^a-z0-9_]+", "_", name.lower())
            if name in result:
                raise ValueError(f"Dataset name collision: {name}")
            result[name] = path
    return dict(sorted(result.items()))


def relation(connection, path):
    if path.suffix.lower() == ".csv":
        return connection.read_csv(str(path), header=True)
    return connection.read_json(str(path))


def layer_for(path):
    parts = path.parts
    if "outputs" in parts:
        return "aggregate"
    if "raw" in parts:
        return "raw"
    return "cleaned"


def build_catalog(root=ROOT):
    mapping = table_names(files(root), root)
    catalog = {}
    with duckdb.connect() as con:
        for name, path in mapping.items():
            rel = relation(con, path)
            columns = dict(zip(rel.columns, map(str, rel.types)))
            count = rel.aggregate("count(*)").fetchall()[0][0]
            relative = path.relative_to(root)
            layer = layer_for(relative)
            description = DESCRIPTIONS.get(path.stem, (
                f"{layer.capitalize()} dataset for {path.parent.name.replace('_', ' ')} "
                f"and {path.stem.replace('_', ' ')}."
            ))
            catalog[name] = Dataset(name, relative.as_posix(), layer, description,
                                    columns, count, [])
    for item in catalog.values():
        keys = {c for c in item.columns if c.endswith("_id")}
        for other in catalog.values():
            if item.name == other.name:
                continue
            shared = sorted(c for c in keys if c in other.columns
                            and item.columns[c] == other.columns[c])
            if shared:
                item.relationships.append({"table": other.name, "candidate_keys": shared})
        dimensions = {"customer_id": "customers", "store_id": "stores", "rider_id": "riders"}
        item.relationships.sort(key=lambda r: (
            not any(dimensions.get(k) == r["table"] for k in r["candidate_keys"]), r["table"]))
    return catalog


@lru_cache(maxsize=2)
def _cached_catalog(signature):
    return build_catalog()


def get_catalog():
    signature = tuple((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in files())
    return _cached_catalog(signature)


def catalog_context(question=None, history="", preferred=()):
    catalog = get_catalog()
    if question is None:
        detailed = set(catalog)
    else:
        ranked = ranked_catalog(question, history)
        detailed = {item.name for item in ranked[:6]}
        detailed.update(name for name in preferred if isinstance(name, str) and name in catalog)
    lines = []
    for item in catalog.values():
        heading = f"{item.name} [{item.layer}, {item.rows} rows] {item.description}"
        if item.name not in detailed:
            lines.append(heading)
            continue
        columns = ", ".join(f"{c} {t}" for c, t in item.columns.items())
        meanings = "; ".join(f"{c}: {KEY_DESCRIPTIONS[c]}" for c in item.columns
                             if c in KEY_DESCRIPTIONS)
        joins = "; ".join(f"{r['table']} on {','.join(r['candidate_keys'])}"
                          for r in item.relationships[:12])
        lines.append(f"{heading}\n"
                     f"Columns: {columns}\nKey meanings: {meanings or 'see description'}\n"
                     f"Candidate joins: {joins or 'none'}")
    return "\n\n".join(lines)


def write_inventory(destination):
    payload = {name: asdict(item) for name, item in get_catalog().items()}
    Path(destination).write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    write_inventory(Path(__file__).with_name("dataset_inventory.json"))
