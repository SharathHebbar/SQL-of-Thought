"""
app.py  —  Streamlit web UI for SQL-of-Thought
----------------------------------------------
Optional GUI alternative to main.py CLI.

Run with:  streamlit run app.py
"""

import streamlit as st
import pandas as pd
import os

from dataset_loader import setup, get_schema_info, format_schema_for_prompt
from sql_of_thought import SQLofThoughtAgent

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SQL of Thought",
    page_icon="🧠",
    layout="wide",
)

st.markdown("""
<style>
    .main { background: #0e1117; }
    .stTextArea textarea { font-family: monospace; font-size: 13px; }
    .thought-box { background: #1a1f2e; border-left: 3px solid #ffd700;
                   padding: 12px 16px; border-radius: 4px; margin: 8px 0; }
    .sql-box { background: #1e2a1e; border-left: 3px solid #4caf50;
               padding: 12px 16px; border-radius: 4px; }
    .explain-box { background: #1a1a2e; border-left: 3px solid #7c4dff;
                   padding: 12px 16px; border-radius: 4px; }
</style>
""", unsafe_allow_html=True)

DEMO_QUESTIONS = [
    "What is the survival rate for each passenger class on the Titanic?",
    "Which day of the week has the highest average tip percentage?",
    "What were the top 5 months with the most airline passengers?",
    "What is the average price of diamonds for each cut quality, ordered from best to worst cut?",
    "How does penguin body mass differ by species and sex?",
    "On the Titanic, did women survive at a higher rate than men in each class?",
]

GROQ_MODELS = [
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "llama-3.1-8b-instant",
    "llama-3.3-70b-versatile",
]

# ── Session state ──────────────────────────────────────────────────────────────
if "agent" not in st.session_state:
    st.session_state.agent = None
if "schema_str" not in st.session_state:
    st.session_state.schema_str = ""
if "history" not in st.session_state:
    st.session_state.history = []


@st.cache_resource(show_spinner="📦 Loading datasets into DuckDB...")
def get_agent(api_key: str, model: str):
    os.environ["GROQ_API_KEY"] = api_key
    con = setup(verbose=False)
    schema = get_schema_info(con)
    schema_str = format_schema_for_prompt(schema)
    agent = SQLofThoughtAgent(con=con, schema_str=schema_str, model=model)
    return agent, schema_str


# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🧠 SQL of Thought")
    st.caption("Natural language → reasoning → SQL → insights")
    st.divider()

    api_key = st.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Get a free key at console.groq.com",
    )
    model = st.selectbox("Model", GROQ_MODELS)

    if api_key:
        try:
            agent, schema_str = get_agent(api_key, model)
            st.session_state.agent = agent
            st.session_state.schema_str = schema_str
            st.success("✅ Connected to DuckDB + Groq")
        except Exception as e:
            st.error(f"Setup failed: {e}")

    st.divider()

# ── Main area ──────────────────────────────────────────────────────────────────
st.title("🧠 SQL of Thought")
st.caption("Powered by **Groq LLM** + **DuckDB** · Ask anything about the loaded datasets")

# Question input
pending = st.session_state.pop("pending_question", "") if hasattr(st.session_state, "pending_question") else ""

question = st.chat_input(
    placeholder="e.g. What is the survival rate by class on the Titanic?",
)

if question:
    if not st.session_state.agent:
        st.error("Please enter your Groq API key in the sidebar first.")
    else:
        with st.spinner("🔄 Reasoning and generating SQL..."):
            result = st.session_state.agent.ask(question.strip())
            st.session_state.history.insert(0, result)

# ── History ────────────────────────────────────────────────────────────────────
for i, result in enumerate(st.session_state.history):
    with st.container():
        st.markdown(f"### ❓ {result['question']}")

        col_a, col_b = st.columns(2)

        with col_a:
            st.markdown("**🧠 Chain-of-Thought Reasoning**")
            st.markdown(
                f'<div class="thought-box">{result["thought"]}</div>',
                unsafe_allow_html=True,
            )

        with col_b:
            st.markdown("**📝 Generated SQL**")
            st.code(result["sql"], language="sql")
            if result["attempts"] > 1:
                st.caption(f"⚠ Self-corrected after {result['attempts']} attempts")

        if result["error"]:
            st.error(f"Error: {result['error']}")
        else:
            st.markdown("**📊 Results**")
            if result["rows"]:
                df = pd.DataFrame(result["rows"], columns=result["columns"])
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No rows returned.")

            st.markdown("**💡 Interpretation**")
            st.markdown(
                f'<div class="explain-box">{result["explanation"]}</div>',
                unsafe_allow_html=True,
            )

        st.divider()