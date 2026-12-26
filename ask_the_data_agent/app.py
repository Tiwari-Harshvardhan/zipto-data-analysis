import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

import streamlit as st
from agent import QUICK_PROMPTS, ask
from charts import chart_for_result
from conversation import ConversationHistory
from llm_client import get_llm_config
import simulator


st.set_page_config(
    page_title="Zippto CFO Intelligence",
    page_icon="Z",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] { background: #f4f7fb; }
    [data-testid="stHeader"] { background: rgba(244,247,251,0.82); }
    [data-testid="stSidebar"] { background: #101828; }
    [data-testid="stSidebar"] * { color: #e7edf5; }
    .block-container { max-width: 1180px; padding-top: 1.25rem; }
    .brand-row { display:flex; align-items:center; gap:12px; margin-bottom:4px; }
    .brand-mark { width:38px; height:38px; border-radius:10px; background:#5b5bd6;
      color:white; display:grid; place-items:center; font-weight:800; }
    .brand-name { font-size:20px; font-weight:750; color:#182230; }
    .workspace-subtitle { color:#667085; font-size:13px; }
    .hero-card { background:linear-gradient(135deg,#171d2f,#28304a); border-radius:18px;
      padding:26px 30px; color:white; margin:12px 0 18px; }
    .hero-card h1 { margin:0 0 8px; font-size:29px; color:white; }
    .hero-card p { margin:0; color:#cbd5e1; }
    [data-testid="stChatMessage"] { border:1px solid #e4e7ec; border-radius:14px;
      background:white; padding:10px 14px; }
    .metric-card { border:1px solid #e4e7ec; background:white; border-radius:14px;
      padding:16px; }
    .stButton>button { border-radius:10px; border-color:#d0d5dd; color:#344054;
      background:white; font-weight:600; }
    .stButton>button:hover { border-color:#5b5bd6; color:#5b5bd6; }
    div[data-testid="stExpander"] { border:1px solid #e4e7ec; border-radius:12px;
      background:white; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = ConversationHistory()
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

with st.sidebar:
    st.markdown("### Zippto")
    st.caption("CFO Intelligence")
    config = get_llm_config()
    if config.api_key:
        st.success("OpenRouter connected")
    else:
        st.warning("OpenRouter key not configured")

    st.divider()
    st.markdown("**Current session**")
    if st.button("New conversation", use_container_width=True):
        st.session_state.conversation_history.clear()
        st.session_state.chat_messages = []
        st.rerun()

    st.caption("Previous questions")
    if st.session_state.conversation_history.turns:
        for turn in reversed(st.session_state.conversation_history.turns[-8:]):
            st.write(f"• {turn.question}")
    else:
        st.caption("No questions yet")

    st.divider()
    st.caption("Read-only analytics")
    st.caption("DuckDB guardrails active")

tab_ask, tab_sim = st.tabs(["Ask the Data", "Scenario Simulator"])

with tab_ask:
    st.markdown(
        '<div class="brand-row"><div class="brand-mark">Z</div>'
        '<div><div class="brand-name">Zippto CFO Workspace</div>'
        '<div class="workspace-subtitle">Night Owl executive analytics</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="hero-card"><h1>Ask better questions about the business.</h1>'
        '<p>Explore customers, cities, margins, operations and experiments using governed data.</p></div>',
        unsafe_allow_html=True,
    )

    if not st.session_state.chat_messages:
        st.caption("Suggested starting points")
        prompt_cols = st.columns(len(QUICK_PROMPTS))
        for col, quick in zip(prompt_cols, QUICK_PROMPTS):
            if col.button(quick, use_container_width=True):
                st.session_state.pending_prompt = quick

    for message in st.session_state.chat_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask a question about Zippto data")
    if "pending_prompt" in st.session_state:
        prompt = st.session_state.pop("pending_prompt")

    if prompt:
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Analyzing the data..."):
                result = ask(
                    prompt,
                    history_context=st.session_state.conversation_history.as_context(),
                )

            st.markdown(result.answer)
            if result.df is not None and not result.df.empty:
                c1, c2 = st.columns([1.35, 1])
                with c1:
                    st.markdown("**Result**")
                    st.dataframe(result.df, use_container_width=True, hide_index=True)
                with c2:
                    chart = chart_for_result(result.df, result.chart_kind, result.metric_name)
                    if chart is not None:
                        st.plotly_chart(chart, use_container_width=True)

            if result.sql:
                with st.expander("View executed SQL"):
                    st.code(result.sql, language="sql")
                with st.expander("Metric and assumptions"):
                    st.write(result.metric_name)
                    st.write(result.assumptions)

        summary = ""
        if result.df is not None:
            summary = f"{len(result.df)} row(s); columns: {', '.join(map(str, result.df.columns))}"
        st.session_state.conversation_history.add(prompt, result.answer, summary)
        st.session_state.chat_messages.append(
            {"role": "assistant", "content": result.answer}
        )

with tab_sim:
    simulator.render()
