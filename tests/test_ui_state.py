from langchain_core.messages import AIMessage, HumanMessage

from src.ui import UIManager


def test_process_response_returns_both_answers():
    state = {
        "messages": [
            HumanMessage(content="domanda"),
            AIMessage(content="risposta SQL"),
            AIMessage(content="spiegazione grafico"),
        ],
        "sql_answer": "risposta SQL",
        "explanation": "spiegazione grafico",
        "charts": [{"data": [], "layout": {}}],
    }

    sql_answer, explanation, charts = UIManager.process_response(state)

    assert sql_answer == "risposta SQL"
    assert explanation == "spiegazione grafico"
    assert len(charts) == 1


def test_process_response_falls_back_to_first_ai_message():
    state = {
        "messages": [
            HumanMessage(content="domanda"),
            AIMessage(content="risposta SQL"),
            AIMessage(content="spiegazione"),
        ]
    }

    sql_answer, explanation, charts = UIManager.process_response(state)

    assert sql_answer == "risposta SQL"
    assert explanation == ""
    assert charts == []
