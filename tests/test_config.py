import pytest
from pydantic import ValidationError

from src.config import Settings

REQUIRED_ENV = {
    "MSSQL_HOST": "localhost",
    "MSSQL_PORT": "1433",
    "MSSQL_DATABASE": "TestDB",
    "MSSQL_USERNAME": "sa",
    "MSSQL_PASSWORD": "password",
    "OPENAI_API_KEY": "sk-test",
}


def test_settings_load_from_environment(monkeypatch):
    for key, value in REQUIRED_ENV.items():
        monkeypatch.setenv(key, value)

    settings = Settings(_env_file=None)

    assert settings.MSSQL_HOST == "localhost"
    assert settings.MSSQL_PORT == "1433"
    assert settings.OPENAI_MODEL == "gpt-5.1"
    assert settings.MAX_HISTORY_MESSAGES == 10


def test_missing_required_setting_raises(monkeypatch):
    for key in REQUIRED_ENV:
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
