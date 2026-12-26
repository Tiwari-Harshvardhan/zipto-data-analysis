"""DuckDB access to the discovered analytical catalog."""
from pathlib import Path
import re

import duckdb

from catalog import ROOT, files, table_names, relation, get_catalog

APP_ROOT = Path(__file__).resolve().parent
READ_ONLY_DB = APP_ROOT / "analytics_readonly.duckdb"
TABLE_FILES = {}
ALLOWED_TABLES = set()


def refresh_tables():
    mapping = table_names(files())
    TABLE_FILES.clear()
    TABLE_FILES.update(mapping)
    ALLOWED_TABLES.clear()
    ALLOWED_TABLES.update(mapping)


refresh_tables()


def connect_readonly():
    refresh_tables()
    return duckdb.connect(str(READ_ONLY_DB), read_only=True) if READ_ONLY_DB.exists() else duckdb.connect()


def execute_sql(sql, connection=None):
    con = connection or connect_readonly()
    try:
        for name, path in TABLE_FILES.items():
            if re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", sql, re.I):
                con.register(name, relation(con, path))
        return con.execute(sql), con
    except Exception:
        if connection is None:
            con.close()
        raise


def discover_schema(table_name):
    item = get_catalog().get(table_name)
    if item is None:
        raise ValueError(f"Unknown dataset: {table_name}")
    return list(item.columns.items())
