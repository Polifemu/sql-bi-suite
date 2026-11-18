"""Streamlit UI components for the SQL + chart agent."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st
from langchain_core.messages import AIMessage


class UIManager:
    @staticmethod
    def setup_page():
        st.set_page_config(
            page_title="SQL BI Assistant",
            page_icon="🤖",
            layout="wide",
        )

    @staticmethod
    def render_sidebar(table_list, reset_callback):
        with st.sidebar:
            st.header("🗄️ Database Info")
            st.success("Connesso")

            dim_tables = [t for t in table_list if t.upper().startswith("DIM.")]
            fatti_tables = [t for t in table_list if t.upper().startswith("FATTI.")]
            st.metric("Dimensioni (DIM)", len(dim_tables))
            st.metric("Fatti (FATTI)", len(fatti_tables))

            with st.expander("📋 Tabelle Disponibili"):
                for table in table_list:
                    st.code(table)

            st.markdown("---")
            if st.button("🗑️ Nuova Chat", use_container_width=True):
                reset_callback()
                st.rerun()

            st.markdown("---")
            st.subheader("💡 Esempi")
            examples = [
                "Quali tabelle sono disponibili?",
                "Analisi ricavi per sede anno corrente",
                "Top 10 clienti per fatturato",
                "Andamento mensile dei costi",
            ]
            for example in examples:
                if st.button(example, key=f"ex_{example}", use_container_width=True):
                    st.session_state.pending_prompt = example
                    st.rerun()

    @staticmethod
    def display_chat_history():
        for index, message in enumerate(st.session_state.messages):
            with st.chat_message(message["role"]):
                if message["role"] != "assistant":
                    st.markdown(message.get("content", ""))
                    continue

                sql_answer = message.get("sql_answer") or message.get("content", "")
                explanation = message.get("explanation", "")
                charts = message.get("charts", [])
                UIManager.render_answer(
                    sql_answer,
                    explanation,
                    charts,
                    key_prefix=f"msg_{index}",
                )

    @staticmethod
    def render_answer(
        sql_answer: str,
        explanation: str,
        charts: list[Any],
        key_prefix: str = "live",
    ) -> None:
        """Render the SQL answer, its charts and the BI explanation."""
        if sql_answer:
            st.markdown(sql_answer)
        UIManager.render_charts(charts, key_prefix)
        if explanation:
            st.markdown("---")
            st.markdown("### 💬 Analisi")
            st.markdown(explanation)

    @staticmethod
    def render_charts(charts: list[Any], key_prefix: str = "live") -> None:
        for index, chart in enumerate(charts or []):
            if hasattr(chart, "model_dump"):
                chart = chart.model_dump()
            if not isinstance(chart, dict):
                continue

            try:
                figure = go.Figure(
                    data=chart.get("data", []),
                    layout=chart.get("layout", {}),
                )
                st.plotly_chart(
                    figure,
                    use_container_width=True,
                    config=chart.get("config") or {},
                    key=f"{key_prefix}_chart_{index}",
                )
            except Exception as exc:  # noqa: BLE001 - one bad chart must not break the page
                st.error(f"Errore visualizzazione grafico: {exc}")

    @staticmethod
    def process_response(response_state: dict[str, Any]):
        """Extract SQL answer, explanation and charts from the graph state."""
        sql_answer = response_state.get("sql_answer", "") or ""
        explanation = response_state.get("explanation", "") or ""
        charts = response_state.get("charts", []) or []

        if not sql_answer:
            # Backward/defensive fallback: first AI message is the SQL answer.
            ai_messages = [
                message
                for message in response_state.get("messages", [])
                if isinstance(message, AIMessage)
            ]
            if ai_messages:
                sql_answer = ai_messages[0].content

        return sql_answer, explanation, charts
