"""SQL agent construction."""

from __future__ import annotations

from langchain_community.agent_toolkits import create_sql_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

from src.config import Settings, get_settings
from src.prompts import SYSTEM_PROMPT


class AgentManager:
    """Builds the LangChain SQL agent.

    Conversation memory is handled by the caller (Streamlit session state) and
    passed through the ``chat_history`` prompt variable on every invocation.
    ``create_sql_agent`` returns an ``AgentExecutor``, not a LangGraph graph, so
    it does not support a ``checkpointer`` argument.
    """

    def __init__(self, db, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()
        self.llm = None
        self.agent_executor = None

    def initialize_agent(self):
        self.llm = ChatOpenAI(
            model=self.settings.OPENAI_MODEL,
            temperature=self.settings.OPENAI_TEMPERATURE,
            openai_api_key=self.settings.OPENAI_API_KEY,
            timeout=self.settings.OPENAI_TIMEOUT,
        )

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                MessagesPlaceholder(variable_name="chat_history", optional=True),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad"),
            ]
        )

        self.agent_executor = create_sql_agent(
            llm=self.llm,
            db=self.db,
            verbose=self.settings.DEBUG,
            agent_type="openai-tools",
            prompt=prompt,
            handle_parsing_errors=True,
            max_iterations=self.settings.SQL_AGENT_MAX_ITERATIONS,
            max_execution_time=self.settings.SQL_AGENT_MAX_EXECUTION_TIME,
        )

        return self.agent_executor
