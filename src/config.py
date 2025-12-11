import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache
from dotenv import load_dotenv

# Explicitly load .env from project root
# This ensures it works regardless of where the script is run from
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(ENV_PATH)

class Settings(BaseSettings):
    # Database Configuration
    MSSQL_HOST: str = Field(..., description="Database Host")
    MSSQL_PORT: str = Field(..., description="Database Location")
    MSSQL_DATABASE: str = Field(..., description="Database Name")
    MSSQL_USERNAME: str = Field(..., description="Database Username")
    MSSQL_PASSWORD: str = Field(..., description="Database Password")
    MSSQL_DRIVER: str = Field("ODBC Driver 17 for SQL Server", description="ODBC Driver")

    # OpenAI Configuration
    OPENAI_API_KEY: str = Field(..., description="OpenAI API Key")
    OPENAI_MODEL: str = Field("gpt-5.1", description="OpenAI Model")
    OPENAI_TEMPERATURE: float = Field(0.2, description="Model Temperature")
    OPENAI_EMBEDDING_MODEL: str = Field("text-embedding-3-small", description="Embedding Model for RAG")

    # Web Search Configuration
    TAVILY_API_KEY: str = Field("", description="Tavily API Key for web search (optional)")
    WEB_SEARCH_ENABLED: bool = Field(True, description="Enable web search for term disambiguation")
    USE_TAVILY: bool = Field(False, description="Use Tavily (paid) or DuckDuckGo (free)")
    
    # RAG Configuration
    RAG_ENABLED: bool = Field(True, description="Enable RAG-based schema retrieval")
    RAG_TOP_K: int = Field(6, description="Number of tables to retrieve with RAG")
    RAG_CACHE_DIR: str = Field(".cache/rag", description="Directory for RAG vector store cache")
    
    # Metadata Cache Configuration
    METADATA_CACHE_ENABLED: bool = Field(True, description="Enable metadata caching")
    METADATA_CACHE_FILE: str = Field(".cache/metadata_cache.json", description="Metadata cache file path")
    
    # Interactive Mode Configuration
    INTERACTIVE_MODE_DEFAULT: bool = Field(False, description="Enable interactive clarification by default")

    # App Configuration
    DEBUG: bool = Field(False, description="Debug Mode")
    
    class Config:
        env_file = str(ENV_PATH)
        env_file_encoding = "utf-8"
        extra = "ignore"

@lru_cache()
def get_settings():
    return Settings()
