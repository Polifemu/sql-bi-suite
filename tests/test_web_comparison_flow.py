
import unittest
from unittest.mock import MagicMock, patch
import pandas as pd
import json
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.state import AgentState

class TestWebComparisonFlow(unittest.TestCase):
    
    def setUp(self):
        # Mock settings
        self.mock_settings_patcher = patch('src.config.get_settings')
        self.mock_get_settings = self.mock_settings_patcher.start()
        self.mock_settings = MagicMock()
        self.mock_settings.OPENAI_MODEL = "gpt-4o"
        self.mock_settings.OPENAI_API_KEY = "dummy_key"
        self.mock_settings.WEB_SEARCH_ENABLED = True
        self.mock_settings.USE_TAVILY = True
        self.mock_settings.TAVILY_API_KEY = "dummy_tavily_key"
        self.mock_get_settings.return_value = self.mock_settings

    def tearDown(self):
        self.mock_settings_patcher.stop()

    @patch('src.agents.web_researcher.get_web_search_tool')
    @patch('src.agents.web_researcher.ChatOpenAI')
    def test_web_researcher_finds_data(self, MockLLM, mock_get_tool):
        from src.agents.web_researcher import create_web_researcher_node
        
        # Setup Mock Tool
        mock_tool = MagicMock()
        mock_tool.is_available.return_value = True
        mock_tool.search_web.return_value = "External data found."
        mock_get_tool.return_value = mock_tool
        
        # Setup Mock LLM
        mock_llm_instance = MagicMock()
        mock_llm_instance.invoke.return_value.content = json.dumps({
            "search_needed": True,
            "search_query": "test query",
            "reasoning": "Need external data"
        })
        MockLLM.return_value = mock_llm_instance
        
        # Setup State
        state = AgentState()
        state['user_query'] = "Compare internal vs external"
        state['raw_data'] = pd.DataFrame({'col1': [1, 2]})
        
        # Run Agent
        web_researcher = create_web_researcher_node()
        result = web_researcher(state)
        
        # Assertions
        self.assertIsNotNone(result.get('web_research_results'))
        self.assertEqual(result['web_research_results'], "External data found.")
        mock_tool.search_web.assert_called_once()

    @patch('src.agents.bi_analyst.ChatOpenAI')
    def test_bi_analyst_uses_web_data(self, MockLLM):
        from src.agents.bi_analyst import create_bi_analyst_node
        
        # Setup Mock LLM
        mock_llm_instance = MagicMock()
        mock_llm_instance.invoke.return_value.content = json.dumps({
            "executive_summary": "Comparison with external data shows positive trend.",
            "key_points": ["Point 1"]
        })
        MockLLM.return_value = mock_llm_instance
        
        # Setup State
        state = AgentState()
        state['user_query'] = "Compare internal vs external"
        state['raw_data'] = pd.DataFrame({'col1': [1, 2]})
        state['web_research_results'] = "External data: Inflation is 2%"
        
        # Run Agent
        bi_analyst = create_bi_analyst_node()
        result = bi_analyst(state)
        
        # Assertions
        bi_comments = result.get('bi_comments', {})
        self.assertIn("Comparison", bi_comments.get('executive_summary'))
        
        # Verify prompt contained web results (indirectly via what LLM received)
        # In a real unit test we might inspect the call args of llm.invoke
        call_args = mock_llm_instance.invoke.call_args
        prompt_text = call_args[0][0]
        self.assertIn("External data: Inflation is 2%", prompt_text)

    @patch('src.agents.viz_specialist.ChatOpenAI')
    def test_viz_specialist_uses_web_data(self, MockLLM):
        from src.agents.viz_specialist import create_viz_specialist_node
        
        # Setup Mock LLM
        mock_llm_instance = MagicMock()
        mock_llm_instance.invoke.return_value.content = json.dumps({
            "charts": [{
                "chart_type": "bar",
                "x_axis": "col1",
                "y_axis": "col2",
                "title": "Revenue vs Inflation (2%)"
            }],
            "reasoning": "Included inflation in title"
        })
        MockLLM.return_value = mock_llm_instance
        
        # Setup State
        state = AgentState()
        state['user_query'] = "Compare internal vs external"
        state['processed_data'] = pd.DataFrame({'col1': ['A', 'B'], 'col2': [10, 20]})
        state['web_research_results'] = "Inflation is 2%"
        
        # Run Agent
        viz_specialist = create_viz_specialist_node()
        result = viz_specialist(state)
        
        # Assertions
        viz_plans = result.get('viz_plans', [])
        self.assertTrue(len(viz_plans) > 0)
        self.assertIn("Inflation", viz_plans[0]['title'])
        
        # Verify prompt contained web results
        call_args = mock_llm_instance.invoke.call_args
        prompt_text = call_args[0][0]
        self.assertIn("Inflation is 2%", prompt_text)

if __name__ == '__main__':
    unittest.main()
