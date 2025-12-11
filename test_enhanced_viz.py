"""
Test to verify that the enhanced visualization system works correctly.
This tests the new multi-series and intelligent chart selection capabilities.
"""
import pandas as pd
import sys
import os
sys.path.append('.')

# Mock environment variables for testing
os.environ.setdefault('OPENAI_API_KEY', 'test-key-for-structure-test')
os.environ.setdefault('MSSQL_HOST', 'localhost')
os.environ.setdefault('MSSQL_PORT', '1433')
os.environ.setdefault('MSSQL_DATABASE', 'testdb')
os.environ.setdefault('MSSQL_USERNAME', 'test')
os.environ.setdefault('MSSQL_PASSWORD', 'test')

from src.agents.viz_specialist import create_viz_specialist_node
from src.agents.chart_builder import create_chart_builder_node
from src.state import AgentState

def test_multi_series_detection():
    """Test that multi-series are detected and visualized correctly."""
    
    # Create sample time series data with multiple metrics
    data = {
        'Month': pd.date_range('2024-01', periods=12, freq='M'),
        'Sales_Product_A': [100, 120, 115, 130, 145, 160, 155, 170, 180, 175, 190, 200],
        'Sales_Product_B': [80, 85, 90, 95, 88, 92, 100, 105, 110, 108, 115, 120],
        'Sales_Product_C': [60, 65, 70, 68, 75, 80, 85, 82, 90, 95, 92, 100]
    }
    df = pd.DataFrame(data)
    
    # Create state
    state = {
        'user_query': 'Show me monthly sales trends for all products',
        'sql_query': 'SELECT * FROM sales',
        'raw_data': df,
        'processed_data': df,
        'viz_plan': {},
        'chart': None,
        'metadata': {},
        'messages': []
    }
    
    # Run Viz Specialist
    viz_specialist = create_viz_specialist_node()
    result = viz_specialist(state)
    
    viz_plan = result['viz_plan']
    print("=" * 60)
    print("TEST: Multi-Series Time Series Detection")
    print("=" * 60)
    print(f"Chart Type: {viz_plan.get('chart_type')}")
    print(f"X Axis: {viz_plan.get('x_axis')}")
    print(f"Y Axis: {viz_plan.get('y_axis')}")
    print(f"Multi-Series: {viz_plan.get('multi_series')}")
    print(f"Color Palette: {viz_plan.get('color_palette')}")
    print(f"Reasoning: {viz_plan.get('reasoning')}")
    
    # Verify expectations
    assert viz_plan.get('chart_type') == 'line', f"Expected line chart, got {viz_plan.get('chart_type')}"
    assert viz_plan.get('multi_series') == True, "Expected multi_series to be True"
    assert isinstance(viz_plan.get('y_axis'), list), "Expected y_axis to be a list for multi-series"
    assert len(viz_plan.get('y_axis', [])) >= 2, "Expected at least 2 series in y_axis"
    
    print("\n✅ Multi-series detection: PASSED")
    
    # Run Chart Builder
    state['viz_plan'] = viz_plan
    chart_builder = create_chart_builder_node()
    chart_result = chart_builder(state)
    
    assert chart_result['chart'] is not None, "Chart should be generated"
    print("✅ Chart generation: PASSED")
    
    return True

def test_categorical_bar_chart():
    """Test categorical data creates bar chart."""
    
    data = {
        'Region': ['North', 'South', 'East', 'West', 'Central'],
        'Revenue': [15000, 12000, 18000, 9000, 14000]
    }
    df = pd.DataFrame(data)
    
    state = {
        'user_query': 'Show me revenue by region',
        'sql_query': 'SELECT * FROM revenue',
        'raw_data': df,
        'processed_data': df,
        'viz_plan': {},
        'chart': None,
        'metadata': {},
        'messages': []
    }
    
    viz_specialist = create_viz_specialist_node()
    result = viz_specialist(state)
    
    viz_plan = result['viz_plan']
    print("\n" + "=" * 60)
    print("TEST: Categorical Bar Chart Detection")
    print("=" * 60)
    print(f"Chart Type: {viz_plan.get('chart_type')}")
    print(f"X Axis: {viz_plan.get('x_axis')}")
    print(f"Y Axis: {viz_plan.get('y_axis')}")
    print(f"Reasoning: {viz_plan.get('reasoning')}")
    
    # Verify it chose bar chart
    assert viz_plan.get('chart_type') == 'bar', f"Expected bar chart, got {viz_plan.get('chart_type')}"
    print("✅ Categorical bar chart detection: PASSED")
    
    # Generate chart
    state['viz_plan'] = viz_plan
    chart_builder = create_chart_builder_node()
    chart_result = chart_builder(state)
    
    assert chart_result['chart'] is not None, "Chart should be generated"
    print("✅ Bar chart generation: PASSED")
    
    return True

if __name__ == '__main__':
    print("🧪 Testing Enhanced Visualization System\n")
    
    try:
        test_multi_series_detection()
        test_categorical_bar_chart()
        
        print("\n" + "=" * 60)
        print("🎉 ALL TESTS PASSED!")
        print("=" * 60)
        print("\nThe enhanced visualization system is working correctly:")
        print("  ✅ Multi-series detection")
        print("  ✅ Intelligent chart type selection")
        print("  ✅ Professional chart generation")
        print("\nYou can now run: streamlit run main.py")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
