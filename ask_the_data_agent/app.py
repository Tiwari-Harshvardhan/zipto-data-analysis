import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

import streamlit as st
from sql_guard import validate_sql
from db import execute_sql
from agent import QUICK_PROMPTS, ask
from charts import chart_for_result
import simulator


st.set_page_config(page_title="Zippto CFO Data Agent", layout="wide")
tab_ask, tab_sim = st.tabs(["Ask the Data", "Night Operations Simulator"])

with tab_ask:
    st.title("Ask the Data")
    st.caption("Read-only CFO analytics with guarded SQL.")

    prompt = st.text_input("Ask a CFO question")
    cols = st.columns(len(QUICK_PROMPTS))
    for col, quick in zip(cols, QUICK_PROMPTS):
        if col.button(quick, use_container_width=True):
            prompt = quick

    if prompt:
        result = ask(prompt)
        guard = validate_sql(result.sql)
        if not guard.approved:
            st.error(f"SQL rejected: {guard.rejected_reason}")
        else:
            relation, con = execute_sql(guard.approved_sql)
            try:
                df = relation.df()
            finally:
                con.close()

            st.subheader("Concise CFO answer")
            st.write(result.answer)

            c1, c2 = st.columns(2)
            with c1:
                st.subheader("Executed SQL")
                st.code(guard.approved_sql, language="sql")
            with c2:
                st.subheader("Metric definition & assumptions")
                st.write(result.metric_name)
                st.write(result.assumptions)

            st.subheader("Result")
            st.dataframe(df, use_container_width=True)
            chart = chart_for_result(df, result.chart_kind, result.metric_name)
            if chart is not None:
                st.plotly_chart(chart, use_container_width=True)

            st.link_button(
                "Test fee-restoration scenarios",
                "http://localhost:8501/",
                help="Use the Night Operations Simulator tab to test delivery fee scenarios.",
            )

with tab_sim:
    simulator.render()
