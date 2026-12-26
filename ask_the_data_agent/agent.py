"""Model-directed, bounded analytical query workflow."""
from dataclasses import dataclass, field
import json
import math
import re

import pandas as pd

from catalog import get_catalog
from db import connect_readonly, execute_sql
from llm_client import LLMConfigurationError, LLMUnavailableError, OpenRouterClient
from schema_context import build_schema_context
from sql_guard import validate_sql

QUICK_PROMPTS = (
    "Which city has the worst night profitability?",
    "How much did free delivery increase night orders?",
    "What is the night refund rate?",
    "Which hour is the most profitable?",
    "What happens if delivery fees are restored?",
)
MAX_STEPS = 5
PREVIEW_ROWS = 60


@dataclass(frozen=True)
class AgentResult:
    answer: str
    sql: str
    metric_name: str
    assumptions: str
    chart_kind: str
    df: pd.DataFrame | None = None
    queries: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    methodology: str = ""


def parse_action(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|```\s*$", "", text, flags=re.I).strip()
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value


def chart_kind(df):
    if df is None or df.empty or len(df.columns) < 2:
        return "none"
    numeric = [c for c in df.columns[1:] if pd.api.types.is_numeric_dtype(df[c])]
    if not numeric:
        return "none"
    first = str(df.columns[0]).lower()
    if any(word in first for word in ("date", "week", "hour", "month", "year")):
        return "line"
    return "comparison" if len(df) <= 30 else "none"


def source_names(sql):
    return sorted(name for name in get_catalog()
                  if re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", sql, re.I))


def evidence_for(sql, df):
    sources = source_names(sql)
    catalog = get_catalog()
    used_columns = {
        name: [column for column in catalog[name].columns
               if re.search(r"(?<![\w])" + re.escape(column) + r"(?![\w])", sql, re.I)]
        for name in sources
    }
    return {
        "sql": sql,
        "sources": sources,
        "source_columns": used_columns,
        "columns": list(map(str, df.columns)),
        "row_count": len(df),
        "preview": json.loads(df.head(PREVIEW_ROWS).to_json(orient="records", date_format="iso")),
    }


NUMBER = re.compile(r"(?<![\w])[-−]?₹?\d[\d,]*(?:\.\d+)?(?![\w])")


def unsupported_numbers(answer, evidence):
    """Flag numeric claims absent from returned data or standard cost assumptions."""
    values = [0.22, 22.0, 7.0, 2300.0]
    def collect(value):
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, (float, int)) and math.isfinite(value):
            values.append(float(value))
        elif isinstance(value, str):
            for match in NUMBER.finditer(value):
                values.append(float(match.group().replace(",", "").replace("₹", "").replace("−", "-")))
        elif isinstance(value, dict):
            for item in value.values():
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)
    for item in evidence:
        collect(item["preview"])
        values.append(float(item["row_count"]))
    missing = []
    for match in NUMBER.finditer(answer):
        token = match.group().replace(",", "").replace("₹", "").replace("−", "-")
        number = float(token)
        decimals = len(token.split(".")[1]) if "." in token else 0
        tolerance = 0.5 * 10 ** -decimals + 1e-9
        percentage = answer[match.end():].lstrip().startswith("%")
        candidates = [v * 100 for v in values] if percentage else values
        if not any(abs(number - v) <= tolerance for v in candidates):
            missing.append(match.group())
    return missing


def ask(question, history_context="", llm_client=None):
    client = llm_client or OpenRouterClient()
    if not client.is_configured():
        return AgentResult("Configure OPENROUTER_API_KEY to use the AI analyst.",
                           "", "Configuration", "No analysis was run.", "none")
    if not question.strip():
        return AgentResult("Please enter an analytical question.", "", "Question",
                           "No analysis was run.", "none")

    preferred = set()
    def make_context():
        schema = build_schema_context(question, history_context, preferred)
        return (f"QUESTION:\n{question}\n\nCONVERSATION:\n{history_context or 'None'}"
                f"\n\nDATA CATALOG AND DEFINITIONS:\n{schema}")

    context = make_context()
    system = (
        "You are a business data analyst using DuckDB. Return one JSON object. "
        "Use the catalog to identify evidence for the question. Treat conversation "
        "as context, and resolve references only when relevant. Never ask which "
        "dataset to use when the catalog answers that. Use explicit columns and "
        "registered table names. Calculate totals and ratios in SQL. "
        "For what-if questions distinguish observed values and assumptions. "
        "Prefer matching published aggregates, then canonical cleaned facts. "
        "The catalog lists every source; detailed schemas are provided for likely "
        "matches. Request additional schemas if needed before writing SQL. "
        "Do not invent numbers or claim causal effects from historical data."
    )
    action_instruction = (
        'Choose {"action":"query","sql":"SELECT ...","purpose":"short description"} '
        'or {"action":"inspect","tables":["table_name"]} to see more schemas, '
        'or {"action":"answer"} if existing results suffice, or '
        '{"action":"clarify","message":"one necessary question"} if the business '
        'request is genuinely ambiguous. Return JSON only.'
    )
    evidence, feedback, last_df = [], "", None
    con = None
    try:
        plan = client.chat(system, context + "\n\nIdentify the requested metrics, "
                           "scope, relevant sources and assumptions. Return JSON "
                           'with keys "metric", "scope", "sources", "assumptions".')
        try:
            plan = parse_action(plan)
        except (ValueError, TypeError):
            plan = {"note": "Plan format was unavailable; use the catalog directly."}
        planned = plan.get("sources", [])
        if isinstance(planned, list):
            preferred.update(name for name in planned if isinstance(name, str))
            if preferred:
                context = make_context()
        for _ in range(MAX_STEPS):
            response = client.chat(system, context + "\n\nPLAN:\n" + json.dumps(plan)
                                   + "\n\nRESULTS:\n" + json.dumps(evidence, default=str)
                                   + "\n\nFEEDBACK:\n" + feedback + "\n\n" + action_instruction)
            try:
                action = parse_action(response)
            except (ValueError, TypeError):
                feedback = "The response was not a JSON object. Follow the requested format."
                continue
            kind = action.get("action")
            if kind == "inspect":
                requested = action.get("tables", [])
                if isinstance(requested, list):
                    preferred.update(name for name in requested if isinstance(name, str))
                    context = make_context()
                feedback = "Additional requested schemas are now included when available."
                continue
            if kind == "clarify" and not evidence:
                return AgentResult(str(action.get("message", "Please clarify the business scope.")),
                                   "", "Clarification", "No query was run.", "none")
            if kind == "answer" and evidence:
                break
            if kind != "query" or not isinstance(action.get("sql"), str):
                feedback = "Provide a query before answering, or a necessary clarification."
                continue
            guard = validate_sql(action["sql"])
            if not guard.approved:
                feedback = "The proposed query was not accepted. Generate a corrected analytical query."
                continue
            sql = guard.approved_sql
            try:
                if con is None:
                    con = connect_readonly()
                relation, _ = execute_sql(sql, connection=con)
                last_df = relation.df()
            except Exception as exc:
                feedback = "Query execution failed: " + str(exc).split("\n")[0][:180]
                continue
            evidence.append(evidence_for(sql, last_df))
            feedback = "Inspect the results. Query again if additional evidence is needed."
        if not evidence:
            return AgentResult("I could not obtain a usable query result within the analysis limit. "
                               "Please clarify the question or try again.", "", "Analysis incomplete",
                               feedback or "No usable results.", "none")
        if all(item["row_count"] == 0 for item in evidence):
            answer = "No matching records were found for the requested scope."
        else:
            final_system = (
                "You are a CFO analyst. Answer using only the supplied query evidence. "
                "Give the direct finding, key numbers, method and limitations as appropriate. "
                "Never invent numerical results. Label assumptions and static scenarios. "
                "Use numeric values explicitly present in the evidence. If a derived value "
                "is absent, describe the relationship without giving a number. "
                "If evidence is incomplete, say so. Results may be previews of larger tables."
            )
            final_prompt = (context + "\n\nPLAN:\n" + json.dumps(plan) + "\n\nEVIDENCE:\n"
                            + json.dumps(evidence, default=str))
            try:
                answer = client.chat(final_system, final_prompt)
                missing = unsupported_numbers(answer, evidence)
                if missing:
                    answer = client.chat(final_system, final_prompt + "\n\nRevise the answer. "
                                         "These numbers were not found in the evidence: "
                                         + ", ".join(missing))
                    if unsupported_numbers(answer, evidence):
                        answer = ("The queries completed, but I could not verify the numerical "
                                  "claims in the generated explanation. Inspect the result table "
                                  "and query evidence below.")
            except (LLMConfigurationError, LLMUnavailableError) as exc:
                answer = f"The queries completed, but the explanation is unavailable. {exc}"
        sources = sorted({s for item in evidence for s in item["sources"]})
        return AgentResult(answer, evidence[-1]["sql"], str(plan.get("metric", "Analysis")),
                           "; ".join(map(str, plan.get("assumptions", [])))
                           if isinstance(plan.get("assumptions"), list)
                           else str(plan.get("assumptions", "")),
                           chart_kind(last_df), last_df, evidence, sources,
                           "Model-planned analysis using the listed queries and their results.")
    except (LLMConfigurationError, LLMUnavailableError) as exc:
        return AgentResult(str(exc), "", "AI unavailable", "Analysis could not be completed.", "none",
                           queries=evidence)
    finally:
        if con is not None:
            con.close()


def ask_llm(question):
    return ask(question)
