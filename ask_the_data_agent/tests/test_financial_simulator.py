import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
sys.path.insert(0, str(APP))

from financial_model import (load_costs, from_totals, break_even_orders,
                             break_even_levers, unit_revenue)
from simulator_data import baseline, load_data, store_baselines
from scenario_model import (ScenarioInputs, simulate, closure, fee_scenario,
                            comparison_row, comparison_frame, sensitivity_grid)
from response_generator import csv_export


@pytest.fixture(scope="module")
def history():
    _, ledger, _, _ = load_data()
    return baseline(ledger.night_date.min(), ledger.night_date.max())


def test_revenue_and_cost_config(tmp_path):
    path = tmp_path / "costs.json"
    path.write_text('{"gross_margin_on_goods":0.3,"packaging_cost_per_order":9,'
                    '"night_store_cost_per_store_per_night_inr":100}')
    costs = load_costs(path)
    f = from_totals(2, 1000, 20, 30, 50, 100, 100, costs)
    assert unit_revenue(500, 10, 15, .3, 25) == pytest.approx(154.5)
    assert f.net_revenue == pytest.approx(309)
    assert f.packaging_cost == 18
    assert f.before_fixed == pytest.approx(191)
    assert f.contribution == pytest.approx(91)


def test_historical_reconciliation(history):
    expected = pd.read_csv(ROOT / "outputs/profitability/cm_by_city.csv")
    for row in expected.itertuples():
        b = baseline(history.start, history.end, city=row.city)
        f = b.financials
        assert f.orders == row.night_orders
        assert f.net_revenue == pytest.approx(row.night_revenue, abs=1e-5)
        assert f.rider_cost == pytest.approx(row.night_rider_cost)
        assert f.packaging_cost == pytest.approx(row.night_packaging_cost)
        assert f.fixed_cost == pytest.approx(row.night_store_cost)
        assert f.contribution == pytest.approx(row.night_cm, abs=1e-5)
        assert simulate(b).contribution == pytest.approx(f.contribution)
    assert history.store_nights == 896
    assert len(store_baselines(history)) == 16


def test_hourly_rider_packaging_and_fixed(history):
    _, _, schedule, _ = load_data()
    for hour in range(4):
        b = baseline(history.start, history.end, hours=(hour,))
        assert b.financials.rider_cost == pytest.approx(b.financials.orders * schedule[hour])
        assert b.financials.packaging_cost == pytest.approx(b.financials.orders * b.costs.packaging)
        assert b.financials.fixed_cost == pytest.approx(history.financials.fixed_cost / 4)
    day = baseline(history.start, history.end, daypart="Day")
    assert day.financials.fixed_cost == 0
    assert day.financials.orders == 144383
    for hour in (6, 22):
        b = baseline(history.start, history.end, daypart="Day", hours=(hour,))
        assert b.financials.rider_cost == pytest.approx(b.financials.orders * schedule[hour])


def test_zero_order_store_night(history):
    # Synthetic zero-order slice tests fixed-cost handling; it is not historical data.
    f = from_totals(0, 0, 0, 0, 0, 0, history.costs.store_night, history.costs)
    b = replace(history, financials=f, hourly=history.hourly.iloc[:0],
                orders=history.orders.iloc[:0], days=1, store_nights=1)
    assert simulate(b).contribution == -history.costs.store_night
    assert simulate(b, ScenarioInputs(fixed_per_store_night=100)).contribution == -100
    assert f.unit_before is None and f.break_even is None


def test_zero_order_ledger_is_counted(monkeypatch, history):
    import simulator_data
    orders, ledger, schedule, stores = load_data()
    one = ledger.iloc[:1].copy()
    one["orders"] = 0
    one["is_zero_order_night"] = True
    monkeypatch.setattr(simulator_data, "load_data",
                        lambda: (orders.iloc[:0], one, schedule, stores))
    day = one.night_date.iloc[0]
    b = baseline(day, day)
    assert b.financials.orders == 0
    assert b.financials.fixed_cost == one.night_store_cost.iloc[0]
    assert b.store_nights == 1


@pytest.mark.parametrize("avoid", [0, .5, 1])
def test_multiple_store_closure(history, avoid):
    stores = store_baselines(history)
    selected = stores.store_id.iloc[:2].tolist()
    removed = stores.loc[stores.store_id.isin(selected)]
    result, detail = closure(history, selected, avoid)
    assert detail["fixed_saved"] == pytest.approx(removed.fixed_cost.sum() * avoid)
    assert result.contribution == pytest.approx(
        history.financials.contribution - removed.before_fixed.sum() + removed.fixed_cost.sum() * avoid)
    assert result.orders == history.financials.orders - removed.orders.sum()


def test_redistribution(history):
    selected = store_baselines(history).store_id.iloc[:2].tolist()
    result, detail = closure(history, selected, .5, redistribution=1)
    assert result.orders == pytest.approx(history.financials.orders)
    assert detail["redistributed_orders"] > 0
    with pytest.raises(ValueError):
        closure(history, store_baselines(history).store_id.tolist(), 1, 1)


def test_fee_volume_and_rider_sensitivity(history):
    f = history.financials
    current_fee = f.delivery_revenue / f.orders
    static = fee_scenario(history, current_fee + 5)
    elastic = fee_scenario(history, current_fee + 5, -.1)
    assert static.orders == f.orders
    assert static.contribution == pytest.approx(f.contribution + 5 * f.orders)
    assert elastic.orders == pytest.approx(f.orders * .9)
    rider = simulate(history, ScenarioInputs(rider_shift=3))
    assert rider.contribution == pytest.approx(f.contribution - 3 * f.orders)
    volume = simulate(history, ScenarioInputs(orders=f.orders * 2))
    assert volume.fixed_cost == f.fixed_cost
    assert volume.before_fixed == pytest.approx(f.before_fixed * 2)


def test_break_even_and_thresholds(history):
    assert break_even_orders(100, 5) == 20
    assert break_even_orders(100, 0) is None
    assert break_even_orders(100, -1) is None
    f = history.financials
    threshold = break_even_levers(f, history.costs)["Required fee per order"]
    result = simulate(history, ScenarioInputs(fee_per_order=threshold))
    assert result.contribution == pytest.approx(0, abs=1e-6)


def test_comparison_and_csv(history):
    f = history.financials
    rows = [comparison_row("Baseline", f, f),
            comparison_row("Higher fee", fee_scenario(history, 30), f)]
    frame = comparison_frame(rows)
    assert frame.contribution.is_monotonic_decreasing
    import io
    exported = pd.read_csv(io.BytesIO(csv_export(frame)))
    assert list(exported.scenario) == list(frame.scenario)


def test_two_variable_sensitivity(history):
    values = sensitivity_grid(history, "volume_pct", [0, 10], "rider_shift", [0, 2])
    f = history.financials
    assert values[0][0] == pytest.approx(f.contribution)
    assert values[1][1] == pytest.approx(f.before_fixed * 1.1 - f.fixed_cost - 2 * f.orders * 1.1)
