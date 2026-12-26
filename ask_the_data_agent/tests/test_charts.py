import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from charts import chart_for_result, chart_spec, infer_chart_kind


def test_restored_currency_comparison_is_visible():
    frame = pd.DataFrame([{
        "original_night_cm": "₹−276,700.42",
        "neg_cm_sum": "₹−276,700.42",
        "delta_night_cm": "₹276,700.42",
    }])
    fig = chart_for_result(frame, "none", "A long scenario title " * 8)
    assert fig is not None
    assert list(fig.data[0].x) == [-276700.42, -276700.42, 276700.42]
    assert fig.data[0].orientation == "h"
    assert fig.layout.xaxis.tickprefix == "₹"
    assert len(fig.layout.title.text) < 73


def test_no_empty_space_for_single_or_unsuitable_results():
    assert chart_for_result(pd.DataFrame({"city": ["Hyderabad"], "night_cm": [-10]})) is None
    assert chart_for_result(pd.DataFrame({"city": ["A", "B"], "orders": [0, 0]})) is None
    assert chart_for_result(pd.DataFrame({"name": ["A", "B"], "note": ["x", "y"]})) is None
    assert chart_for_result(pd.DataFrame({"orders": [10], "margin": [20]})) is None


def test_category_and_time_charts_from_actual_values():
    cities = pd.DataFrame({"city": ["Mumbai", "Hyderabad"], "night_cm": [10, -20]})
    assert infer_chart_kind(cities) == "comparison"
    assert chart_for_result(cities).data[0].orientation == "h"
    weekly = pd.DataFrame({"week": [1, 2, 1, 2], "city": ["A", "A", "B", "B"],
                           "margin": [3, 5, 2, 4]})
    fig = chart_for_result(weekly)
    assert len(fig.data) == 2
    assert all(trace.type == "scatter" for trace in fig.data)
    assert chart_spec(pd.DataFrame({"day_orders": [12], "night_orders": [4]})) is not None


def test_does_not_aggregate_ambiguous_rows():
    frame = pd.DataFrame({"city": ["A", "A"], "margin": [10, 20]})
    assert chart_for_result(frame) is None


def test_distribution_of_order_level_values():
    frame = pd.DataFrame({"order_id": [f"O{i}" for i in range(12)],
                          "gmv": list(range(100, 112))})
    assert chart_for_result(frame).data[0].type == "histogram"
