import sys
from pathlib import Path
import pytest

APP_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_ROOT))

from simulator import calculate_margin


def test_positive_unit_margin_and_break_even():
    result = calculate_margin(
        delivery_fee=20,
        rider_cost=10,
        orders_per_night=100,
        fixed_cost=500,
    )
    assert result["contribution_per_order"] == 3
    assert result["break_even"] == pytest.approx(166.6666666667)
    assert result["nightly_margin"] == -200


def test_negative_unit_margin_is_impossible():
    result = calculate_margin(
        delivery_fee=5,
        rider_cost=20,
        orders_per_night=100,
        fixed_cost=500,
    )
    assert result["contribution_per_order"] < 0
    assert result["break_even"] is None


def test_zero_unit_margin_is_impossible():
    result = calculate_margin(
        delivery_fee=12,
        rider_cost=5,
        orders_per_night=100,
        fixed_cost=500,
    )
    assert result["contribution_per_order"] == 0
    assert result["break_even"] is None
