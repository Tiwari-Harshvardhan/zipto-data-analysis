import json
import sys
from pathlib import Path

import pandas as pd
import pytest

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
sys.path.insert(0, str(APP))

from agent import ask, parse_action, unsupported_numbers
from catalog import files, table_names, get_catalog, ranked_catalog, catalog_context
from llm_client import LLMUnavailableError
from response_generator import csv_export


class ScriptedModel:
    def __init__(self, actions=(), failure=None):
        self.actions = iter(actions)
        self.failure = failure
        self.prompts = []

    def is_configured(self):
        return True

    def chat(self, system, prompt):
        self.prompts.append(prompt)
        if self.failure:
            raise LLMUnavailableError(self.failure)
        if system.startswith("You are a CFO analyst"):
            evidence = json.loads(prompt.split("\n\nEVIDENCE:\n")[-1])
            return json.dumps([item["preview"] for item in evidence])
        if "Identify the requested metrics" in prompt:
            return '{"metric":"Test metric","assumptions":[]}'
        action = next(self.actions, {"action": "answer"})
        return action if isinstance(action, str) else json.dumps(action)


def query(sql):
    return {"action": "query", "sql": sql}


def csv(path):
    return pd.read_csv(ROOT / path)


def test_discovery_and_new_files(tmp_path):
    folder = tmp_path / "outputs" / "profitability"
    folder.mkdir(parents=True)
    (folder / "new_metric.csv").write_text("city,value\nHyderabad,3\n")
    assert table_names(files(tmp_path), tmp_path)["new_metric"].name == "new_metric.csv"
    catalog = get_catalog()
    assert catalog["cm_by_store_night"].rows == 16
    assert "night_cm" in catalog["cm_by_store_night"].columns
    assert "cm_by_week" in catalog and "cohort_retention_long" in catalog
    assert catalog["orders_delivered_clean"].relationships


def test_new_dataset_can_be_queried(tmp_path, monkeypatch):
    import db
    folder = tmp_path / "outputs"
    folder.mkdir()
    (folder / "new_metric.csv").write_text("city,value\nHyderabad,3\n")
    monkeypatch.setattr(db, "files", lambda: files(tmp_path))
    monkeypatch.setattr(db, "table_names", lambda paths: table_names(paths, tmp_path))
    monkeypatch.setattr(db, "TABLE_FILES", {})
    monkeypatch.setattr(db, "ALLOWED_TABLES", set())
    monkeypatch.setattr(db, "READ_ONLY_DB", tmp_path / "missing.duckdb")
    relation, connection = db.execute_sql("SELECT city, value FROM new_metric")
    try:
        assert relation.fetchall() == [("Hyderabad", 3)]
    finally:
        connection.close()


def test_guidance_and_schema_selection():
    assert ranked_catalog("Which city has the worst night profitability?")[0].name == "cm_by_city"
    assert ranked_catalog("Which stores have negative night contribution margins?")[0].name == "cm_by_store_night"
    assert ranked_catalog("How does free delivery affect orders per assigned user?")[0].name == "experiment_summary"
    context = catalog_context("Which city has the worst night profitability?",
                              preferred=["cohort_retention_heatmap"])
    assert "Week 0 (Launch)" in context
    assert "orders_delivered_clean" in context


def test_model_can_request_additional_schema():
    model = ScriptedModel([
        {"action": "inspect", "tables": ["cohort_retention_heatmap"]},
        query('SELECT cohort_week FROM cohort_retention_heatmap LIMIT 1'),
    ])
    result = ask("Which city has the worst night profitability?", llm_client=model)
    assert result.df is not None
    assert "Week 0 (Launch)" in model.prompts[2]


