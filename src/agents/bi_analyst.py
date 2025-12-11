from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from src.config import get_settings
from src.state import AgentState
from src.prompts import BI_ANALYSIS_PROMPT
import pandas as pd
import json

def create_bi_analyst_node():
    """
    Creates the BI Analyst node.
    Responsibility: Generate insightful business intelligence comments based on the data.
    """
    settings = get_settings()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.2, # Slightly creative for insights
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    def run_bi_analyst(state: AgentState):
        print("--- BI ANALYST ---")
        # Use RAW DATA as requested by user
        data = state.get('raw_data')
        user_query = state.get('user_query')
        
        # If no data, return empty comments
        if data is None or data.empty:
            print("⚠️ No raw data available for BI analysis.")
            return {
                "bi_comments": {
                    "executive_summary": "Nessun dato grezzo disponibile per l'analisi. La query non ha restituito risultati.",
                    "key_points": []
                }
            }
            
        try:
            # Build data profile for the prompt
            columns_profile = {}
            for col in data.columns:
                profile = {
                    'name': col,
                    'dtype': str(data[col].dtype)
                }
                if pd.api.types.is_numeric_dtype(data[col]):
                    profile['type'] = 'numeric'
                    profile['mean'] = float(data[col].mean())
                elif pd.api.types.is_datetime64_any_dtype(data[col]):
                    profile['type'] = 'datetime'
                else:
                    profile['type'] = 'categorical'
                    profile['unique_count'] = int(data[col].nunique())
                columns_profile[col] = profile

            data_profile = {
                'total_rows': len(data),
                'total_columns': len(data.columns),
                'columns': columns_profile
            }
            
            print(f"🔍 DEBUG BI: Generating analysis for {len(data)} rows (RAW DATA)")
            
            # Get web research results if available
            web_results = state.get('web_research_results')
            if web_results:
                print(f"🌍 Incorporating web research results into BI analysis...")
            
            # Create prompt
            prompt = BI_ANALYSIS_PROMPT.format(
                user_query=user_query,
                data_profile=json.dumps(data_profile, indent=2),
                data_sample=data.head(10).to_string(),
                web_research_results=web_results if web_results else "Nessun dato esterno disponibile."
            )
            
            print(f"🔍 DEBUG BI: Invoking LLM...")
            # Invoke LLM
            response = llm.invoke(prompt)
            content = response.content.replace("```json", "").replace("```", "").strip()
            
            print(f"🔍 DEBUG BI: LLM Response (first 300 chars): {content[:300]}")
            
            bi_analysis = json.loads(content)
            
            # Validate structure
            required_keys = ['executive_summary']
            if not all(k in bi_analysis for k in required_keys):
                print("⚠️ Missing keys in BI analysis, using fallback.")
                raise ValueError("Missing required fields in BI analysis")
                
            print(f"✅ BI Analysis generated: {len(bi_analysis.get('executive_summary', ''))} chars")
            
            return {"bi_comments": bi_analysis}
            
        except Exception as e:
            print(f"❌ BI Analyst Error: {e}")
            import traceback
            traceback.print_exc()
            
            # Fallback
            return {
                "bi_comments": {
                    "executive_summary": "Analisi non disponibile a causa di un errore tecnico. Consultare i dati grezzi.",
                    "key_points": []
                }
            }

    return run_bi_analyst
