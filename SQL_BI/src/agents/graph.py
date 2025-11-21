from typing import TypedDict, Annotated, List, Dict, Any
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from src.agents.sql import create_sql_agent_node
from src.agents.chart import create_chart_agent_node

class AgentState(TypedDict):
    messages: List[BaseMessage]
    data_context: str
    charts: List[Dict[str, Any]]

def create_graph(db):
    """
    Creates the LangGraph workflow.
    User -> SQL Agent -> Chart Agent -> End
    """
    
    # Initialize Nodes
    sql_agent = create_sql_agent_node(db)
    chart_chain = create_chart_agent_node()
    
    # Define Node Functions
    def run_sql_agent(state: AgentState):
        """Run SQL Agent to get data"""
        messages = state['messages']
        last_message = messages[-1]
        
        # Invoke SQL Agent
        response = sql_agent.invoke({"input": last_message.content})
        output = response['output']
        
        return {
            "messages": [AIMessage(content=output)],
            "data_context": output
        }

    def run_chart_agent(state: AgentState):
        """Run Chart Agent to visualize data"""
        data_context = state.get('data_context', '')
        
        # If no data context, skip
        if not data_context:
            return {"charts": []}
            
        try:
            # Invoke Chart Chain
            result = chart_chain.invoke({
                "input": data_context,
                "format_instructions": "Return JSON with 'charts' (list of plotly data/layout) and 'explanation'."
            })
            
            return {
                "charts": result.get('charts', []),
                "messages": [AIMessage(content=result.get('explanation', ''))]
            }
        except Exception as e:
            print(f"Chart generation failed: {e}")
            return {"charts": []}

    # Build Graph
    workflow = StateGraph(AgentState)
    
    workflow.add_node("sql_agent", run_sql_agent)
    workflow.add_node("chart_agent", run_chart_agent)
    
    workflow.set_entry_point("sql_agent")
    
    # Logic: SQL -> Chart -> End
    workflow.add_edge("sql_agent", "chart_agent")
    workflow.add_edge("chart_agent", END)
    
    return workflow.compile()
