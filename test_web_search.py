import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.utils.web_search_tool import get_web_search_tool
from src.config import get_settings

def test_search():
    print("Testing WebSearchTool...")
    settings = get_settings()
    print(f"Web Search Enabled: {settings.WEB_SEARCH_ENABLED}")
    
    tool = get_web_search_tool()
    
    if tool.is_available():
        print("✅ Tool is available.")
        
        query = "inflazione media Italia 2024"
        print(f"🔍 Searching for: '{query}'")
        
        results = tool.search_web(query, max_results=1)
        
        if results:
            print(f"✅ Results found ({len(results)} chars):")
            print("-" * 50)
            print(results[:300] + "...")
            print("-" * 50)
        else:
            print("⚠️ No results found.")
    else:
        print("❌ Tool NOT available. Check API keys (TAVILY_API_KEY) or DuckDuckGo library.")

if __name__ == "__main__":
    test_search()
