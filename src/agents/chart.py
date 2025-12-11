from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from src.config import get_settings
from src.prompts import CHART_AGENT_PROMPT

class PlotlyChart(BaseModel):
    """Structure for a Plotly chart configuration"""
    data: List[Dict[str, Any]] = Field(description="List of Plotly traces (data)")
    layout: Dict[str, Any] = Field(description="Plotly layout configuration")
    config: Optional[Dict[str, Any]] = Field(default={}, description="Plotly config options")

class ChartAgentOutput(BaseModel):
    """Output structure for the Chart Agent"""
    charts: List[PlotlyChart] = Field(description="List of charts to render")
    explanation: Optional[str] = Field(description="Explanation of the charts", default="")

def create_chart_agent_node():
    """
    Creates the Chart Agent node.
    This agent takes the data/context from the SQL agent and generates Plotly JSON.
    """
    settings = get_settings()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.3,
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    parser = JsonOutputParser(pydantic_object=ChartAgentOutput)
    
    prompt = ChatPromptTemplate.from_template(CHART_AGENT_PROMPT)
    
    chain = prompt | llm | parser
    
    return chain
