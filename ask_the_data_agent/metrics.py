from dataclasses import dataclass
from zoneinfo import ZoneInfo
from financial_model import load_costs


IST = ZoneInfo("Asia/Kolkata")
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4
LAUNCH_TIMESTAMP_IST = "2026-09-28 00:00:00"
_costs = load_costs()
GROSS_MARGIN_ON_GOODS = _costs.gross_margin
PACKAGING_COST_PER_ORDER = _costs.packaging
NIGHT_STORE_COST_PER_NIGHT = _costs.store_night
REFUND_REVERSAL_SUFFIXES = ("-R", "-r")


@dataclass(frozen=True)
class MetricDefinition:
    name: str
    formula: str
    assumptions: str


METRIC_DEFINITIONS = {
    "night_profitability": MetricDefinition(
        "Night profitability",
        "Net revenue - rider cost - packaging - allocated night-store cost",
        "Night is 00:00-03:59 IST; store cost is allocated after launch.",
    ),
    "night_refund_rate": MetricDefinition(
        "Night refund rate",
        "Refunded GMV / original delivered-order GMV",
        "Refund rows ending in -R/-r are reversals and are not counted as original orders.",
    ),
    "free_delivery_lift": MetricDefinition(
        "Free-delivery experiment lift",
        "(free_delivery night orders per assigned user / control night orders per assigned user - 1) * 100",
        "ITT includes all assigned users. The supplied experiment summary is causal/prototype evidence, not simulator calibration.",
    ),
    "fee_restoration": MetricDefinition(
        "Fee-restoration scenario",
        "Added revenue = restored fee - current fee per night order",
        "Illustrative static scenario; no demand, conversion, or refund response is inferred.",
    ),
}
