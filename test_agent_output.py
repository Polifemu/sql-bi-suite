import os
import sys
from langchain_core.messages import HumanMessage
from src.database import DatabaseManager
from src.agents.graph import create_graph
from src.config import get_settings

# Trigger env loading
settings = get_settings()

def test_agent_output():
    print("Initializing Database...")
    db_manager = DatabaseManager()
    db, table_list, engine = db_manager.init_database()
    
    print("Creating Graph...")
    graph = create_graph(db)
    
    # Test Query
    query = "Dammi il totale venduto per anno"
    print(f"\nTesting Query: {query}")
    
    initial_state = {
        "messages": [HumanMessage(content=query)],
        "data_context": "",
        "charts": []
    }
    
    print("Invoking Graph...")
    try:
        final_state = graph.invoke(initial_state)
        
        print("\n--- FINAL STATE ---")
        messages = final_state.get("messages", [])
        if messages:
            last_msg = messages[-1]
            print(f"Last Message Role: {last_msg.type}")
            print(f"Last Message Content:\n{last_msg.content}")
        else:
            print("No messages returned.")
            
        charts = final_state.get("charts", [])
        print(f"\nCharts count: {len(charts)}")
        if charts:
            print("Charts data present.")
            
    except Exception as e:
        print(f"Graph invocation failed: {e}")

if __name__ == "__main__":
    test_agent_output()
