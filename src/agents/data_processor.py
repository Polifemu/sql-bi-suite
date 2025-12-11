from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from src.config import get_settings
from src.state import AgentState
from src.prompts import DATA_PROCESSOR_PROMPT, BI_ANALYSIS_PROMPT
import pandas as pd
import json
import json




def create_data_processor_node():
    """
    Creates the Data Processor node.
    Responsibility: Clean, format data, and provide rich metadata for visualization.
    """
    settings = get_settings()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.1,
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    def run_data_processor(state: AgentState):
        print("--- DATA PROCESSOR (ENHANCED) ---")
        raw_data = state.get('raw_data')
        user_query = state.get('user_query')
        
        if raw_data is None or raw_data.empty:
            return {"processed_data": raw_data}
            
        df = raw_data.copy()
        
        try:
            # === ENHANCED: Build rich metadata profile ===
            columns_profile = {}
            for col in df.columns:
                profile = {
                    'name': col,
                    'dtype': str(df[col].dtype)
                }
                
                # Type detection
                if pd.api.types.is_datetime64_any_dtype(df[col]):
                    profile['type'] = 'datetime'
                    profile['range'] = [str(df[col].min()), str(df[col].max())]
                elif pd.api.types.is_numeric_dtype(df[col]):
                    profile['type'] = 'numeric'
                    profile['range'] = [float(df[col].min()), float(df[col].max())]
                else:
                    profile['type'] = 'categorical'
                    profile['cardinality'] = int(df[col].nunique())
                
                columns_profile[col] = profile
            
            # Detect temporal nature
            has_datetime = any(p['type'] == 'datetime' for p in columns_profile.values())
            
            # Analyze data structure
            analysis = {
                'shape': df.shape,
                'columns': list(df.columns),
                'types': {k: str(v) for k, v in df.dtypes.to_dict().items()},
                'nulls': df.isnull().sum().to_dict(),
                'columns_profile': columns_profile,
                'temporal_detected': has_datetime
            }
            
            # Ask LLM for smart transformations
            prompt = DATA_PROCESSOR_PROMPT.format(
                user_query=user_query,
                data_preview=df.head(10).to_string(),
                analysis=analysis
            )
            response = llm.invoke(prompt)
            
            # Parse response (handling potential markdown wrapping)
            content = response.content.replace("```json", "").replace("```", "").strip()
            suggestions = json.loads(content)
            
            # Apply transformations carefully
            # 1. Sort (SMART: preserve full dataset for trends)
            if suggestions.get('sort_by') and suggestions['sort_by'] in df.columns:
                ascending = suggestions.get('sort_ascending', False)
                df = df.sort_values(by=suggestions['sort_by'], ascending=ascending)
            
            # 2. Limit ONLY if explicitly requested
            if suggestions.get('limit'):
                limit_val = int(suggestions['limit'])
                # Safety: don't over-limit
                if limit_val > 0 and limit_val < len(df):
                    df = df.head(limit_val)
                    print(f"⚠️ Limited to {limit_val} rows (user requested)")
            
            # 3. Remove duplicates if suggested
            if 'remove_duplicates' in suggestions.get('transformations', []):
                df = df.drop_duplicates()
            
            # 4. Remove null values for chart visualization
            # (raw_data stays intact for BI analysis and CSV)
            df = df.dropna()
            print(f"🧹 Removed null values: {len(df)} rows remaining")
            
            # Build enhanced metadata
            enhanced_metadata = {
                **state.get('metadata', {}),
                'processing': suggestions,
                'columns_profile': columns_profile,
                'temporal_detected': has_datetime,
                'rows_after_processing': len(df)
            }
            
            print(f"✅ Processed: {len(df)} rows, {len(df.columns)} cols | Temporal: {has_datetime}")
            
            return {
                "processed_data": df,
                "metadata": enhanced_metadata
            }
            
        except Exception as e:
            print(f"❌ Data Processor Error: {e}")
            import traceback
            traceback.print_exc()
            # Fallback: return raw data with basic metadata
            fallback_bi = {
                "key_findings": ["Si è verificato un errore durante l'elaborazione dei dati."],
                "trends": ["Impossibile analizzare i trend a causa dell'errore."],
                "recommendations": ["Verificare la query e riprovare."]
            }
            
            return {
                "processed_data": raw_data,
                "metadata": {
                    **state.get('metadata', {}),
                    'processing_error': str(e)
                },
                "bi_comments": fallback_bi
            }

    return run_data_processor
