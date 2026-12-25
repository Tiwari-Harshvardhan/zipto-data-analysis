import re
from dataclasses import dataclass

from db import ALLOWED_TABLES


FORBIDDEN = (
    "insert", "update", "delete", "drop", "alter", "create", "attach",
    "detach", "copy", "pragma", "call", "truncate", "merge", "replace",
    "grant", "revoke", "vacuum", "checkpoint",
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
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        return GuardResult("", "SQL is empty.")
    if ";" in cleaned:
        return GuardResult("", "Only a single SQL statement is allowed.")

    lowered = cleaned.lower()
    if not re.match(r"^\s*(select|with)\b", lowered, re.I):
        return GuardResult("", "Only SELECT or WITH statements are allowed.")
    if re.search(r"\bselect\s+\*", lowered):
        return GuardResult("", "SELECT * is rejected; select explicit columns.")

    for keyword in FORBIDDEN:
        if _word_present(lowered, keyword):
            return GuardResult("", f"Forbidden SQL keyword: {keyword.upper()}")

    allowed = ALLOWED_TABLES
    name_pattern = re.compile(
        r"\b(from|join)\s+(?:only\s+)?([a-zA-Z_][a-zA-Z0-9_]*)",
        re.I,
    )
    references = {match.group(2).lower() for match in name_pattern.finditer(cleaned)}
    invalid = sorted(ref for ref in references if ref not in {n.lower() for n in allowed})

    if re.search(r"read_csv_auto\s*\(", lowered):
        invalid = [ref for ref in invalid if ref not in {"read_csv_auto"}]
    if invalid:
        return GuardResult("", "Table allowlist rejection: " + ", ".join(invalid))

    limit_safe = max(1, min(int(limit), 500))
    if re.search(r"\blimit\s+\d+\b", lowered) is None:
        cleaned = cleaned + f"\nLIMIT {limit_safe}"
    return GuardResult(cleaned)
