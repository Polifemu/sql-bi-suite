from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from src.config import get_settings
from src.state import AgentState
from src.prompts import WEB_RESEARCHER_PROMPT
from src.utils.web_search_tool import get_web_search_tool
import json
import logging

logger = logging.getLogger(__name__)

def create_web_researcher_node():
    """
    Creates the Web Researcher node.
    Responsibility: Search the web for external data to compare with internal results.
    """
    settings = get_settings()
    web_tool = get_web_search_tool()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.1,
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    def run_web_researcher(state: AgentState):
        print("--- WEB RESEARCHER ---")
        
        # Check if web search is enabled and available
        if not settings.WEB_SEARCH_ENABLED or not web_tool.is_available():
            print("Web search disabled or unavailable.")
            return {"web_research_results": None}
            
        user_query = state.get('user_query')
        raw_data = state.get('raw_data')
        
        # Prepare context for LLM
        data_context = "No data available."
        if raw_data is not None and not raw_data.empty:
            # Create a brief summary of the data
            columns = list(raw_data.columns)
            sample = raw_data.head(3).to_string()
            data_context = f"Columns: {columns}\nSample Data:\n{sample}"
            
        try:
            # Ask LLM if search is needed
            prompt = WEB_RESEARCHER_PROMPT.format(
                user_query=user_query,
                data_context=data_context
            )
            
            response = llm.invoke(prompt)
            content = response.content.replace("```json", "").replace("```", "").strip()
            decision = json.loads(content)
            
            if decision.get('search_needed'):
                search_query = decision.get('search_query')
                print(f"🌍 Searching web for: '{search_query}'")
                print(f"Reasoning: {decision.get('reasoning')}")
                
                # Execute search
                results = web_tool.search_web(search_query, max_results=3)
                
                if results:
                    print(f"✅ Found {len(results)} chars of external data.")
                    return {"web_research_results": results}
                else:
                    print("⚠️ No results found.")
                    return {"web_research_results": "Search performed but no relevant results found."}
            else:
                print("Skipping web search (not needed).")
                return {"web_research_results": None}
                
        except Exception as e:
            print(f"❌ Web Researcher Error: {e}")
            return {"web_research_results": None}

    return run_web_researcher
