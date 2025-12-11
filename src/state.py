from typing import TypedDict, List, Dict, Any, Optional
import pandas as pd
from plotly.graph_objects import Figure

class AgentState(TypedDict, total=False):
    """
    State shared between agents in the 4-agent architecture.
    Extended with clarification support and multi-chart capabilities.
    """
    messages: List[Any]  # Keep for chat history compatibility
    user_query: str
    sql_query: str
    raw_data: Optional[pd.DataFrame]  # The result of the SQL query
    processed_data: Optional[pd.DataFrame]  # Cleaned/Formatted data
    viz_plans: List[Dict[str, Any]]  # Multiple visualization plans (new)
    charts: List[Optional[Figure]]  # Multiple generated Plotly figures (new)
    viz_plan: Dict[str, Any]  # DEPRECATED: Kept for backward compatibility
    chart: Optional[Figure]  # DEPRECATED: Kept for backward compatibility
    metadata: Dict[str, Any]  # Extra info (row counts, etc.)
    bi_comments: Dict[str, List[str]]  # BI analysis: key_findings, trends, recommendations
    web_research_results: Optional[str]  # Results from web research for comparison
    
    # Clarification system fields
    clarification_needed: bool  # True if agent needs user clarification
    clarification_questions: List[str]  # Questions to ask user
    clarification_answers: Dict[str, str]  # User's answers
    interactive_mode_enabled: bool  # Enable/disable interactive clarifications
    manual_sql_override: Optional[str]  # If present, use this SQL instead of generating one
    
    # Conversation Memory System (NEW)
    conversation_history: List[Dict[str, Any]]  # History of previous queries in session
    persistent_clarifications: Dict[str, str]   # Accumulated clarifications across queries
    known_metrics: Dict[str, str]               # Metrics/terms defined in conversation
    conversation_context: str                   # Summary of conversational context

