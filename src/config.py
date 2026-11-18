"""Application configuration loaded from environment variables / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"


class Settings(BaseSettings):
    """Validated settings.

    The .env file is resolved relative to the project root, so the app works
    regardless of the directory it is launched from.
    """

    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    MSSQL_HOST: str = Field(..., description="SQL Server host")
    MSSQL_PORT: str = Field("1433", description="SQL Server location")
    MSSQL_DATABASE: str = Field(..., description="Database name")
    MSSQL_USERNAME: str = Field(..., description="Database user")
    MSSQL_PASSWORD: str = Field(..., description="Database password")
    MSSQL_DRIVER: str = Field(
        "ODBC Driver 17 for SQL Server", description="ODBC driver name"
    )
    MSSQL_CONNECT_TIMEOUT: int = Field(10, description="Login timeout in seconds")

    # OpenAI
    OPENAI_API_KEY: str = Field(..., description="OpenAI API key")
    OPENAI_MODEL: str = Field("gpt-5.1", description="Chat model")
    OPENAI_TEMPERATURE: float = Field(0.2, ge=0, le=2)
    OPENAI_TIMEOUT: int = Field(120, description="OpenAI request timeout (seconds)")

    # Agent behaviour
    DEBUG: bool = Field(False, description="Verbose agent output")
    SQL_AGENT_MAX_ITERATIONS: int = Field(15, ge=1)
    SQL_AGENT_MAX_EXECUTION_TIME: int = Field(120, ge=1)
    MAX_HISTORY_MESSAGES: int = Field(10, ge=0)
    SAMPLE_ROWS: int = Field(5, ge=0, le=20)


@lru_cache
def get_settings() -> Settings:
    return Settings()
