from src.prompts import CHART_AGENT_PROMPT, SQL_AGENT_PROMPT


def test_chart_prompt_receives_sql_data():
    assert "{input}" in CHART_AGENT_PROMPT
    assert "{format_instructions}" in CHART_AGENT_PROMPT


def test_sql_prompt_is_read_only():
    lowered = SQL_AGENT_PROMPT.lower()
    assert "read-only" in lowered
    assert "select into" in lowered
