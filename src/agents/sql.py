"""SQL agent node for the LangGraph workflow."""

from __future__ import annotations

from langchain_community.agent_toolkits import create_sql_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

from src.config import get_settings
from src.prompts import SQL_AGENT_PROMPT


def create_sql_agent_node(db):
    """Create the SQL agent executor.

    The caller passes previous turns through the ``chat_history`` prompt
    variable.  ``create_sql_agent`` returns an ``AgentExecutor`` and therefore
    does not support a LangGraph ``checkpointer``.
    """
    settings = get_settings()

    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=settings.OPENAI_TEMPERATURE,
        openai_api_key=settings.OPENAI_API_KEY,
        timeout=settings.OPENAI_TIMEOUT,
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SQL_AGENT_PROMPT),
            MessagesPlaceholder(variable_name="chat_history", optional=True),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]
    )

    return create_sql_agent(
        llm=llm,
        db=db,
        verbose=settings.DEBUG,
        agent_type="openai-tools",
        prompt=prompt,
        handle_parsing_errors=True,
        max_iterations=settings.SQL_AGENT_MAX_ITERATIONS,
        max_execution_time=settings.SQL_AGENT_MAX_EXECUTION_TIME,
    )
