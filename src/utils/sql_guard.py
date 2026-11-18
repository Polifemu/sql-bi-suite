"""Read-only SQL guard.

The LLM is instructed to generate SELECT queries only, but a prompt is not a
security boundary: prompt injection or a model mistake could still produce a
write/DDL statement.  Every query executed through :class:`ReadOnlySQLDatabase`
is validated here before it reaches SQL Server.

The guard is intentionally conservative.  It allows a single ``SELECT`` or
``WITH`` statement and rejects DML/DDL, multiple statements and SQL Server
features that can read/write outside the database or execute code.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

import sqlparse
from langchain_community.utilities import SQLDatabase
from sqlparse import tokens as T


class UnsafeQueryError(ValueError):
    """Raised when a query is not a single read-only statement."""


# Keywords that must never appear in a read-only statement.  ``INTO`` is
# included because ``SELECT ... INTO`` creates a table.
_FORBIDDEN_KEYWORDS = {
    "ALTER",
    "BACKUP",
    "BULK",
    "CREATE",
    "DBCC",
    "DELETE",
    "DENY",
    "DROP",
    "EXEC",
    "EXECUTE",
    "GRANT",
    "INSERT",
    "INTO",
    "KILL",
    "MERGE",
    "RECONFIGURE",
    "RESTORE",
    "REVOKE",
    "SHUTDOWN",
    "TRUNCATE",
    "UPDATE",
    "USE",
    "WAITFOR",
}

# Server-side features that can execute code or access external resources even
# inside a SELECT statement.
_FORBIDDEN_PATTERNS = (
    (r"\bOPENROWSET\b", "OPENROWSET"),
    (r"\bOPENQUERY\b", "OPENQUERY"),
    (r"\bOPENDATASOURCE\b", "OPENDATASOURCE"),
    (r"\bxp_[A-Z0-9_]+\b", "xp_* extended procedure"),
    (r"\bsp_[A-Z0-9_]+\b", "sp_* system procedure"),
    (r"\bQUERYTRACEON\b", "QUERYTRACEON"),
    (r"\bNEXT\s+VALUE\s+FOR\b", "NEXT VALUE FOR"),
)

_ALLOWED_FIRST_KEYWORDS = {"SELECT", "WITH"}


def _iter_keywords(statement: sqlparse.sql.Statement) -> Iterator[str]:
    """Yield SQL keywords (not identifiers/strings) from a parsed statement."""
    for token in statement.flatten():
        if token.ttype in T.Keyword:
            yield token.value.upper()


def ensure_read_only(sql: str) -> str:
    """Validate *sql* and return it without comments.

    Raises:
        UnsafeQueryError: if the query is empty, contains more than one
            statement, does not start with SELECT/WITH, or contains a
            forbidden keyword/feature.
    """
    if not isinstance(sql, str):
        raise UnsafeQueryError("Only textual SQL statements are allowed.")

    try:
        # strip_comments also removes comments embedded in the query while
        # preserving comment markers inside string literals.
        cleaned = sqlparse.format(sql, strip_comments=True).strip()
    except Exception as exc:  # pragma: no cover - defensive
        raise UnsafeQueryError(f"Unable to parse the query: {exc}") from exc

    if not cleaned:
        raise UnsafeQueryError("Empty query.")

    try:
        statements = [s for s in sqlparse.parse(cleaned) if str(s).strip()]
    except Exception as exc:  # pragma: no cover - defensive
        raise UnsafeQueryError(f"Unable to parse the query: {exc}") from exc

    if len(statements) != 1:
        raise UnsafeQueryError("Only one SQL statement per request is allowed.")

    statement = statements[0]
    first_token = statement.token_first(skip_cm=True)
    first_keyword = first_token.value.upper() if first_token is not None else ""

    if first_keyword not in _ALLOWED_FIRST_KEYWORDS:
        raise UnsafeQueryError(
            "Only read-only queries are allowed (SELECT or WITH)."
        )

    for keyword in _iter_keywords(statement):
        if keyword in _FORBIDDEN_KEYWORDS:
            raise UnsafeQueryError(f"Forbidden SQL keyword: {keyword}.")

    # Do not match feature names inside string literals.
    pattern_source = re.sub(r"'(?:''|[^'])*'", "''", cleaned)
    for pattern, label in _FORBIDDEN_PATTERNS:
        if re.search(pattern, pattern_source, re.IGNORECASE):
            raise UnsafeQueryError(f"Forbidden SQL Server feature: {label}.")

    return cleaned


class ReadOnlySQLDatabase(SQLDatabase):
    """``SQLDatabase`` that blocks every non-read-only statement."""

    def run(self, command, *args, **kwargs):
        return super().run(ensure_read_only(command), *args, **kwargs)

    def run_no_throw(self, command, *args, **kwargs):
        try:
            safe_command = ensure_read_only(command)
        except UnsafeQueryError as exc:
            # QuerySQLDataBaseTool expects a string and forwards it to the LLM
            # so the agent can correct its mistake instead of crashing.
            return f"Error: {exc}"
        return super().run_no_throw(safe_command, *args, **kwargs)