CASES = [
    ("Which city has the worst night profitability?",
     "SELECT city, night_cm FROM cm_by_city ORDER BY night_cm ASC LIMIT 1",
     "outputs/profitability/cm_by_city.csv", lambda d: d.night_cm.min()),
    ("Which stores in Hyderabad have negative night contribution margins?",
     "SELECT store_id, night_cm FROM cm_by_store_night WHERE city = 'Hyderabad' AND night_cm < 0",
     "outputs/profitability/cm_by_store_night.csv",
     lambda d: d.loc[(d.city == "Hyderabad") & (d.night_cm < 0), "night_cm"].sum()),
    ("Which hour is the most profitable?",
     "SELECT hour, cm_after_store FROM cm_by_hour ORDER BY cm_after_store DESC LIMIT 1",
     "outputs/profitability/cm_by_hour.csv", lambda d: d.cm_after_store.max()),
    ("How does free delivery affect night orders per assigned user?",
     "SELECT metric, treat_value, ctrl_value, lift_pct FROM experiment_summary WHERE metric = 'night_orders_per_user_itt_q12'",
     "outputs/experiment/experiment_summary.csv",
     lambda d: d.loc[d.metric == "night_orders_per_user_itt_q12", "lift_pct"].iloc[0]),
    ("Do night customers also place more daytime orders?",
     'SELECT "Metric", "Night users", "Non-night users" FROM night_vs_non_night_day_behavior WHERE "Metric" = \'Day orders per customer\'',
     "outputs/bonus_analysis/night_vs_non_night_day_behavior.csv",
     lambda d: d.loc[d.Metric == "Day orders per customer", "Non-night users"].iloc[0]),
    ("Which city has the highest refund rate?",
     "SELECT city, SUM(refund_gmv_abs) / SUM(gmv) AS refund_rate FROM orders_delivered_clean GROUP BY city ORDER BY refund_rate DESC LIMIT 1",
     "dataset/processed/orders_delivered_clean.csv",
     lambda d: (d.groupby("city").refund_gmv_abs.sum() / d.groupby("city").gmv.sum()).max()),
    ("How has night profitability changed week by week?",
     "SELECT week_start_ist, night_cm FROM cm_by_week ORDER BY week_start_ist",
     "outputs/profitability/cm_by_week.csv", lambda d: d.night_cm.sum()),
    ("Which stores contribute most to night losses?",
     "SELECT store_id, night_cm FROM cm_by_store_night ORDER BY night_cm ASC LIMIT 3",
     "outputs/profitability/cm_by_store_night.csv", lambda d: d.night_cm.nsmallest(3).sum()),
    ("Compare night and day AOV across all four cities.",
     "SELECT city, is_night, AVG(gmv) AS aov FROM orders_delivered_clean GROUP BY city, is_night",
     "dataset/processed/orders_delivered_clean.csv",
     lambda d: d.groupby(["city", "is_night"]).gmv.mean().sum()),
    ("For a new question, what is the total night order count across cities?",
     "SELECT SUM(night_orders) AS total_orders FROM cm_by_city",
     "outputs/profitability/cm_by_city.csv", lambda d: d.night_orders.sum()),
]


@pytest.mark.parametrize("question,sql,path,expected", CASES)
def test_actual_calculations(question, sql, path, expected):
    result = ask(question, llm_client=ScriptedModel([query(sql)]))
    assert result.df is not None, result.answer
    numeric = result.df.select_dtypes(include="number")
    value = numeric.iloc[:, -1].sum()
    assert value == pytest.approx(expected(csv(path)), rel=1e-8, abs=1e-6)
    assert result.sources
    assert result.queries[0]["preview"]


def test_multistep_closure_and_followup():
    model = ScriptedModel([
        query("SELECT store_id, night_cm, night_store_cost FROM cm_by_store_night WHERE city = 'Hyderabad'"),
        query("SELECT SUM(night_cm) AS city_margin FROM cm_by_store_night WHERE city = 'Hyderabad'"),
    ])
    result = ask("What if Hyderabad closes negative-margin stores?",
                 history_context="Previous city: Hyderabad", llm_client=model)
    assert len(result.queries) == 2
    assert result.df.city_margin.iloc[0] == pytest.approx(-276700.4164)
    first = result.queries[0]["preview"]
    assert sum(row["night_cm"] + row["night_store_cost"] for row in first) == pytest.approx(238499.5836)
    assert "Previous city: Hyderabad" in model.prompts[0]
    assert "night_store_cost" in model.prompts[3]


def test_empty_and_malformed_responses():
    model = ScriptedModel(["not json", query(
        "SELECT city, night_cm FROM cm_by_city WHERE city = 'Unknown'")])
    result = ask("Find a city named Unknown", llm_client=model)
    assert result.df.empty
    assert "No matching records" in result.answer
    with pytest.raises(ValueError):
        parse_action("[]")


def test_configuration_failure_and_provider_failure():
    class Missing(ScriptedModel):
        def is_configured(self):
            return False
    assert ask("Question", llm_client=Missing()).metric_name == "Configuration"
    assert ask("Question", llm_client=ScriptedModel(failure="Provider unavailable")).metric_name == "AI unavailable"
    assert ask(" ", llm_client=ScriptedModel()).metric_name == "Question"


def test_clarification_and_csv_export():
    result = ask("Compare the undefined segments", llm_client=ScriptedModel([
        {"action": "clarify", "message": "Which segments should be compared?"}
    ]))
    assert result.metric_name == "Clarification"
    content = csv_export(pd.DataFrame({"city": ["Hyderabad"], "value": [12]}))
    import io
    assert pd.read_csv(io.BytesIO(content)).value.iloc[0] == 12


def test_numeric_claims_are_checked_against_evidence():
    evidence = [{"preview": [{"city": "Hyderabad", "margin": -276700.4164}],
                 "row_count": 1}]
    assert not unsupported_numbers("Hyderabad: −₹276,700.42", evidence)
    assert unsupported_numbers("Hyderabad: ₹999,999.00", evidence)
