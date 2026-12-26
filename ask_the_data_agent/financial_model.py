"""Deterministic financial calculations shared by simulator views."""
from dataclasses import dataclass, asdict
from pathlib import Path
import json
import math

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class CostConfig:
    gross_margin: float
    packaging: float
    store_night: float


def load_costs(path=ROOT / "dataset/raw/cost_sheet.json"):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    costs = CostConfig(float(data["gross_margin_on_goods"]),
                       float(data["packaging_cost_per_order"]),
                       float(data["night_store_cost_per_store_per_night_inr"]))
    if not 0 <= costs.gross_margin <= 1 or min(costs.packaging, costs.store_night) < 0:
        raise ValueError("Invalid cost-sheet values.")
    return costs


def unit_revenue(gmv, discount, fee, margin, refund_gmv=0.0):
    return margin * (gmv - discount - refund_gmv) + fee


def break_even_orders(fixed, unit_contribution):
    if fixed < 0:
        raise ValueError("Fixed costs cannot be negative.")
    return fixed / unit_contribution if unit_contribution > 0 else None


@dataclass(frozen=True)
class Financials:
    orders: float
    gmv: float
    discount: float
    delivery_revenue: float
    refund_adjustment: float
    net_revenue: float
    rider_cost: float
    packaging_cost: float
    fixed_cost: float

    @property
    def before_fixed(self):
        return self.net_revenue - self.rider_cost - self.packaging_cost

    @property
    def contribution(self):
        return self.before_fixed - self.fixed_cost

    @property
    def unit_before(self):
        return self.before_fixed / self.orders if self.orders else None

    @property
    def unit_after(self):
        return self.contribution / self.orders if self.orders else None

    @property
    def margin_pct(self):
        return 100 * self.contribution / self.net_revenue if self.net_revenue else None

    @property
    def break_even(self):
        return break_even_orders(self.fixed_cost, self.unit_before or 0)

    def record(self):
        return {**asdict(self), "before_fixed": self.before_fixed,
                "contribution": self.contribution, "unit_before": self.unit_before,
                "unit_after": self.unit_after, "margin_pct": self.margin_pct,
                "break_even": self.break_even}


def from_totals(orders, gmv, discount, fee, refund_gmv, rider, fixed, costs,
                packaging=None):
    packaging = costs.packaging if packaging is None else packaging
    refund_adjustment = -costs.gross_margin * refund_gmv
    return Financials(orders, gmv, discount, fee, refund_adjustment,
                      unit_revenue(gmv, discount, fee, costs.gross_margin, refund_gmv),
                      rider, orders * packaging, fixed)


def change_pct(current, baseline):
    return 100 * (current - baseline) / abs(baseline) if baseline else None


def break_even_levers(financials, costs):
    f = financials
    if not f.orders:
        return {}
    n = f.orders
    goods = costs.gross_margin * (f.gmv - f.discount) / n
    refund = f.refund_adjustment / n
    fee = f.delivery_revenue / n
    rider = f.rider_cost / n
    pack = f.packaging_cost / n
    fixed_unit = f.fixed_cost / n
    return {
        "Required fee per order": fixed_unit - goods - refund + rider + pack,
        "Maximum rider cost per order": goods + fee + refund - pack - fixed_unit,
        "Maximum discount per order": (
            (costs.gross_margin * f.gmv / n + fee + refund - rider - pack - fixed_unit)
            / costs.gross_margin if costs.gross_margin else None),
        "Required fixed-cost reduction": max(0.0, -f.contribution),
    }
