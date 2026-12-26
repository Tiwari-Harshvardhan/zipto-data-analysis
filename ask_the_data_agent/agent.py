import re
from dataclasses import dataclass

import pandas as pd

from db import execute_sql
from llm_client import LLMConfigurationError, LLMUnavailableError, OpenRouterClient
from metrics import METRIC_DEFINITIONS
from response_generator import compact_result_markdown, compact_result_summary
from schema_context import BUSINESS_CONTEXT, build_schema_context
from sql_guard import validate_sql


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
    df: pd.DataFrame | None = None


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
    return AgentResult(
        "Live LLM analysis is not available. "
        "Configure OPENROUTER_API_KEY and retry; fixed SQL fallbacks are disabled.",
        "",
        "Configuration",
        "No data was queried.",
        "none",
    )


def _extract_sql(text: str) -> str:
    stripped = text.strip()
    fence = re.search(r"```(?:sql)?\s*(.*?)```", stripped, re.I | re.S)
    if fence:
        stripped = fence.group(1).strip()
    return stripped.strip().rstrip(";")


def _infer_chart(df: pd.DataFrame | None) -> str:
    if df is None or df.empty or len(df.columns) < 2:
        return "none"
    first = str(df.columns[0]).lower()
    numeric = [
        column for column in df.columns[1:]
        if pd.api.types.is_numeric_dtype(df[column])
    ]
    if not numeric:
        return "none"
    if any(token in first for token in ("date", "week", "hour", "month", "year")):
        return "line"
    return "comparison" if len(df) <= 30 else "bar"


def ask(question: str, history_context: str = "", llm_client: OpenRouterClient | None = None) -> AgentResult:
    client = llm_client or OpenRouterClient()
    if not client.is_configured():
        return AgentResult(
            "OpenRouter is not configured. Add OPENROUTER_API_KEY to your local .env file.",
            "",
            "Configuration",
            "No data was queried.",
            "none",
        )

    schema_context = build_schema_context()
    sql_system = (
        "You are a senior CFO data analyst. Generate exactly one read-only DuckDB "
        "SQL SELECT or WITH query for the user's analytical question. "
        "Use only the supplied allowlisted logical table and column names. "
        "Select explicit columns, never SELECT *. "
        "If the question is ambiguous or lacks a necessary population/time period, "
        "reply only with CLARIFY: followed by one concise clarification question. "
        "Otherwise return SQL only, with no markdown, explanation or extra text."
    )

    sql_prompt = (
        f"CURRENT USER QUESTION:\n{question}\n\n"
        f"CONVERSATION CONTEXT:\n{history_context or 'No previous conversation turns.'}\n\n"
        f"{BUSINESS_CONTEXT}\n\n"
        f"AVAILABLE SCHEMA:\n{schema_context}"
    )

    try:
        generated = client.chat(sql_system, sql_prompt)
    except (LLMConfigurationError, LLMUnavailableError) as exc:
        return AgentResult(str(exc), "", "LLM unavailable", "No data was queried.", "none")

    if generated.upper().startswith("CLARIFY:"):
        return AgentResult(generated.split(":", 1)[1].strip(), "", "Clarification needed",
                           "No assumptions were applied.", "none")

    sql = _extract_sql(generated)
    last_error = ""
    guard = validate_sql(sql)

    for repair_attempt in range(3):
        if guard.approved:
            try:
                relation, con = execute_sql(guard.approved_sql)
                try:
                    df = relation.df()
                finally:
                    con.close()
            except Exception as exc:
                last_error = str(exc).split("\n")[0][:300]
            else:
                break
        else:
            last_error = guard.rejected_reason or "SQL validation failed."

        if repair_attempt >= 2:
            return AgentResult(
                "I could not safely execute a valid query after two correction attempts. "
                f"The final SQL was rejected or failed: {last_error}",
                guard.approved_sql if guard.approved else sql,
                "SQL repair stopped",
                "No unapproved SQL was executed.",
                "none",
            )

        repair_prompt = (
            f"Correct the previous SQL for this question:\n{question}\n\n"
            f"Previous SQL:\n{sql}\n\n"
            f"Database or validation error:\n{last_error}\n\n"
            f"{BUSINESS_CONTEXT}\n\n"
            f"AVAILABLE SCHEMA:\n{schema_context}\n\n"
            "Return exactly one corrected DuckDB SELECT or WITH query only."
        )
        try:
            generated = client.chat(sql_system, repair_prompt)
        except (LLMConfigurationError, LLMUnavailableError) as exc:
            return AgentResult(str(exc), "", "LLM unavailable", "No data was queried.", "none")
        sql = _extract_sql(generated)
        guard = validate_sql(sql)
    else:
        df = None

    if df is None:
        df = pd.DataFrame()

    interpretation_system = (
        "You are Zippto's CFO analytics interpreter. Produce a concise, evidence-based "
        "executive answer. State direct findings, key numbers, business meaning, "
        "comparisons/trends and limitations. Never invent values not present in the result. "
        "Distinguish correlation from causation and experiment ITT evidence from individual behavior. "
        "If the result is empty, state that no matching records were found."
    )
    interpretation_prompt = (
        f"ORIGINAL USER QUESTION:\n{question}\n\n"
        f"EXECUTED SQL:\n{guard.approved_sql}\n\n"
        f"{BUSINESS_CONTEXT}\n\n"
        f"ACTUAL QUERY RESULT:\n{compact_result_markdown(df)}"
    )
    try:
        answer = client.chat(interpretation_system, interpretation_prompt)
    except (LLMConfigurationError, LLMUnavailableError) as exc:
        answer = (
            "The query executed, but the final interpretation could not be generated: "
            f"{exc}"
        )

    return AgentResult(
        answer=answer,
        sql=guard.approved_sql,
        metric_name="Data-derived CFO analysis",
        assumptions=BUSINESS_CONTEXT,
        chart_kind=_infer_chart(df),
        df=df,
    )


def ask_llm(question: str) -> AgentResult | None:
    return ask(question)
