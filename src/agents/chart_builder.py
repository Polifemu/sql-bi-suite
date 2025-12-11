import plotly.express as px
import plotly.graph_objects as go
from src.state import AgentState
import pandas as pd

# High-Contrast Color Palettes for Black Background
# Vibrant, saturated colors optimized for dark themes
PALETTES = {
    'business_trend': ['#00D9FF', '#FF00FF', '#00FF88', '#FFFF00', '#FF3366', '#9D00FF'],  # Neon cyan, magenta, green, yellow, red, purple
    'comparison': ['#00FFFF', '#FF1493', '#FFD700', '#00FF00', '#FF6347', '#1E90FF'],      # Cyan, deep pink, gold, lime, tomato, dodger blue
    'heatmap': ['#FF0000', '#FFFF00', '#00FF00'],  # Red-Yellow-Green high contrast
    'categorical': ['#FF0080', '#00FFFF', '#FFFF00', '#00FF00', '#FF8C00', '#8A2BE2']     # Hot pink, cyan, yellow, lime, orange, blue violet
}

def create_chart_builder_node():
    """
    Creates the Chart Builder node.
    Responsibility: Generate advanced Plotly figures with multi-series support, 
    professional palettes, and annotations.
    """
    
    def run_chart_builder(state: AgentState):
        print("--- CHART BUILDER (MULTI-CHART ENHANCED) ---")
        processed_data = state.get('processed_data')
        
        # Get viz_plans (new) or fallback to viz_plan (old) for backward compatibility
        viz_plans = state.get('viz_plans', [])
        if not viz_plans:
            # Fallback to old single viz_plan format
            viz_plan = state.get('viz_plan')
            if viz_plan:
                viz_plans = [viz_plan]
        
        if processed_data is None or not viz_plans:
            return {"charts": [], "chart": None}
            
        df = processed_data
        charts = []
        
        try:
            # Process each viz plan
            for plan_idx, viz_plan in enumerate(viz_plans):
                chart_type = viz_plan.get('chart_type', 'table')
                print(f"🎨 Building chart {plan_idx+1}/{len(viz_plans)}: {chart_type} - {viz_plan.get('title', 'Untitled')}")
                
                fig = None
                
                # Get color palette
                palette_name = viz_plan.get('color_palette', 'business_trend')
                colors = PALETTES.get(palette_name, PALETTES['business_trend'])
                
                # Check if multi-series
                y_axis = viz_plan.get('y_axis')
                is_multi_series = isinstance(y_axis, list) and len(y_axis) > 1
                
                # === F CHART ===
                if chart_type == 'bar':
                    if is_multi_series:
                        # Multi-series bar chart (grouped bars)
                        fig = go.Figure()
                        for idx, y_col in enumerate(y_axis):
                            fig.add_trace(go.Bar(
                                x=df[viz_plan.get('x_axis')],
                                y=df[y_col],
                                name=y_col,
                                marker_color=colors[idx % len(colors)]
                            ))
                        fig.update_layout(barmode='group')
                    else:
                        # Single series bar
                        fig = px.bar(
                            df,
                            x=viz_plan.get('x_axis'),
                            y=y_axis,
                            color=viz_plan.get('color'),
                            color_discrete_sequence=colors,
                            title=viz_plan.get('title')
                        )
                
                # === LINE CHART ===
                elif chart_type == 'line':
                    if is_multi_series:
                        # Multi-series line chart (CRITICAL for comparisons!)
                        fig = go.Figure()
                        for idx, y_col in enumerate(y_axis):
                            fig.add_trace(go.Scatter(
                                x=df[viz_plan.get('x_axis')],
                                y=df[y_col],
                                mode='lines+markers',
                                name=y_col,
                                line=dict(color=colors[idx % len(colors)], width=3),
                                marker=dict(size=8)
                            ))
                    else:
                        # Single series line
                        fig = px.line(
                            df,
                            x=viz_plan.get('x_axis'),
                            y=y_axis,
                            color=viz_plan.get('color'),
                            color_discrete_sequence=colors,
                            title=viz_plan.get('title')
                        )
                        # Enhance single line
                        fig.update_traces(mode='lines+markers', line_width=3, marker_size=8)
                
                # === SCATTER CHART ===
                elif chart_type == 'scatter':
                    fig = px.scatter(
                        df,
                        x=viz_plan.get('x_axis'),
                        y=y_axis if not is_multi_series else y_axis[0],
                        color=viz_plan.get('color'),
                        color_discrete_sequence=colors,
                        title=viz_plan.get('title'),
                        size_max=15
                    )
                
                # === PIE CHART ===
                elif chart_type == 'pie':
                    fig = px.pie(
                        df,
                        names=viz_plan.get('x_axis'),
                        values=y_axis if not is_multi_series else y_axis[0],
                        title=viz_plan.get('title'),
                        color_discrete_sequence=colors
                    )
                    fig.update_traces(textposition='inside', textinfo='percent+label')
                
                # === HEATMAP ===
                elif chart_type == 'heatmap':
                    # Select only numeric columns for correlation
                    numeric_df = df.select_dtypes(include=['number'])
                    if not numeric_df.empty:
                        corr_matrix = numeric_df.corr()
                        fig = px.imshow(
                            corr_matrix,
                            title=viz_plan.get('title'),
                            labels=dict(color="Correlation"),
                            color_continuous_scale='RdYlGn',
                            aspect='auto'
                        )
                        fig.update_xaxes(side="bottom")
                
                # === TABLE (Fallback) ===
                else:
                    fig = go.Figure(data=[go.Table(
                        header=dict(
                            values=list(df.columns),
                            fill_color='#00D9FF',  # Bright cyan for visibility
                            font=dict(color='black', size=14, family='Arial Black'),
                            align='left'
                        ),
                        cells=dict(
                            values=[df[col] for col in df.columns],
                            fill_color='#1A1A1A',  # Dark gray (not pure black)
                            align='left',
                            font=dict(size=12, color='#FFFFFF')  # White text
                        )
                    )])
                    fig.update_layout(title=viz_plan.get('title', "Data Table"))
                
                # === APPLY UNIVERSAL ENHANCEMENTS ===
                if fig and chart_type != 'table':
                    # Set title and dark theme
                    fig.update_layout(
                        title=dict(
                            text=viz_plan.get('title', 'Chart'),
                            font=dict(size=20, family='Arial, sans-serif', color='#FFFFFF'),  # White title
                            x=0.5,
                            xanchor='center'
                        ),
                        font=dict(size=14, color='#FFFFFF'),  # White text
                        hovermode='x unified',
                        template='plotly_white',
                        margin=dict(l=60, r=40, t=80, b=100),  # Increased bottom margin for legend below chart
                        legend=dict(
                            orientation="h",
                            yanchor="top",
                            y=-0.15,  # Legend positioned BELOW the chart to avoid title overlap
                            xanchor="center",
                            x=0.5,
                            font=dict(color='#FFFFFF')  # White legend text
                        ),
                        # High contrast axes
                        xaxis=dict(
                            gridcolor='#333333',  # Dark gray grid
                            zerolinecolor='#666666',
                            color='#FFFFFF'  # White axis labels
                        ),
                        yaxis=dict(
                            gridcolor='#333333',
                            zerolinecolor='#666666',
                            color='#FFFFFF'
                        )
                    )
                    
                    # Add annotations (max, min, avg)
                    annotations_config = viz_plan.get('annotations', [])
                    if annotations_config and chart_type in ['line', 'bar']:
                        for annot_cfg in annotations_config:
                            annot_type = annot_cfg.get('type')
                            
                            # Find the appropriate column for annotation
                            if isinstance(y_axis, list):
                                target_col = y_axis[0] if y_axis else None
                            else:
                                target_col = y_axis
                            
                            if target_col and target_col in df.columns:
                                if annot_type == 'max':
                                    max_idx = df[target_col].idxmax()
                                    max_val = df.loc[max_idx, target_col]
                                    max_x = df.loc[max_idx, viz_plan.get('x_axis')]
                                    fig.add_annotation(
                                        x=max_x,
                                        y=max_val,
                                        text=f"Max: {max_val:.1f}",
                                        showarrow=True,
                                        arrowhead=2,
                                        arrowcolor='#FF0000',      # Bright Red Arrow
                                        bgcolor='#330000',         # Dark Red Background
                                        bordercolor='#FF0000',     # Bright Red Border
                                        font=dict(color='#FFFFFF', size=12, family="Arial Black") # White Bold Text
                                    )
                                elif annot_type == 'min':
                                    min_idx = df[target_col].idxmin()
                                    min_val = df.loc[min_idx, target_col]
                                    min_x = df.loc[min_idx, viz_plan.get('x_axis')]
                                    fig.add_annotation(
                                        x=min_x,
                                        y=min_val,
                                        text=f"Min: {min_val:.1f}",
                                        showarrow=True,
                                        arrowhead=2,
                                        arrowcolor='#00FF00',      # Bright Green Arrow
                                        bgcolor='#003300',         # Dark Green Background
                                        bordercolor='#00FF00',     # Bright Green Border
                                        font=dict(color='#FFFFFF', size=12, family="Arial Black") # White Bold Text
                                    )
                                elif annot_type == 'avg' and chart_type == 'line':
                                    avg_val = df[target_col].mean()
                                    fig.add_hline(
                                        y=avg_val,
                                        line_dash="dash",
                                        line_color="#FFFF00",      # Bright Yellow
                                        annotation_text=f"Avg: {avg_val:.1f}",
                                        annotation_position="right",
                                        annotation_font=dict(color='#FFFF00', size=12, family="Arial Black") # Yellow Text
                                    )
                
                charts.append(fig)
                print(f"✅ Chart {plan_idx+1} Built: {chart_type} | Multi-series: {is_multi_series}")
            
            print(f"✅ Chart Builder: Generated {len(charts)} chart(s) total")
            
            # Backward compatibility: set first chart as 'chart'
            first_chart = charts[0] if charts else None
            
            return {
                "charts": charts,
                "chart": first_chart  # Backward compatibility
            }
            
        except Exception as e:
            print(f"❌ Chart Builder Error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "charts": [],
                "chart": None
            }

    return run_chart_builder

