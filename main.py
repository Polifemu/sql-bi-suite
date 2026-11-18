"""Streamlit entry point for the SQL BI assistant (LangGraph)."""

from __future__ import annotations

import logging

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from src.agents.graph import create_graph
from src.config import get_settings
from src.database import DatabaseManager
from src.ui import UIManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Must be the first Streamlit call.
UIManager.setup_page()


@st.cache_resource(show_spinner=False)
def initialize_resources():
    """Create the DB connection and the compiled graph once per process."""
    db_manager = DatabaseManager()
    db, table_list, engine = db_manager.init_database()
    graph = create_graph(db)
    return db, graph, table_list, engine


def reset_session() -> None:
    st.session_state.messages = []
    st.session_state.chat_history = []
    st.session_state.pending_prompt = None


def render_error(exc: Exception) -> None:
    logger.exception("Application error", exc_info=exc)
    st.error("❌ Errore durante l'elaborazione. Controlla i log e riprova.")
    with st.expander("Dettagli tecnici"):
        st.code(str(exc))


# --- Initialization ---------------------------------------------------------
if "initialized" not in st.session_state:
    try:
        with st.spinner("🔄 Connessione al database in corso..."):
            db, graph, table_list, engine = initialize_resources()

        st.session_state.db = db
        st.session_state.graph = graph
        st.session_state.tables = table_list
        st.session_state.engine = engine
        st.session_state.messages = []
        st.session_state.chat_history = []
        st.session_state.pending_prompt = None
        st.session_state.initialized = True
        st.success("✅ Connesso al database!")
    except Exception as exc:
        logger.exception("Database initialization failed")
        st.error("❌ Connessione al database non riuscita.")
        with st.expander("Dettagli tecnici"):
            st.code(str(exc))
        st.stop()

settings = get_settings()

# --- Sidebar and history ----------------------------------------------------
UIManager.render_sidebar(st.session_state.tables, reset_session)

st.title("💬 Chat con il Database SQL Server")
st.markdown("Fai domande sui tuoi dati in linguaggio naturale!")

UIManager.display_chat_history()

# --- New question -----------------------------------------------------------
prompt = st.chat_input("Scrivi la tua domanda...")
if not prompt and st.session_state.get("pending_prompt"):
    prompt = st.session_state.pop("pending_prompt")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"), st.spinner("🔍 Elaborazione (SQL + Grafici)..."):
        try:
            history = (
                st.session_state.chat_history[-settings.MAX_HISTORY_MESSAGES :]
                if settings.MAX_HISTORY_MESSAGES
                else []
            )
            initial_state = {
                "messages": [HumanMessage(content=prompt)],
                "chat_history": history,
                "sql_answer": "",
                "data_context": "",
                "charts": [],
                "explanation": "",
            }
            final_state = st.session_state.graph.invoke(initial_state)

            sql_answer, explanation, charts = UIManager.process_response(final_state)
            if not sql_answer:
                sql_answer = "Nessuna risposta generata. Prova a riformulare la domanda."

            UIManager.render_answer(
                sql_answer, explanation, charts, key_prefix="live"
            )

            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": sql_answer,
                    "sql_answer": sql_answer,
                    "explanation": explanation,
                    "charts": charts,
                }
            )

            memory_content = sql_answer
            if explanation:
                memory_content += f"\n\nAnalisi: {explanation}"
            st.session_state.chat_history.extend(
                [
                    HumanMessage(content=prompt),
                    AIMessage(content=memory_content),
                ]
            )
        except Exception as exc:  # noqa: BLE001 - keep the chat alive
            render_error(exc)
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "❌ Errore durante l'elaborazione. Prova a riformulare.",
                }
            )

st.markdown("---")
st.caption("🤖 Powered by LangGraph + OpenAI + Streamlit")
