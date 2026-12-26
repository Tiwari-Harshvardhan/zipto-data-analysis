import re
from dataclasses import dataclass

from db import ALLOWED_TABLES


FORBIDDEN = (
    "insert", "update", "delete", "drop", "alter", "create", "attach",
    "detach", "copy", "pragma", "call", "truncate", "merge", "replace",
    "grant", "revoke", "vacuum", "checkpoint",
)

UNSAFE_FUNCTIONS = (
    "read_csv", "read_csv_auto", "read_json", "read_parquet", "read_json_auto",
    "glob", "scan", "http", "httpfs", "sqlite", "postgres", "mysql",
    "install", "load_extension", "enable_external_access",
)


@dataclass(frozen=True)
class GuardResult:
    approved_sql: str
    rejected_reason: str | None = None

    @property
    def approved(self) -> bool:
        return self.rejected_reason is None


def _word_present(sql: str, word: str) -> bool:
    return re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", sql, re.I) is not None


def validate_sql(sql: str, limit: int = 500) -> GuardResult:
    if not isinstance(sql, str):
        return GuardResult("", "SQL is empty.")
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        return GuardResult("", "SQL is empty.")
    if ";" in cleaned:
        return GuardResult("", "Only a single SQL statement is allowed.")
    if re.search(r"--|/\*", cleaned):
        return GuardResult("", "SQL comments are not allowed.")

    lowered = cleaned.lower()
    if not re.match(r"^\s*(select|with)\b", lowered, re.I):
        return GuardResult("", "Only SELECT or WITH statements are allowed.")
    if re.search(r"\bselect\s+\*", lowered):
        return GuardResult("", "SELECT * is rejected; select explicit columns.")

    for keyword in FORBIDDEN:
        if _word_present(lowered, keyword):
            return GuardResult("", f"Forbidden SQL keyword: {keyword.upper()}")
    for function_name in UNSAFE_FUNCTIONS:
        if re.search(rf"\b{re.escape(function_name)}\s*\(", lowered):
            return GuardResult("", f"Forbidden SQL function or command: {function_name}")

    cte_names = {
        match.group(1).lower()
        for match in re.finditer(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.I)
    }

    allowed = ALLOWED_TABLES
    name_pattern = re.compile(
        r"\b(from|join)\s+(?:only\s+)?([a-zA-Z_][a-zA-Z0-9_]*)",
        re.I,
    )
    references = {match.group(2).lower() for match in name_pattern.finditer(cleaned)}
    allowed_lower = {n.lower() for n in allowed}
    invalid = sorted(ref for ref in references if ref not in allowed_lower and ref not in cte_names)

    limit_values = [int(value) for value in re.findall(r"\blimit\s+(\d+)\b", lowered)]
    limit_safe = max(1, min(int(limit), 500))
    if limit_values and any(value > limit_safe for value in limit_values):
        return GuardResult("", f"LIMIT exceeds the allowed maximum of {limit_safe} rows.")
    if re.search(r"\boffset\s+\d+\b", lowered):
        return GuardResult("", "OFFSET is not allowed.")
    if invalid:
        return GuardResult("", "Table allowlist rejection: " + ", ".join(invalid))

    limit_safe = max(1, min(int(limit), 500))
    if re.search(r"\blimit\s+\d+\b", lowered) is None:
        cleaned = cleaned + f"\nLIMIT {limit_safe}"
    return GuardResult(cleaned)
