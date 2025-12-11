import os
import pytest
from src.config import Settings

def test_settings_load_from_env():
    """Test loading settings from environment variables"""
    os.environ["MSSQL_HOST"] = "localhost"
    os.environ["MSSQL_PORT"] = "1433"
    os.environ["MSSQL_DATABASE"] = "TestDB"
    os.environ["MSSQL_USERNAME"] = "sa"
    os.environ["MSSQL_PASSWORD"] = "password"
    os.environ["OPENAI_API_KEY"] = "sk-test"
    
    settings = Settings()
    
    assert settings.MSSQL_HOST == "localhost"
    assert settings.MSSQL_PORT == "1433"
    assert settings.MSSQL_DATABASE == "TestDB"
    assert settings.OPENAI_API_KEY == "sk-test"
    assert settings.DEBUG is False  # Default value

def test_settings_validation_error():
    """Test that missing required fields raise validation error"""
    # Clear env vars
    if "MSSQL_HOST" in os.environ: del os.environ["MSSQL_HOST"]
    
    with pytest.raises(ValueError):
        Settings()
