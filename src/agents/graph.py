from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.agents.sql_analyst import create_sql_analyst_node
from src.agents.data_processor import create_data_processor_node
from src.agents.viz_specialist import create_viz_specialist_node
from src.agents.chart_builder import create_chart_builder_node
from src.agents.bi_analyst import create_bi_analyst_node
from src.agents.clarification_agent import create_clarification_node
from src.agents.web_researcher import create_web_researcher_node

def create_graph(db, db_manager):
    """
    Creates the Enhanced 5-Agent Workflow Graph.
    Clarification → SQL Analyst → Data Processor → BI Analyst → Viz Specialist → Chart Builder
    
    Args:
        db: SQLDatabase instance
        db_manager: DatabaseManager instance
    """
    
    # Initialize Nodes
    clarification_agent = create_clarification_node(db_manager.metadata_cache)
    sql_analyst = create_sql_analyst_node(db, db_manager)
    data_processor = create_data_processor_node()
    bi_analyst = create_bi_analyst_node()
    web_researcher = create_web_researcher_node()
    viz_specialist = create_viz_specialist_node()
    chart_builder = create_chart_builder_node()
    
    # --- Build Graph ---
    workflow = StateGraph(AgentState)
    
    workflow.add_node("clarification", clarification_agent)
    workflow.add_node("sql_analyst", sql_analyst)
    workflow.add_node("data_processor", data_processor)
    workflow.add_node("web_researcher", web_researcher)
    workflow.add_node("bi_analyst", bi_analyst)
    workflow.add_node("viz_specialist", viz_specialist)
    workflow.add_node("chart_builder", chart_builder)
    
    # Start with clarification check
    workflow.set_entry_point("clarification")
    
    # --- Conditional Edge from Clarification ---
    def should_ask_clarification(state):
        """Decide if we need to wait for user clarification."""
        if state.get('clarification_needed', False):
            # If clarification needed, we'll handle it in the UI
            # The graph will be paused and resumed after user answers
            return "WAIT_FOR_USER"
        else:
            return "proceed"
    
    # Conditional routing dopo clarification
    workflow.add_conditional_edges(
        "clarification",
        should_ask_clarification,
        {
            "proceed": "sql_analyst",
            "WAIT_FOR_USER": END  # Pause qui, UI riprenderà dopo risposte
        }
    )
    
    # --- Linear Edges ---
    workflow.add_edge("sql_analyst", "data_processor")
    workflow.add_edge("data_processor", "web_researcher")
    workflow.add_edge("web_researcher", "bi_analyst")
    workflow.add_edge("bi_analyst", "viz_specialist")
    workflow.add_edge("viz_specialist", "chart_builder")
    workflow.add_edge("chart_builder", END)
    
    return workflow.compile()
