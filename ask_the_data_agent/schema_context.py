from pathlib import Path

from db import ALLOWED_TABLES, discover_schema


PROJECT_ROOT = Path(__file__).resolve().parent.parent

BUSINESS_CONTEXT = """
Business rules:
- Night means created_at_ist hour 00:00 through 03:59 IST. Day means every other hour.
- Night delivery launch date is 2026-09-28 00:00 IST.
- Refund rows are separate negative rows in refunds_clean and must not be counted as orders.
- Normal business analysis excludes test orders. Raw data-quality questions are the exception.
- Duplicates have been addressed in cleaned datasets.
- Experiment groups are free_delivery and control.
- Night store costs apply to night-enabled stores, including store-nights with zero orders.
- Contribution margin: 22% of (GMV - discount) + delivery_fee - rider_cost_per_order - 7 packaging.
- Night contribution margin also subtracts allocated night-store costs where the question asks for it.
- Revenue means GMV/net revenue as defined by the query; do not call it contribution margin.
- Experiment evidence is ITT unless explicitly restricted to customers who placed orders.
- Historical observations are not forecasts; hypotheses and uncertainty must be stated.
"""

TABLE_DESCRIPTIONS = {
    "orders_delivered_clean": "Clean, deduplicated delivered original orders. Key columns include order_id, customer_id, store_id, rider_id, city, created_at_ist, hour, is_night, is_day, gmv, discount, delivery_fee, refund_gmv_abs, net_gmv.",
    "refunds_clean": "Negative refund/reversal rows linked to original orders through base_order_id.",
    "orders_raw": "Raw orders before cleaning, including UTC/IST text, test orders and known duplicate rows.",
    "order_city_cleaned": "Alternate cleaned city/order join source.",
    "customers": "Customer dimension with customer_id, city and signup_date.",
    "stores": "Store dimension with store_id, city and night_enabled.",
    "riders": "Rider dimension with rider_id and city.",
    "experiment_assignment": "ITT experiment assignment by customer_id; experiment_group is free_delivery or control.",
    "cost_rider_by_hour": "Rider cost per order by hour.",
    "experiment_summary": "Precomputed experiment result metrics from the existing analysis.",
    "cm_by_city": "Existing night/day contribution-margin outputs by city.",
    "cm_by_hour": "Existing contribution-margin outputs by hour.",
    "breakeven_by_city": "Existing city break-even and unit-economics outputs.",
    "daypart_unit_economics": "Existing day/night unit-economics summary.",
}


def build_schema_context() -> str:
    sections = []
    for table_name in sorted(ALLOWED_TABLES):
        try:
            rows = list(discover_schema(table_name))
        except Exception:
            continue
        columns = []
        for row in rows:
            column_name = str(row[0])
            column_type = str(row[1])
            columns.append(f"{column_name} {column_type}")
        section = f"TABLE {table_name}\n  - {TABLE_DESCRIPTIONS.get(table_name, '')}"
        if columns:
            section += "\n  Columns: " + ", ".join(columns)
        sections.append(section)

    return (
        "\n\n".join(sections)
        + "\n\nJoin guidance:\n"
          "- orders_delivered_clean.customer_id joins customers.customer_id.\n"
          "- orders_delivered_clean.store_id joins stores.store_id.\n"
          "- orders_delivered_clean.rider_id joins riders.rider_id.\n"
          "- refunds_clean.base_order_id joins the original order ID concept; orders have base_order_id.\n"
          "- experiment_assignment.customer_id joins customers/customer order records by customer_id.\n"
          "- cm_by_city, cm_by_hour and breakeven_by_city are precomputed analytical outputs, not raw fact tables.\n"
    )
