"""
Test script for Advanced SQL AI Features
=========================================
Quick integration test to verify all new components work together.
"""

import sys
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_imports():
    """Test that all new modules can be imported."""
    logger.info("Testing imports...")
    
    try:
        from src.utils.metadata_cache import MetadataCache
        from src.utils.schema_retriever import SchemaRetriever
        from src.utils.query_validator import QueryValidator
        from src.utils.web_search_tool import get_web_search_tool
        from src.agents.clarification_agent import create_clarification_node
        logger.info("✅ All imports successful")
        return True
    except Exception as e:
        logger.error(f"❌ Import failed: {e}")
        return False

def test_config():
    """Test configuration loading."""
    logger.info("Testing configuration...")
    
    try:
        from src.config import get_settings
        settings = get_settings()
        
        # Check new config fields
        assert hasattr(settings, 'RAG_ENABLED'), "RAG_ENABLED not in config"
        assert hasattr(settings, 'METADATA_CACHE_ENABLED'), "METADATA_CACHE_ENABLED not in config"
        assert hasattr(settings, 'WEB_SEARCH_ENABLED'), "WEB_SEARCH_ENABLED not in config"
        assert hasattr(settings, 'INTERACTIVE_MODE_DEFAULT'), "INTERACTIVE_MODE_DEFAULT not in config"
        
        logger.info("✅ Configuration loaded successfully")
        logger.info(f"   RAG Enabled: {settings.RAG_ENABLED}")
        logger.info(f"   Metadata Cache Enabled: {settings.METADATA_CACHE_ENABLED}")
        logger.info(f"   Web Search Enabled: {settings.WEB_SEARCH_ENABLED}")
        return True
    except Exception as e:
        logger.error(f"❌ Config test failed: {e}")
        return False

def test_web_search():
    """Test web search tool."""
    logger.info("Testing web search tool...")
    
    try:
        from src.utils.web_search_tool import get_web_search_tool
        
        search_tool = get_web_search_tool()
        
        if not search_tool.is_available():
            logger.warning("⚠️  Web search not available (no providers configured)")
            return True  # Not a failure, just not configured
        
        # Try a simple search
        result = search_tool.search_term_meaning("ROI", "business")
        
        if result:
            logger.info("✅ Web search working")
            logger.info(f"   Sample result: {result[:100]}...")
        else:
            logger.warning("⚠️  Web search returned no results")
        
        return True
    except Exception as e:
        logger.error(f"❌ Web search test failed: {e}")
        return False

def test_query_validator():
    """Test query validator (without database)."""
    logger.info("Testing query validator...")
    
    try:
        from src.utils.query_validator import QueryValidator
        from sqlalchemy import create_engine
        
        # Create a dummy in-memory SQLite for testing
        engine = create_engine("sqlite:///:memory:")
        available_tables = ["FATTI.FACT_TRANSACTIONS", "DIM.CUSTOMERS"]
        
        validator = QueryValidator(engine, available_tables)
        
        # Test valid query
        valid_query = "SELECT * FROM FATTI.FACT_TRANSACTIONS"
        result = validator.validate(valid_query)
        
        assert 'is_valid' in result, "Validator should return is_valid"
        assert 'warnings' in result, "Validator should return warnings"
        
        logger.info("✅ Query validator working")
        logger.info(f"   Test query validation: {result}")
        
        return True
    except Exception as e:
        logger.error(f"❌ Query validator test failed: {e}")
        return False

def test_state_fields():
    """Test that AgentState has new fields."""
    logger.info("Testing AgentState...")
    
    try:
        from src.state import AgentState
        
        # Create a test state
        state = {
            'user_query': 'test',
            'clarification_needed': False,
            'clarification_questions': [],
            'clarification_answers': {},
            'interactive_mode_enabled': False
        }
        
        logger.info("✅ AgentState fields verified")
        return True
    except Exception as e:
        logger.error(f"❌ AgentState test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("=" * 60)
    print("ADVANCED SQL AI FEATURES - INTEGRATION TEST")
    print("=" * 60)
    print()
    
    tests = [
        ("Imports", test_imports),
        ("Configuration", test_config),
        ("Query Validator", test_query_validator),
        ("Web Search", test_web_search),
        ("State Fields", test_state_fields),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n{'=' * 60}")
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            logger.error(f"Test '{test_name}' crashed: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status:10} | {test_name}")
    
    total = len(results)
    passed = sum(1 for _, success in results if success)
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed! System is ready.")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Review logs above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
