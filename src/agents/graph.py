"""LangGraph workflow: SQL agent -> chart agent -> END."""

from __future__ import annotations

import logging
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from src.agents.chart import create_chart_agent_node
from src.agents.sql import create_sql_agent_node

logger = logging.getLogger(__name__)


class AgentState(TypedDict, total=False):
    """State shared by the nodes.

    ``messages`` uses ``add_messages`` so each node appends instead of
    replacing the conversation.  ``sql_answer`` and ``explanation`` are kept
    explicitly because the UI must show both.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    chat_history: list[BaseMessage]
    sql_answer: str
    data_context: str
    charts: list[dict[str, Any]]
    explanation: str


def create_graph(db):
    """Create and compile the LangGraph workflow."""
    sql_agent = create_sql_agent_node(db)
    chart_chain = create_chart_agent_node()

    def run_sql_agent(state: AgentState) -> dict[str, Any]:
        messages = state.get("messages", [])
        last_human = next(
            (message for message in reversed(messages) if isinstance(message, HumanMessage)),
            None,
        )
        if last_human is None:
            return {
                "sql_answer": "",
                "data_context": "",
                "messages": [AIMessage(content="Nessuna domanda da elaborare.")],
            }

        response = sql_agent.invoke(
            {
                "input": last_human.content,
                "chat_history": state.get("chat_history", []),
            }
        )
        output = response.get("output", "")
        if not isinstance(output, str):
            output = str(output)

        return {
            "messages": [AIMessage(content=output)],
            "sql_answer": output,
            "data_context": output,
        }

    def run_chart_agent(state: AgentState) -> dict[str, Any]:
        data_context = state.get("data_context", "")
        if not data_context:
            return {"charts": [], "explanation": ""}

        try:
            result = chart_chain.invoke({"input": data_context})
        except Exception:
            logger.exception("Chart generation failed")
            return {"charts": [], "explanation": ""}

        charts = result.get("charts", []) or []
        charts = [
            chart.model_dump() if hasattr(chart, "model_dump") else chart
            for chart in charts
        ]
        explanation = result.get("explanation", "") or ""

        return {
            "charts": charts,
            "explanation": explanation,
            "messages": [AIMessage(content=explanation)] if explanation else [],
        }

    workflow = StateGraph(AgentState)
    workflow.add_node("sql_agent", run_sql_agent)
    workflow.add_node("chart_agent", run_chart_agent)
    workflow.set_entry_point("sql_agent")
    workflow.add_edge("sql_agent", "chart_agent")
    workflow.add_edge("chart_agent", END)

    return workflow.compile()
