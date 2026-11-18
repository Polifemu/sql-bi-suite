from langchain_openai import ChatOpenAI
from langchain_community.agent_toolkits import create_sql_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langgraph.checkpoint.memory import MemorySaver
from src.prompts import SYSTEM_PROMPT
from src.config import get_settings

class AgentManager:
    def __init__(self, db):
        self.settings = get_settings()
        self.db = db
        self.llm = None
        self.agent_executor = None
        self.memory = None

    def initialize_agent(self):
        self.llm = ChatOpenAI(
            model=self.settings.OPENAI_MODEL,
            temperature=self.settings.OPENAI_TEMPERATURE,
            openai_api_key=self.settings.OPENAI_API_KEY
        )
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder(variable_name="chat_history", optional=True),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad")
        ])
        
        self.memory = MemorySaver()
        
        self.agent_executor = create_sql_agent(
            llm=self.llm,
            db=self.db,
            verbose=True,
            agent_type="openai-tools",
            prompt=prompt,
            handle_parsing_errors=True,
            checkpointer=self.memory
        )
        
        return self.agent_executor
