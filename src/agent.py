import os
from langchain_openai import ChatOpenAI
from langchain_community.agent_toolkits import create_sql_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langgraph.checkpoint.memory import MemorySaver
from src.prompts import SYSTEM_PROMPT

class AgentManager:
    def __init__(self, db):
        self.db = db
        self.llm = None
        self.agent_executor = None
        self.memory = None

    def initialize_agent(self):
        OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
        if not OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY mancante nel file .env")
        
        self.llm = ChatOpenAI(
            model="gpt-5.1",
            temperature=0.2,
            openai_api_key=OPENAI_API_KEY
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
