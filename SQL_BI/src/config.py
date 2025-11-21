from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache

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
    OPENAI_MODEL: str = Field("gpt-4o", description="OpenAI Model")
    OPENAI_TEMPERATURE: float = Field(0.2, description="Model Temperature")

    # App Configuration
    DEBUG: bool = Field(False, description="Debug Mode")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

@lru_cache()
def get_settings():
    return Settings()
