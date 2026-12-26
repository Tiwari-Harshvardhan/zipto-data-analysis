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
    :root {
      --ink: #172033;
      --muted: #64748b;
      --line: #dfe6ef;
      --panel: #ffffff;
      --canvas: #eef2f7;
      --navy: #18233a;
      --violet: #635bff;
    }
    html, body, [data-testid="stAppViewContainer"] {
      background: var(--canvas) !important;
      color: var(--ink) !important;
    }
    [data-testid="stHeader"] {
      background: var(--canvas) !important;
    }
    [data-testid="stSidebar"] {
      background: #111827 !important;
      border-right: 1px solid #243044;
      min-width: 238px;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] li,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
      color: #dfe7f3 !important;
    }
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
      color: #ffffff !important;
    }
    [data-testid="stSidebar"] hr { border-color: #303a4c; }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
      color: #9aa8bb !important;
    }
    [data-testid="stSidebar"] .stButton>button {
      width: 100%;
      justify-content: flex-start;
      min-height: 42px;
      border: 1px solid #344155;
      border-radius: 9px;
      background: #1b2535;
      color: #eef3fa !important;
      text-align: left;
      box-shadow: none;
    }
    [data-testid="stSidebar"] .stButton>button:hover {
      border-color: #756ef3;
      background: #252d43;
      color: #ffffff !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label {
      color: #cbd5e1 !important;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] {
      gap: 4px;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child {
      background: transparent;
    }
    .block-container {
      max-width: 1120px;
      padding: 1.1rem 2rem 3rem 2rem;
    }
    .workspace-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin: 2px 0 14px;
    }
    .brand-row { display:flex; align-items:center; gap:11px; }
    .brand-mark {
      width:40px; height:40px; border-radius:11px;
      background: var(--violet); color:#fff;
      display:grid; place-items:center; font-size:18px; font-weight:800;
      box-shadow: 0 8px 18px rgba(99,91,255,.22);
    }
    .brand-name { font-size:18px; font-weight:800; color:var(--ink); line-height:1.1; }
    .workspace-subtitle { color:var(--muted); font-size:12px; margin-top:4px; }
    .session-pill {
      border:1px solid #d7dfeb; background:#fff; color:#526176;
      border-radius:999px; padding:7px 11px; font-size:12px; font-weight:700;
    }
    .hero-card {
      background: linear-gradient(135deg,#202c4c 0%,#34476e 100%);
      border-radius:16px; padding:23px 26px;
      color:#fff; margin:0 0 16px;
      box-shadow: 0 12px 28px rgba(30,41,59,.12);
    }
    .hero-card h1 { margin:0 0 7px; font-size:27px; color:#fff; letter-spacing:-.02em; }
    .hero-card p { margin:0; color:#dfe7f5; font-size:14px; }
    [data-testid="stChatMessage"] {
      border:1px solid var(--line) !important;
      border-radius:13px !important;
      background:var(--panel) !important;
      padding:13px 14px !important;
      box-shadow:0 3px 12px rgba(30,41,59,.035);
      color:var(--ink) !important;
    }
    [data-testid="stChatMessage"] p,
    [data-testid="stChatMessage"] li,
    [data-testid="stChatMessage"] strong,
    [data-testid="stChatMessage"] span {
      color:var(--ink) !important;
    }
    [data-testid="stChatInput"] textarea {
      background:#fff !important;
      color:var(--ink) !important;
      border:1px solid #cbd5e1 !important;
      border-radius:12px !important;
      caret-color: var(--violet);
    }
    [data-testid="stChatInput"] textarea::placeholder {
      color:#7b8798 !important;
    }
    [data-testid="stChatInput"] button {
      color: #ffffff !important;
      background: var(--violet) !important;
      border-radius: 8px !important;
    }
    .stButton>button {
      border-radius:9px; border-color:#d7dfeb; color:#344054;
      background:#fff; font-weight:700; box-shadow:none;
    }
    .stButton>button:hover {
      border-color:#756ef3; color:#4f46c8; background:#f8f7ff;
    }
    div[data-testid="stExpander"] {
      border:1px solid var(--line); border-radius:11px; background:#fff;
    }
    [data-testid="stDataFrame"] { border:1px solid var(--line); border-radius:10px; }
    [data-testid="stAlert"] { border-radius:10px; }
    [data-testid="stTabs"] [data-baseweb="tab-list"] { display:none; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = ConversationHistory()
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "active_section" not in st.session_state:
    st.session_state.active_section = "Ask the Data"

with st.sidebar:
    st.markdown(
        '<div style="padding:4px 2px 10px;">'
        '<div style="font-size:22px;font-weight:850;color:#fff;letter-spacing:-.02em;">Zippto</div>'
        '<div style="font-size:12px;color:#9aa8bb;margin-top:3px;">CFO Intelligence</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    config = get_llm_config()
    if config.api_key:
        st.success("OpenRouter connected")
    else:
        st.warning("OpenRouter key not configured")

    st.markdown("---")
    st.markdown("**Workspace**")
    section = st.radio(
        "Workspace section",
        ("Ask the Data", "Scenario Simulator"),
        index=0 if st.session_state.active_section == "Ask the Data" else 1,
        label_visibility="collapsed",
    )
    st.session_state.active_section = section

    st.markdown("---")
    st.markdown("**Current conversation**")
    if st.button("New conversation", use_container_width=True):
        st.session_state.conversation_history.clear()
        st.session_state.chat_messages = []
        st.session_state.active_section = "Ask the Data"
        st.rerun()

    st.caption("Previous questions")
    if st.session_state.conversation_history.turns:
        for turn in reversed(st.session_state.conversation_history.turns[-8:]):
            short_question = turn.question if len(turn.question) <= 42 else turn.question[:39] + "..."
            if st.button(short_question, key=f"history_{len(turn.question)}_{id(turn)}",
                         use_container_width=True):
                st.session_state.pending_prompt = turn.question
                st.session_state.active_section = "Ask the Data"
                st.rerun()
    else:
        st.caption("No questions yet")

    st.markdown("---")
    st.markdown("**Data controls**")
    st.caption("Read-only analytics")
    st.caption("DuckDB guardrails active")

if st.session_state.active_section == "Ask the Data":
    st.markdown(
        '<div class="workspace-header">'
        '<div class="brand-row"><div class="brand-mark">Z</div>'
        '<div><div class="brand-name">CFO Workspace</div>'
        '<div class="workspace-subtitle">Night Owl executive analytics</div></div></div>'
        '<div class="session-pill">SESSION-ONLY MEMORY</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="hero-card"><h1>Ask better questions about the business.</h1>'
        '<p>Explore customers, cities, margins, operations and experiments using governed data.</p></div>',
        unsafe_allow_html=True,
    )

    if not st.session_state.chat_messages:
        st.caption("Suggested starting points")
        first_row = st.columns(3)
        second_row = st.columns(2)
        prompt_slots = list(zip(first_row, QUICK_PROMPTS[:3])) + list(zip(second_row, QUICK_PROMPTS[3:]))
        for col, quick in prompt_slots:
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
else:
    simulator.render()
