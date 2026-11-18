from langchain_core.messages import HumanMessage

import src.agents.graph as graph_module
from src.ui import UIManager


class FakeSqlAgent:
    def invoke(self, payload):
        assert payload["input"] == "domanda"
        assert payload["chat_history"] == []
        return {"output": "SQL ANSWER"}


class FakeChartChain:
    def invoke(self, payload):
        assert payload["input"] == "SQL ANSWER"
        return {
            "charts": [{"data": [{"type": "bar"}], "layout": {}, "config": {}}],
            "explanation": "EXPLANATION",
        }


def test_graph_keeps_sql_answer_and_explanation(monkeypatch):
    monkeypatch.setattr(graph_module, "create_sql_agent_node", lambda db: FakeSqlAgent())
    monkeypatch.setattr(graph_module, "create_chart_agent_node", lambda: FakeChartChain())

    graph = graph_module.create_graph(db=None)
    final_state = graph.invoke(
        {
            "messages": [HumanMessage(content="domanda")],
            "chat_history": [],
            "sql_answer": "",
            "data_context": "",
            "charts": [],
            "explanation": "",
        }
    )

    assert final_state["sql_answer"] == "SQL ANSWER"
    assert final_state["explanation"] == "EXPLANATION"
    assert len(final_state["charts"]) == 1
    assert [message.content for message in final_state["messages"]] == [
        "domanda",
        "SQL ANSWER",
        "EXPLANATION",
    ]

    sql_answer, explanation, charts = UIManager.process_response(final_state)
    assert sql_answer == "SQL ANSWER"
    assert explanation == "EXPLANATION"
    assert len(charts) == 1
