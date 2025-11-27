from langchain_openai import ChatOpenAI
from langchain_community.agent_toolkits import create_sql_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from src.config import get_settings
from src.prompts import SQL_AGENT_PROMPT

def create_sql_agent_node(db):
    """
    Creates the SQL Agent node for the graph.
    This agent is responsible for executing queries against the database.
    """
    settings = get_settings()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.1,
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", SQL_AGENT_PROMPT),
        MessagesPlaceholder(variable_name="chat_history", optional=True),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad")
    ])
    
    agent_executor = create_sql_agent(
        llm=llm,
        db=db,
        verbose=True,
        agent_type="openai-tools",
        prompt=prompt,
        handle_parsing_errors=True,
        agent_executor_kwargs={"return_intermediate_steps": True}
    )
    
    return agent_executor
