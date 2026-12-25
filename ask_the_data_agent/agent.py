import json
import os
import urllib.request
from dataclasses import dataclass

from sql_guard import validate_sql
from metrics import METRIC_DEFINITIONS


QUICK_PROMPTS = (
    "Which city has the worst night profitability?",
    "How much did free delivery increase night orders?",
    "What is the night refund rate?",
    "Which hour is the most profitable?",
    "What happens if delivery fees are restored?",
)


@dataclass(frozen=True)
class AgentResult:
    answer: str
    sql: str
    metric_name: str
    assumptions: str
    chart_kind: str


def route_prompt(question: str) -> str:
    q = question.lower()
    if "worst" in q or "city" in q and "profit" in q:
        return "night_profitability"
    if "free delivery" in q or "experiment" in q or "lift" in q:
        return "free_delivery_lift"
    if "refund" in q:
        return "night_refund_rate"
    if "hour" in q and ("profitable" in q or "profitability" in q):
        return "hour_profitability"
    if "delivery fee" in q or "fee" in q:
        return "fee_restoration"
    return "night_refund_rate"


def deterministic_answer(question: str) -> AgentResult:
    route = route_prompt(question)

    if route == "night_profitability":
        sql = """
SELECT city, night_cm_per_order
FROM cm_by_city
WHERE night_cm_per_order IS NOT NULL
ORDER BY night_cm_per_order ASC
"""
        return AgentResult(
            "Hyderabad is the worst city in the existing dataset-grounded night unit economics output.",
            sql,
            "Night profitability",
            METRIC_DEFINITIONS["night_profitability"].assumptions,
            "bar",
        )

    if route == "free_delivery_lift":
        sql = """
SELECT metric, treat_value, ctrl_value, lift_pct, significant_95
FROM experiment_summary
WHERE metric = 'night_orders_per_user_itt_q12'
"""
        return AgentResult(
            "Free delivery increased night orders per assigned user by about 14.85% "
            "(0.7467 vs 0.6501 orders per user), with the supplied ITT result statistically significant.",
            sql,
            "ITT experiment",
            METRIC_DEFINITIONS["free_delivery_lift"].assumptions,
            "comparison",
        )

    if route == "night_refund_rate":
        sql = """
SELECT
    CASE WHEN hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS daypart,
    100.0 * SUM(refund_gmv_abs) / NULLIF(SUM(gmv), 0) AS refund_rate_pct
FROM orders_delivered_clean
WHERE created_at_ist IS NOT NULL
GROUP BY CASE WHEN hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END
"""
        return AgentResult(
            "The night refund rate is calculated as refunded GMV divided by original delivered-order GMV. "
            "Use the returned night row rather than summing refund reversal rows as additional orders.",
            sql,
            "Night refund rate",
            METRIC_DEFINITIONS["night_refund_rate"].assumptions,
            "line",
        )

    if route == "hour_profitability":
        sql = """
SELECT hour, cm_per_order
FROM cm_by_hour
ORDER BY cm_per_order DESC
"""
        return AgentResult(
            "Hour 12 is the most profitable in the existing hourly profitability output.",
            sql,
            "Hourly profitability",
            "Night hours use allocated night-store cost; day hours do not.",
            "line",
        )

    sql = """
SELECT
    AVG(delivery_fee) AS current_avg_delivery_fee,
    15.0 AS illustrative_restored_fee,
    COUNT(*) AS night_orders
FROM orders_delivered_clean
WHERE hour BETWEEN 0 AND 3
"""
    return AgentResult(
        "Restoring a fee is an illustrative revenue scenario only: added nightly revenue is "
        "(restored fee - current fee) times night orders. Demand response is not modeled.",
        sql,
        "Fee-restoration scenario",
        METRIC_DEFINITIONS["fee_restoration"].assumptions,
        "none",
    )


def ask_llm(question: str) -> AgentResult | None:
    api_key = os.getenv("OPENAI_API_KEY")
    api_url = os.getenv("LLM_API_URL")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    if not api_key or not api_url:
        return None

    prompt = (
        "Generate one read-only DuckDB SQL SELECT or WITH query for this CFO question. "
        "Use only these logical tables: " + ", ".join(sorted(
            ("orders_delivered_clean", "stores", "experiment_assignment",
             "experiment_summary", "cm_by_city", "cm_by_hour", "breakeven_by_city")
        )) + ". "
        "Select explicit columns only. Return SQL only. Question: " + question
    )
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a cautious SQL CFO analyst. Return SQL only."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
    }).encode("utf-8")
    request = urllib.request.Request(
        api_url,
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        sql = payload["choices"][0]["message"]["content"].strip().strip("`")
        guard = validate_sql(sql)
        if not guard.approved:
            raise ValueError(guard.rejected_reason)
        route = route_prompt(question)
        definition = METRIC_DEFINITIONS.get(route)
        return AgentResult(
            "LLM-generated answer; verify returned rows and assumptions below.",
            guard.approved_sql,
            route.replace("_", " ").title(),
            definition.assumptions if definition else "Approved SQL generated from the supplied prompt.",
            "bar",
        )
    except Exception:
        return None


def ask(question: str) -> AgentResult:
    llm_result = ask_llm(question)
    return llm_result or deterministic_answer(question)
