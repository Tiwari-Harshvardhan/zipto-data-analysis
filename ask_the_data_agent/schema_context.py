from pathlib import Path

from catalog import catalog_context
from db import refresh_tables
from metrics import METRIC_DEFINITIONS
from financial_model import load_costs

BUSINESS_CONTEXT = """
Zippto Night Owl business definitions:
- Night is 00:00–03:59 IST. Day is all other hours.
- Launch was 2026-09-28 00:00 IST.
- Exclude test orders and duplicates in normal analysis. Use cleaned delivered originals.
- Refunds are separate reversal rows, linked by base_order_id. Do not count reversals as orders.
- Net revenue before refunds = goods margin * (GMV - discount) + delivery fee.
- Historical refund adjustment subtracts goods margin * refunded GMV.
- Contribution before fixed costs = net revenue after refunds - rider cost - packaging.
- Night margin after fixed costs subtracts the configured cost per night-enabled store per night,
  including zero-order nights. Do not subtract fixed costs twice or apply them to day orders.
- Distinguish totals from per-order ratios. Use weighted ratios of sums when appropriate.
- A negative after-fixed margin does not imply negative contribution before fixed costs.
- Store closure savings depend on which fixed costs are avoidable. State both assumptions
  when avoidability is unknown. Historical what-if calculations hold other behavior constant.
- Experiment assignment is at customer level. ITT denominators include all assigned users.
- Different outputs may use different grains or definitions. Explain the chosen source.
- Forecasts and scenarios are not causal estimates. Do not invent unavailable measurements.
"""


def build_schema_context(question=None, history="", preferred=()):
    refresh_tables()
    costs = load_costs()
    guide = Path(__file__).with_name("dataset_guide.md").read_text(encoding="utf-8")
    definitions = "\n".join(
        f"{name}: {metric.name}; {metric.formula}. {metric.assumptions}"
        for name, metric in METRIC_DEFINITIONS.items()
    )
    cost_context = (f"Current cost sheet: goods margin {costs.gross_margin:.2%}; "
                    f"packaging ₹{costs.packaging:g}/order; "
                    f"night store cost ₹{costs.store_night:g}/store-night.")
    return (catalog_context(question, history, preferred) + "\n\n" + guide + "\n\n"
            + BUSINESS_CONTEXT + "\n" + cost_context
            + "\nExisting metrics:\n" + definitions)
