"""Chart agent node: turns SQL results into Plotly JSON."""

from __future__ import annotations

from typing import Any

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src.config import get_settings
from src.prompts import CHART_AGENT_PROMPT


class PlotlyChart(BaseModel):
    """Plotly figure configuration (kept JSON-serializable)."""

    data: list[dict[str, Any]] = Field(description="List of Plotly traces")
    layout: dict[str, Any] = Field(description="Plotly layout configuration")
    config: dict[str, Any] = Field(
        default_factory=dict, description="Plotly config options"
    )


class ChartAgentOutput(BaseModel):
    """Structured output of the chart agent."""

    charts: list[PlotlyChart] = Field(description="List of charts to render")
    explanation: str = Field(description="Explanation of the charts")


def create_chart_agent_node():
    """Create the chart-generation chain."""
    settings = get_settings()

    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=settings.OPENAI_TEMPERATURE,
        openai_api_key=settings.OPENAI_API_KEY,
        timeout=settings.OPENAI_TIMEOUT,
    )

    parser = JsonOutputParser(pydantic_object=ChartAgentOutput)
    prompt = ChatPromptTemplate.from_template(CHART_AGENT_PROMPT).partial(
        format_instructions=parser.get_format_instructions()
    )

    return prompt | llm | parser
