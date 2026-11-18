import pytest
from sqlalchemy import create_engine

from src.sql_guard import ReadOnlySQLDatabase, UnsafeQueryError, ensure_read_only


@pytest.mark.parametrize(
    "query",
    [
        "SELECT 1",
        "select id, name from DIM.CUSTOMERS",
        "WITH x AS (SELECT 1 AS a) SELECT a FROM x",
        "SELECT 'DROP TABLE t' AS note",
        "SELECT 'OPENROWSET' AS note",
        "SELECT 'sp_who' AS note",
        "SELECT 1;",
        "-- comment\nSELECT 1",
        "SELECT 1 /* ; DROP TABLE t */",
        "SELECT '--not a comment' AS note",
    ],
)
def test_allowed_read_only_queries(query):
    assert ensure_read_only(query)


@pytest.mark.parametrize(
    "query",
    [
        "",
        "   ",
        "INSERT INTO t VALUES (1)",
        "UPDATE t SET x = 1",
        "DELETE FROM t",
        "MERGE INTO t USING s ON 1 = 1 WHEN MATCHED THEN DELETE",
        "DROP TABLE t",
        "CREATE TABLE t (id INT)",
        "ALTER TABLE t ADD x INT",
        "TRUNCATE TABLE t",
        "SELECT * INTO t2 FROM t",
        "SELECT 1; DROP TABLE t",
        "EXEC sp_who",
        "EXECUTE('DROP TABLE t')",
        "SELECT * FROM OPENROWSET('SQLNCLI', 'x', 'SELECT 1')",
        "SELECT * FROM OPENQUERY(srv, 'SELECT 1')",
        "SELECT * FROM xp_cmdshell('whoami')",
        "WAITFOR DELAY '00:00:10'",
        "WITH cte AS (SELECT 1) DELETE FROM t",
        "SELECT NEXT VALUE FOR dbo.seq",
        "USE master",
        "SELECT * FROM t; SELECT * FROM u",
    ],
)
def test_rejected_queries(query):
    with pytest.raises(UnsafeQueryError):
        ensure_read_only(query)


def test_comments_are_removed():
    result = ensure_read_only("-- comment\nSELECT 1 /* block */")
    assert "comment" not in result
    assert "block" not in result
    assert "SELECT 1" in result


def test_readonly_database_blocks_writes_without_touching_db():
    db = ReadOnlySQLDatabase(create_engine("sqlite://"))
    result = db.run_no_throw("DELETE FROM t")
    assert result.startswith("Error:")
    assert "read-only" in result.lower() or "forbidden" in result.lower()
