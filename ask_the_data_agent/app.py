import io
import sys
from html import escape
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

import pandas as pd
import streamlit as st

from agent import QUICK_PROMPTS, ask
from charts import chart_for_result
from chat_store import ChatStore
from conversation import ConversationHistory
from llm_client import OpenRouterClient
from response_generator import csv_export
import simulator

st.set_page_config(page_title="Zippto · CFO Intelligence", page_icon="◈",
                   layout="wide", initial_sidebar_state="expanded")
st.markdown("<style>" + (APP_ROOT / "ui.css").read_text(encoding="utf-8") + "</style>",
            unsafe_allow_html=True)

store = ChatStore()


def activate(session_id):
    st.session_state.session_id = session_id
    st.session_state.section = "Ask the Data"
    st.query_params["session"] = session_id


def initialise():
    requested = st.query_params.get("session")
    current = st.session_state.get("session_id")
    if requested and requested != current and store.get_session(requested):
        activate(requested)
    elif not current or not store.get_session(current):
        activate(store.create_session())
    if "section" not in st.session_state:
        st.session_state.section = "Ask the Data"


def history_from(messages):
    history = ConversationHistory()
    question = None
    for message in messages:
        if message["role"] == "user":
            question = message["content"]
        elif question is not None:
            payload = message["payload"]
            detail = {"summary": payload.get("summary", ""),
                      "assumptions": payload.get("assumptions", ""),
                      "sources": payload.get("sources", []),
                      "sql": payload.get("sql", "")}
            history.add(question, message["content"], str(detail))
            question = None
    return history


def render_message(message):
    with st.chat_message(message["role"], avatar="✨" if message["role"] == "assistant" else "👤"):
        st.markdown(message["content"])
        payload = message["payload"]
        if payload.get("frame"):
            frame = pd.read_json(io.StringIO(payload["frame"]), orient="split")
            if not frame.empty:
                chart = chart_for_result(frame, payload.get("chart_kind", "none"),
                                         payload.get("metric_name", "Result"))
                if chart is not None:
                    st.plotly_chart(chart, use_container_width=True, key=f"chart_{message['id']}")
                with st.expander("Result table", expanded=chart is None):
                    st.dataframe(frame, use_container_width=True, hide_index=True)
                    st.download_button("Download CSV", csv_export(frame),
                                       file_name="analysis.csv", mime="text/csv",
                                       key=f"download_{message['id']}")
        if payload.get("queries"):
            with st.expander("Sources and analytical methodology"):
                st.write(payload.get("methodology", ""))
                st.write("Datasets:", ", ".join(payload.get("sources", [])) or "Not identified")
                st.write("Assumptions:", payload.get("assumptions", ""))
                for index, query in enumerate(payload["queries"], 1):
                    st.markdown(f"**Query {index}**")
                    st.caption("Result columns: " + ", ".join(query["columns"]))
                    for source, columns in query.get("source_columns", {}).items():
                        st.caption(source + ": " + ", ".join(columns))
                    st.code(query["sql"], language="sql")
                    if query.get("preview"):
                        st.caption(f"Preview of {query['row_count']} result rows")
                        st.dataframe(pd.DataFrame(query["preview"]), hide_index=True)
        if payload.get("sql"):
            with st.expander("Query and assumptions"):
                st.caption(payload.get("metric_name", ""))
                st.code(payload["sql"], language="sql")
                st.write(payload.get("assumptions", ""))


initialise()
session_id = st.session_state.session_id

with st.sidebar:
    st.markdown('<div class="side-brand"><span class="brand-icon">◈</span>'
                '<div><b>Zippto</b><small>CFO Intelligence</small></div></div>',
                unsafe_allow_html=True)
    st.markdown('<div class="side-label">WORKSPACE</div>', unsafe_allow_html=True)
    for section in ("Ask the Data", "Scenario Simulator"):
        if st.button(section, key=f"nav_{section}", use_container_width=True,
                     type="primary" if st.session_state.section == section else "secondary"):
            st.session_state.section = section
            st.rerun()
    st.markdown('<div class="side-label">CONVERSATIONS</div>', unsafe_allow_html=True)
    if st.button("＋  New conversation", use_container_width=True):
        activate(store.create_session())
        st.rerun()
    sessions = store.list_sessions()
    for item in sessions:
        if item["title"] == "New conversation":
            continue
        label = item["title"]
        if st.button(label, key=f"session_{item['id']}", help=label,
                     use_container_width=True, type="primary" if item["id"] == session_id else "secondary"):
            activate(item["id"])
            st.rerun()
    with st.expander("Rename current conversation"):
        with st.form("rename_session"):
            title = st.text_input("Conversation name", value=store.get_session(session_id)["title"],
                                  max_chars=80)
            if st.form_submit_button("Save name", use_container_width=True):
                if title.strip():
                    store.rename(session_id, title)
                    st.rerun()
                else:
                    st.warning("Enter a conversation name.")
    st.divider()
    configured = OpenRouterClient().is_configured()
    st.caption("●  OpenRouter configured" if configured else "○  OpenRouter not configured")
    st.caption("Local chat storage · SQLite")

if st.session_state.section == "Scenario Simulator":
    st.markdown('<div class="eyebrow">ZIPTTO / WORKSPACE</div>', unsafe_allow_html=True)
    st.title("Scenario Simulator")
    simulator.render()
    st.stop()

messages = store.messages(session_id)
session = store.get_session(session_id)
badge = f'<div class="session-badge">● &nbsp; Active session · {len(messages)} messages</div>'
if not messages:
    st.markdown(
        '<div class="welcome"><div class="topline"><div class="welcome-kicker">NIGHT OWL ANALYTICS</div>'
        + badge + '</div>'
        '<h1>Ask better questions about the business.</h1>'
        '<p>Explore profitability, operations and experiments with your analytics workspace.</p>'
        '</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-label">Suggested questions</div>', unsafe_allow_html=True)
    quick_prompt = None
    for offset in range(0, len(QUICK_PROMPTS), 2):
        columns = st.columns(2)
        for column, question in zip(columns, QUICK_PROMPTS[offset:offset + 2]):
            if column.button(question, key=f"quick_{question}", use_container_width=True):
                quick_prompt = question
else:
    quick_prompt = None
    st.markdown(f'<div class="topline"><div class="thread-title">{escape(session["title"])}</div>'
                + badge + '</div>',
                unsafe_allow_html=True)
    for message in messages:
        render_message(message)

prompt = st.chat_input("Ask a question about Zippto data")
prompt = quick_prompt or prompt
if prompt:
    context = history_from(messages).as_context()
    store.add_message(session_id, "user", prompt)
    try:
        with st.spinner("Analyzing the data…"):
            result = ask(prompt, history_context=context)
        payload = {"sql": result.sql, "metric_name": result.metric_name,
                   "assumptions": result.assumptions, "chart_kind": result.chart_kind,
                   "queries": result.queries, "sources": result.sources,
                   "methodology": result.methodology}
        if result.df is not None:
            payload["frame"] = result.df.to_json(orient="split", date_format="iso")
            payload["summary"] = f"{len(result.df)} row(s); columns: {', '.join(map(str, result.df.columns))}"
        store.add_message(session_id, "assistant", result.answer, payload)
    except Exception:
        store.add_message(session_id, "assistant", "The analysis could not be completed. Please try again.")
    st.rerun()
