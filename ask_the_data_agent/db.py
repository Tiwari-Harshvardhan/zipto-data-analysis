from pathlib import Path
import re
from typing import Iterable

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_ROOT = Path(__file__).resolve().parent
READ_ONLY_DB = APP_ROOT / "analytics_readonly.duckdb"

TABLE_FILES = {
    "orders_delivered_clean": PROJECT_ROOT / "dataset" / "processed" / "orders_delivered_clean.csv",
    "refunds_clean": PROJECT_ROOT / "dataset" / "processed" / "refunds_clean.csv",
    "orders_raw": PROJECT_ROOT / "dataset" / "raw" / "orders.csv",
    "order_city_cleaned": PROJECT_ROOT / "dataset" / "raw" / "order_city_cleaned.csv",
    "customers": PROJECT_ROOT / "dataset" / "raw" / "customers.csv",
    "stores": PROJECT_ROOT / "dataset" / "raw" / "stores.csv",
    "riders": PROJECT_ROOT / "dataset" / "raw" / "riders.csv",
    "experiment_assignment": PROJECT_ROOT / "dataset" / "raw" / "experiment_assignment.csv",
    "cost_rider_by_hour": PROJECT_ROOT / "dataset" / "raw" / "cost_rider_by_hour.csv",
    "experiment_summary": PROJECT_ROOT / "outputs" / "experiment" / "experiment_summary.csv",
    "cm_by_city": PROJECT_ROOT / "outputs" / "profitability" / "cm_by_city.csv",
    "cm_by_hour": PROJECT_ROOT / "outputs" / "profitability" / "cm_by_hour.csv",
    "breakeven_by_city": PROJECT_ROOT / "outputs" / "breakeven" / "breakeven_by_city.csv",
    "daypart_unit_economics": PROJECT_ROOT / "outputs" / "unit_economics" / "daypart_unit_economics.csv",
}

ALLOWED_TABLES = frozenset(TABLE_FILES)


def connect_readonly() -> duckdb.DuckDBPyConnection:
    if not READ_ONLY_DB.is_file():
        raise FileNotFoundError(
            f"Read-only DuckDB catalog is missing: {READ_ONLY_DB}. "
            "Initialize it once as an empty local catalog; never use it to write project data."
        )
    return duckdb.connect(str(READ_ONLY_DB), read_only=True)


def expand_logical_tables(sql: str) -> str:
    expanded = sql
    for table_name, csv_path in TABLE_FILES.items():
        pattern = rf"(?<![\w.]){re.escape(table_name)}(?![\w.])"
        csv_literal = str(csv_path).replace("\\", "/").replace("'", "''")
        replacement = f"read_csv_auto('{csv_literal}', header=true)"
        expanded = re.sub(pattern, replacement, expanded)
    return expanded


def execute_sql(sql: str) -> tuple["duckdb.DuckDBPyRelation", object]:
    con = connect_readonly()
    try:
        relation = con.execute(expand_logical_tables(sql))
        return relation, con
    except Exception:
        con.close()
        raise


def discover_schema(table_name: str) -> Iterable[tuple]:
    if table_name not in TABLE_FILES:
        raise ValueError(f"Table is not allowlisted: {table_name}")
    con = connect_readonly()
    try:
        csv_path = TABLE_FILES[table_name]
        relation = con.execute(
            "DESCRIBE SELECT * FROM read_csv_auto(?, header=true)",
            [str(csv_path)],
        )
        return relation.fetchall()
    finally:
        con.close()
