from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from src.config import get_settings
from src.state import AgentState
from src.prompts import VIZ_SPECIALIST_PROMPT
import pandas as pd
import numpy as np
import json

def create_viz_specialist_node():
    """
    Creates the Viz Specialist node.
    Responsibility: Intelligent chart type and configuration selection with full dataset analysis.
    """
    settings = get_settings()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.2, # Slightly creative for chart choices
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    def analyze_dataframe(df: pd.DataFrame) -> dict:
        """
        Performs comprehensive statistical analysis of the DataFrame.
        Returns rich metadata for intelligent chart selection.
        """
        analysis = {
            'total_rows': len(df),
            'total_columns': len(df.columns),
            'columns': {}
        }
        
        for col in df.columns:
            col_analysis = {
                'name': col,
                'dtype': str(df[col].dtype),
                'null_count': int(df[col].isnull().sum()),
                'unique_count': int(df[col].nunique())
            }
            
            # Datetime detection
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                col_analysis['type'] = 'datetime'
                col_analysis['range'] = [str(df[col].min()), str(df[col].max())]
                col_analysis['temporal'] = True
            # Numeric detection
            elif pd.api.types.is_numeric_dtype(df[col]):
                col_analysis['type'] = 'numeric'
                col_analysis['range'] = [float(df[col].min()), float(df[col].max())]
                col_analysis['mean'] = float(df[col].mean())
                col_analysis['std'] = float(df[col].std()) if df[col].std() == df[col].std() else 0
                
                # Trend detection for numeric (simple linear regression slope)
                if len(df) > 2:
                    x = np.arange(len(df))
                    y = df[col].fillna(0).values
                    try:
                        slope = np.polyfit(x, y, 1)[0]
                        col_analysis['trend'] = 'increasing' if slope > 0 else 'decreasing' if slope < 0 else 'stable'
                    except:
                        col_analysis['trend'] = 'unknown'
            # Categorical detection
            else:
                col_analysis['type'] = 'categorical'
                col_analysis['cardinality'] = int(df[col].nunique())
                # Sample values
                col_analysis['sample_values'] = df[col].value_counts().head(5).to_dict()
            
            analysis['columns'][col] = col_analysis
        
        # Detect multi-series potential
        numeric_cols = [c for c, info in analysis['columns'].items() if info.get('type') == 'numeric']
        datetime_cols = [c for c, info in analysis['columns'].items() if info.get('type') == 'datetime']
        categorical_cols = [c for c, info in analysis['columns'].items() if info.get('type') == 'categorical']
        
        analysis['summary'] = {
            'has_datetime': len(datetime_cols) > 0,
            'datetime_columns': datetime_cols,
            'numeric_columns': numeric_cols,
            'categorical_columns': categorical_cols,
            'multi_series_potential': len(numeric_cols) > 1 and len(datetime_cols) > 0
        }
        
        return analysis
    
    def run_viz_specialist(state: AgentState):
        print("--- VIZ SPECIALIST (ENHANCED) ---")
        processed_data = state.get('processed_data')
        user_query = state.get('user_query')
        
        if processed_data is None or processed_data.empty:
            return {"viz_plan": {}}
            
        df = processed_data
        
        try:
            # FULL dataset analysis (not just 3 rows!)
            data_profile = analyze_dataframe(df)
            
            # Build enhanced prompt with statistical insights
            prompt = VIZ_SPECIALIST_PROMPT.format(
                user_query=user_query,
                total_rows=data_profile['total_rows'],
                total_columns=data_profile['total_columns'],
                column_analysis=json.dumps(data_profile['columns'], indent=2),
                has_datetime=data_profile['summary']['has_datetime'],
                datetime_columns=data_profile['summary']['datetime_columns'],
                numeric_columns=data_profile['summary']['numeric_columns'],
                categorical_columns=data_profile['summary']['categorical_columns'],
                multi_series_potential=data_profile['summary']['multi_series_potential'],
                data_sample=df.head(5).to_string()
            )
            
            response = llm.invoke(prompt)
            content = response.content.replace("```json", "").replace("```", "").strip()
            viz_plan = json.loads(content)
            
            # Enhanced Validation
            cols = df.columns.tolist()
            
            # Validate x_axis
            if viz_plan.get('x_axis') and viz_plan['x_axis'] not in cols:
                # Auto-fix: choose first datetime or categorical column
                if data_profile['summary']['datetime_columns']:
                    viz_plan['x_axis'] = data_profile['summary']['datetime_columns'][0]
                elif data_profile['summary']['categorical_columns']:
                    viz_plan['x_axis'] = data_profile['summary']['categorical_columns'][0]
                else:
                    viz_plan['x_axis'] = cols[0]
            
            # Validate y_axis (can be string or list)
            y_axis = viz_plan.get('y_axis')
            if isinstance(y_axis, list):
                # Multi-series: validate each column
                valid_y = [y for y in y_axis if y in cols]
                if not valid_y:
                    # Fallback to first numeric column
                    viz_plan['y_axis'] = data_profile['summary']['numeric_columns'][0] if data_profile['summary']['numeric_columns'] else cols[1] if len(cols) > 1 else cols[0]
                else:
                    viz_plan['y_axis'] = valid_y
            else:
                # Single series
                if y_axis and y_axis not in cols:
                    numeric_cols = data_profile['summary']['numeric_columns']
                    viz_plan['y_axis'] = numeric_cols[0] if numeric_cols else (cols[1] if len(cols) > 1 else cols[0])
            
            # Ensure multi_series flag is set correctly
            if isinstance(viz_plan.get('y_axis'), list):
                viz_plan['multi_series'] = True

            # Fallback for missing comments
            if not viz_plan.get('analysis_comments'):
                viz_plan['analysis_comments'] = []
                # Generate basic stats comments
                viz_plan['analysis_comments'].append(f"Analisi su {data_profile['total_rows']} record totali.")
                
                # Add numeric insight if available
                if data_profile['summary']['numeric_columns']:
                    num_col = data_profile['summary']['numeric_columns'][0]
                    col_stats = data_profile['columns'][num_col]
                    if 'mean' in col_stats:
                        viz_plan['analysis_comments'].append(f"La media per '{num_col}' è {col_stats['mean']:.2f}.")
                    if 'trend' in col_stats and col_stats['trend'] != 'unknown':
                        viz_plan['analysis_comments'].append(f"Trend rilevato per '{num_col}': {col_stats['trend']}.")
            
            print(f"📊 Viz Plan: {viz_plan['chart_type']} | Multi-series: {viz_plan.get('multi_series', False)}")
            
            return {"viz_plan": viz_plan}
            
        except Exception as e:
            print(f"❌ Viz Specialist Error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "viz_plan": {
                    "chart_type": "table",
                    "title": "Data Table (Fallback)",
                    "reasoning": f"Error in visualization analysis: {str(e)}",
                    "analysis_comments": [
                        "Non è stato possibile generare un'analisi approfondita a causa di un errore.",
                        "I dati sono comunque visualizzati nella tabella sottostante."
                    ]
                }
            }

    return run_viz_specialist
