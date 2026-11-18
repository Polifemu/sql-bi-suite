import pytest
from sqlalchemy import create_engine

from src.utils.query_validator import QueryValidator
from src.utils.sql_guard import UnsafeQueryError, ensure_read_only


@pytest.mark.parametrize(
    "query",
    [
        "SELECT 1",
        "WITH x AS (SELECT 1 AS a) SELECT a FROM x",
        "SELECT 'DROP TABLE t' AS note",
        "SELECT 1;",
        "SELECT 1 /* ; DROP TABLE t */",
    ],
)
def test_allowed_read_only_queries(query):
    assert ensure_read_only(query)


@pytest.mark.parametrize(
    "query",
    [
        "",
        "INSERT INTO t VALUES (1)",
        "UPDATE t SET x = 1",
        "DELETE FROM t",
        "DROP TABLE t",
        "SELECT * INTO t2 FROM t",
        "SELECT 1; DROP TABLE t",
        "EXEC sp_who",
        "SELECT * FROM OPENROWSET('SQLNCLI', 'x', 'SELECT 1')",
        "SELECT * FROM xp_cmdshell('whoami')",
        "WAITFOR DELAY '00:00:10'",
        "WITH cte AS (SELECT 1) DELETE FROM t",
    ],
)
def test_rejected_queries(query):
    with pytest.raises(UnsafeQueryError):
        ensure_read_only(query)


def test_validator_blocks_writes():
    validator = QueryValidator(create_engine("sqlite://"), ["t"])
    result = validator.validate("DELETE FROM t")
    assert result["is_valid"] is False
    assert result["errors"]


def test_validator_warns_about_select_star():
    validator = QueryValidator(create_engine("sqlite://"), ["t"])
    result = validator.validate("SELECT TOP 10 * FROM t")
    assert result["is_valid"] is True
    assert any("SELECT *" in warning for warning in result["warnings"])
