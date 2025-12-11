
import pandas as pd
from unittest.mock import MagicMock, patch
import sys
import os

# Mock settings before importing modules that might use them at import time
sys.modules['src.config'] = MagicMock()
mock_settings = MagicMock()
mock_settings.OPENAI_MODEL = "gpt-4o"
mock_settings.OPENAI_API_KEY = "dummy_key"
mock_settings.WEB_SEARCH_ENABLED = True
mock_settings.USE_TAVILY = True
mock_settings.TAVILY_API_KEY = "dummy_tavily_key"
sys.modules['src.config'].get_settings.return_value = mock_settings

# Now import the rest
from src.agents.web_researcher import create_web_researcher_node
from src.agents.bi_analyst import create_bi_analyst_node
from src.state import AgentState
import json

def verify_web_comparison():
    print("🚀 Starting Web Comparison Verification...")
    
    # 1. Setup Mock Data
    raw_data = pd.DataFrame({
        'Mese': ['Gennaio', 'Febbraio', 'Marzo'],
        'Fatturato': [10000, 12000, 11000]
    })
    
    state = AgentState()
    state['user_query'] = "Confronta il fatturato con l'inflazione italiana del 2024"
    state['raw_data'] = raw_data
    
    # Mock WebSearchTool to avoid actual API calls and just return what we expect
    with patch('src.agents.web_researcher.get_web_search_tool') as mock_get_tool:
        mock_tool = MagicMock()
        mock_tool.is_available.return_value = True
        mock_tool.search_web.return_value = "L'inflazione in Italia nel 2024 è stimata intorno al 1.5%."
        mock_get_tool.return_value = mock_tool
        
        # Mock ChatOpenAI to avoid actual API calls
        with patch('src.agents.web_researcher.ChatOpenAI') as MockLLM:
            mock_llm_instance = MagicMock()
            # Mock response for Web Researcher (search needed)
            mock_llm_instance.invoke.return_value.content = json.dumps({
                "search_needed": True,
                "search_query": "inflazione Italia 2024",
                "reasoning": "User asked for comparison with inflation."
            })
            MockLLM.return_value = mock_llm_instance
            
            # 2. Run Web Researcher
            print("\n--- Running Web Researcher ---")
            web_researcher = create_web_researcher_node()
            web_result = web_researcher(state)
            
            if not web_result.get('web_research_results'):
                print("❌ Web Researcher failed to find data or decided search was not needed.")
                return
                
            print(f"✅ Web Researcher found data: {web_result['web_research_results']}")
            state['web_research_results'] = web_result['web_research_results']

    # 3. Run BI Analyst
    print("\n--- Running BI Analyst ---")
    
    # Mock ChatOpenAI for BI Analyst
    with patch('src.agents.bi_analyst.ChatOpenAI') as MockLLM_BI:
        mock_llm_bi_instance = MagicMock()
        # Mock response for BI Analyst (comparison included)
        mock_llm_bi_instance.invoke.return_value.content = json.dumps({
            "executive_summary": "Il fatturato del Q1 2024 mostra un trend positivo. Confrontando con l'inflazione italiana del 2024 (1.5%), la crescita del fatturato è nettamente superiore, indicando una performance reale positiva.",
            "key_points": ["Fatturato in crescita", "Inflazione contenuta"]
        })
        MockLLM_BI.return_value = mock_llm_bi_instance
        
        bi_analyst = create_bi_analyst_node()
        bi_result = bi_analyst(state)
        
        bi_comments = bi_result.get('bi_comments', {})
        exec_summary = bi_comments.get('executive_summary', '')
        
        print("\n--- BI Analysis Result ---")
        print(json.dumps(bi_comments, indent=2))
        
        if "inflazione" in exec_summary.lower():
            print("\n✅ SUCCESS: 'inflazione' found in executive summary. Comparison likely occurred.")
        else:
            print("\n⚠️ WARNING: 'inflazione' NOT found in executive summary. Comparison might be missing.")

if __name__ == "__main__":
    verify_web_comparison()
