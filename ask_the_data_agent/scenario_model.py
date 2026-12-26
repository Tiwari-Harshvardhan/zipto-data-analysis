"""Static financial scenarios. All volumes are over the selected period."""
from dataclasses import dataclass, fields

import pandas as pd

from financial_model import Financials, from_totals, change_pct
from simulator_data import store_baselines


@dataclass(frozen=True)
class ScenarioInputs:
    orders: float | None = None
    gmv_per_order: float | None = None
    discount_per_order: float | None = None
    fee_per_order: float | None = None
    packaging_per_order: float | None = None
    rider_shift: float = 0.0
    rider_by_hour: dict | None = None
    hour_weights: dict | None = None
    fixed_per_store_night: float | None = None
    active_stores: int | None = None


def simulate(base, inputs=ScenarioInputs()):
    f, c = base.financials, base.costs
    n = f.orders if inputs.orders is None else inputs.orders
    if n < 0 or inputs.rider_shift < -min((base.rider_schedule[h] for h in base.hours), default=0):
        raise ValueError("Orders and rider costs must be nonnegative.")
    store_nights = (base.store_nights if inputs.active_stores is None else
                    inputs.active_stores * base.days * base.night_fraction)
    rate = c.store_night if inputs.fixed_per_store_night is None else inputs.fixed_per_store_night
    if store_nights < 0 or rate < 0:
        raise ValueError("Store counts and fixed costs must be nonnegative.")
    fixed = (f.fixed_cost if inputs.fixed_per_store_night is None and inputs.active_stores is None
             else store_nights * rate)
    if not f.orders:
        if n:
            raise ValueError("No observed orders in this scope to establish unit economics.")
        return from_totals(0, 0, 0, 0, 0, 0, fixed, c)
    hourly = base.hourly.set_index("hour")
    hours = list(base.hours)
    weights = {h: float(hourly.loc[h, "orders"]) if h in hourly.index else 0 for h in hours}
    if inputs.hour_weights is not None:
        weights = {h: float(inputs.hour_weights.get(h, 0)) for h in hours}
    if min(weights.values(), default=0) < 0 or (n and not sum(weights.values())):
        raise ValueError("Hourly weights must be nonnegative and sum to a positive value.")
    sums = dict(gmv=0., discount=0., fee=0., refund=0., rider=0.)
    for h, weight in weights.items():
        q = n * weight / sum(weights.values()) if sum(weights.values()) else 0
        row = hourly.loc[h] if h in hourly.index else None
        count = float(row.orders) if row is not None else 0
        for key, col, override in (
            ("gmv", "gmv", inputs.gmv_per_order),
            ("discount", "discount", inputs.discount_per_order),
            ("fee", "fee", inputs.fee_per_order),
        ):
            per = override if override is not None else (
                float(row[col]) / count if count else float(base.hourly[col].sum()) / f.orders)
            if per < 0:
                raise ValueError("Unit inputs must be nonnegative.")
            sums[key] += q * per
        sums["refund"] += q * (float(row.refund_gmv) / count if count
                                else float(base.hourly.refund_gmv.sum()) / f.orders)
        rider = (inputs.rider_by_hour or {}).get(h, base.rider_schedule[h]) + inputs.rider_shift
        if rider < 0:
            raise ValueError("Rider costs must be nonnegative.")
        sums["rider"] += q * rider
    pack = c.packaging if inputs.packaging_per_order is None else inputs.packaging_per_order
    if pack < 0:
        raise ValueError("Packaging cost must be nonnegative.")
    return from_totals(n, sums["gmv"], sums["discount"], sums["fee"], sums["refund"],
                       sums["rider"], fixed, c, packaging=pack)


def combine(items, fixed=None):
    items = list(items)
    names = [f.name for f in fields(Financials)]
    totals = {name: sum(getattr(item, name) for item in items) for name in names}
    if fixed is not None:
        totals["fixed_cost"] = fixed
    return Financials(**totals)


def from_store_record(row):
    return Financials(**{f.name: float(row[f.name]) for f in fields(Financials)})


def closure(base, selected, avoidability, redistribution=0.0):
    if not 0 <= avoidability <= 1 or not 0 <= redistribution <= 1:
        raise ValueError("Avoidability and redistribution must be fractions from 0 to 1.")
    stores = store_baselines(base)
    if not set(selected).issubset(set(stores.store_id)):
        raise ValueError("Selected stores lack historical night data in this period.")
    closed = stores.loc[stores.store_id.isin(selected)]
    remaining = stores.loc[~stores.store_id.isin(selected)]
    removed = combine(from_store_record(row) for _, row in closed.iterrows())
    retained = combine(from_store_record(row) for _, row in remaining.iterrows())
    saved = removed.fixed_cost * avoidability
    fixed = base.financials.fixed_cost - saved
    displaced = removed.orders * redistribution
    if displaced and not retained.orders:
        raise ValueError("Demand cannot be redistributed without remaining observed orders.")
    extra = {}
    if displaced:
        for field in fields(Financials):
            extra[field.name] = (getattr(retained, field.name) / retained.orders * displaced
                                 if field.name != "fixed_cost" else 0)
    result = combine([retained, Financials(**extra)] if extra else [retained], fixed=fixed)
    return result, {"fixed_saved": saved, "removed_before_fixed": removed.before_fixed,
                    "contribution_before_savings": base.financials.contribution - removed.before_fixed,
                    "redistributed_orders": displaced}


def fee_scenario(base, fee, response_per_five=0.0):
    f = base.financials
    old_fee = f.delivery_revenue / f.orders if f.orders else 0
    multiplier = max(0.0, 1 + response_per_five * (fee - old_fee) / 5)
    return simulate(base, ScenarioInputs(orders=f.orders * multiplier, fee_per_order=fee))


def comparison_row(name, result, baseline):
    return {"scenario": name, **result.record(),
            "difference": result.contribution - baseline.contribution,
            "change_pct": change_pct(result.contribution, baseline.contribution)}


def comparison_frame(rows):
    df = pd.DataFrame(rows)
    return df.sort_values("contribution", ascending=False).reset_index(drop=True) if len(df) else df


def sensitivity_grid(base, x_name, x_values, y_name, y_values):
    from dataclasses import replace
    if x_name == y_name:
        raise ValueError("Choose two different variables.")
    f = base.financials

    def apply(inputs, name, value):
        if name == "volume_pct":
            return replace(inputs, orders=f.orders * (1 + value / 100))
        if name == "fee":
            return replace(inputs, fee_per_order=value)
        if name == "rider_shift":
            return replace(inputs, rider_shift=value)
        if name == "fixed":
            return replace(inputs, fixed_per_store_night=value)
        raise ValueError("Unknown sensitivity variable.")

    return [[simulate(base, apply(apply(ScenarioInputs(), x_name, x), y_name, y)).contribution
             for x in x_values] for y in y_values]
