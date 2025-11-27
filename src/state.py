from typing import TypedDict, List, Dict, Any, Optional
import pandas as pd
from plotly.graph_objects import Figure

class AgentState(TypedDict, total=False):
    """
    State shared between agents in the 4-agent architecture.
    Extended with clarification support.
    """
    messages: List[Any]  # Keep for chat history compatibility
    user_query: str
    sql_query: str
    raw_data: Optional[pd.DataFrame]  # The result of the SQL query
    processed_data: Optional[pd.DataFrame]  # Cleaned/Formatted data
    viz_plan: Dict[str, Any]  # Instructions for the chart builder
    chart: Optional[Figure]  # The generated Plotly figure
    metadata: Dict[str, Any]  # Extra info (row counts, etc.)
    
    # Clarification system fields
    clarification_needed: bool  # True if agent needs user clarification
    clarification_questions: List[str]  # Questions to ask user
    clarification_answers: Dict[str, str]  # User's answers
    interactive_mode_enabled: bool  # Enable/disable interactive clarifications
    manual_sql_override: Optional[str]  # If present, use this SQL instead of generating one

