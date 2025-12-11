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
        print("--- VIZ SPECIALIST (MULTI-CHART ENHANCED) ---")
        processed_data = state.get('processed_data')
        raw_data = state.get('raw_data')
        user_query = state.get('user_query')
        
        if processed_data is None or processed_data.empty:
            return {"viz_plans": [], "charts": []}
            
        # Use processed_data for chart configuration
        chart_df = processed_data
        
        # Use raw_data for deep analysis (if available, else fallback to processed)
        analysis_df = raw_data if raw_data is not None and not raw_data.empty else processed_data
        
        try:
            # 1. Profile RAW DATA for Insights
            raw_profile = analyze_dataframe(analysis_df)
            
            # 2. Profile CHART DATA for Visualization
            chart_profile = analyze_dataframe(chart_df)
            
            # Build enhanced prompt with dual profiles
            prompt = VIZ_SPECIALIST_PROMPT.format(
                user_query=user_query,
                # Raw Data Profile (for Analysis)
                raw_total_rows=raw_profile['total_rows'],
                raw_total_columns=raw_profile['total_columns'],
                raw_column_analysis=json.dumps(raw_profile['columns'], indent=2),
                raw_summary=json.dumps(raw_profile['summary'], indent=2),
                # Chart Data Profile (for Visualization)
                chart_total_rows=chart_profile['total_rows'],
                chart_data_sample=chart_df.head(5).to_string(),
                web_research_results=state.get('web_research_results') if state.get('web_research_results') else "None"
            )
            
            print("🔍 DEBUG: Invoking LLM for viz plan(s)...")
            response = llm.invoke(prompt)
            content = response.content.replace("```json", "").replace("```", "").strip()
            
            print(f"🔍 DEBUG: LLM Response (first 500 chars): {content[:500]}")
            
            llm_response = json.loads(content)
            
            # Parse multi-chart response
            viz_plans = []
            
            # Check if response has the new multi-chart format
            if "charts" in llm_response and isinstance(llm_response["charts"], list):
                viz_plans = llm_response["charts"]
                reasoning = llm_response.get("reasoning", "")
                print(f"📊 Multi-chart reasoning: {reasoning}")
            else:
                # Backward compatibility: single chart format
                print("⚠️ DEBUG: LLM returned single-chart format, wrapping in list")
                viz_plans = [llm_response]
            
            # Validate and fix each viz plan
            cols = chart_df.columns.tolist()
            validated_plans = []
            
            for idx, viz_plan in enumerate(viz_plans):
                print(f"🔍 DEBUG: Validating chart {idx+1}/{len(viz_plans)}: {viz_plan.get('chart_type')}")
                
                # Validate x_axis
                if viz_plan.get('x_axis') and viz_plan['x_axis'] not in cols:
                    print(f"⚠️ DEBUG: x_axis '{viz_plan['x_axis']}' not in columns {cols}, auto-fixing...")
                    # Auto-fix: choose first datetime or categorical column
                    if chart_profile['summary']['datetime_columns']:
                        viz_plan['x_axis'] = chart_profile['summary']['datetime_columns'][0]
                    elif chart_profile['summary']['categorical_columns']:
                        viz_plan['x_axis'] = chart_profile['summary']['categorical_columns'][0]
                    else:
                        viz_plan['x_axis'] = cols[0]
                
                # Validate y_axis (can be string or list)
                y_axis = viz_plan.get('y_axis')
                if isinstance(y_axis, list):
                    # Multi-series: validate each column
                    valid_y = [y for y in y_axis if y in cols]
                    if not valid_y:
                        # Fallback to first numeric column
                        viz_plan['y_axis'] = chart_profile['summary']['numeric_columns'][0] if chart_profile['summary']['numeric_columns'] else cols[1] if len(cols) > 1 else cols[0]
                    else:
                        viz_plan['y_axis'] = valid_y
                else:
                    # Single series
                    if y_axis and y_axis not in cols:
                        numeric_cols = chart_profile['summary']['numeric_columns']
                        viz_plan['y_axis'] = numeric_cols[0] if numeric_cols else (cols[1] if len(cols) > 1 else cols[0])
                
                # Ensure multi_series flag is set correctly
                if isinstance(viz_plan.get('y_axis'), list):
                    viz_plan['multi_series'] = True
                
                validated_plans.append(viz_plan)
            
            print(f"📊 Viz Specialist: Generated {len(validated_plans)} chart(s)")
            for idx, plan in enumerate(validated_plans):
                print(f"  Chart {idx+1}: {plan['chart_type']} - {plan.get('title', 'Untitled')}")
            
            # Also set backward compatibility fields (first chart only)
            backward_compat = {}
            if validated_plans:
                backward_compat = {
                    "viz_plan": validated_plans[0],  # For backward compatibility
                    "chart": None  # Will be set by chart_builder
                }
            
            return {
                "viz_plans": validated_plans,
                **backward_compat
            }
            
        except Exception as e:
            print(f"❌ Viz Specialist Error: {e}")
            import traceback
            print("🔍 DEBUG: Full traceback:")
            traceback.print_exc()
            print(f"🔍 DEBUG: Falling back to table due to error")
            fallback_plan = {
                "chart_type": "table",
                "title": "Data Table (Fallback)",
                "reasoning": f"Error in visualization analysis: {str(e)}"
            }
            return {
                "viz_plans": [fallback_plan],
                "viz_plan": fallback_plan  # Backward compatibility
            }

    return run_viz_specialist

