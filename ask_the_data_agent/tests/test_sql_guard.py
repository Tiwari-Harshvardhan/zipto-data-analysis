import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_ROOT))

from sql_guard import validate_sql
from agent import QUICK_PROMPTS, route_prompt


def test_allowlisted_select_auto_limits():
    result = validate_sql(
        "SELECT city, night_cm_per_order FROM cm_by_city "
        "ORDER BY night_cm_per_order ASC"
    )
    assert result.approved
    assert "LIMIT 500" in result.approved_sql


def test_reject_mutation():
    for sql in (
        "DELETE FROM orders_delivered_clean",
        "DROP TABLE stores",
        "CREATE TABLE x(a INTEGER)",
        "ATTACH 'x.db'",
        "COPY stores TO 'x.csv'",
        "PRAGMA disable_checkpoint",
    ):
        assert not validate_sql(sql).approved


def test_reject_select_star():
    assert not validate_sql("SELECT * FROM orders_delivered_clean").approved


def test_reject_unallowlisted_table():
    assert not validate_sql(
        "SELECT secret FROM unknown_table"
    ).approved


def test_reject_multiple_statements():
    assert not validate_sql(
        "SELECT city FROM cm_by_city; SELECT hour FROM cm_by_hour"
    ).approved


def test_quick_prompt_routing():
    routes = [route_prompt(q) for q in QUICK_PROMPTS]
    assert set(routes) == {
        "night_profitability",
        "free_delivery_lift",
        "night_refund_rate",
        "hour_profitability",
        "fee_restoration",
    }


def test_reject_external_file_functions():
    assert not validate_sql(
        "SELECT * FROM read_csv_auto('/tmp/secret.csv')"
    ).approved
    assert not validate_sql(
        "SELECT city FROM cm_by_city WHERE city IN (SELECT city FROM read_parquet('/tmp/x.parquet'))"
    ).approved


def test_reject_oversized_limit():
    assert not validate_sql(
        "SELECT city, night_cm_per_order FROM cm_by_city LIMIT 501"
    ).approved


def test_allow_common_cte():
    result = validate_sql(
        "WITH night AS (SELECT city FROM orders_delivered_clean "
        "WHERE is_night = true) SELECT city FROM night"
    )
    assert result.approved
