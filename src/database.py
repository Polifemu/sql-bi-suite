"""SQL Server connection and schema discovery."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from langchain_community.utilities import SQLDatabase
from sqlalchemy import MetaData, Table, create_engine, text
from sqlalchemy.engine import URL

from src.config import Settings, get_settings
from src.sql_guard import ReadOnlySQLDatabase

logger = logging.getLogger(__name__)


def _quote_identifier(name: str) -> str:
    """Quote a SQL Server identifier (schema/table/column)."""
    return "[" + name.replace("]", "]]") + "]"


class DatabaseManager:
    """Owns the SQLAlchemy engine and the LangChain SQLDatabase wrapper."""

    # Only these schemas are exposed to the agent.
    SCHEMAS = ("DIM", "FATTI")

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.engine = None
        self.metadata: MetaData | None = None
        self.db: SQLDatabase | None = None
        self.table_list: list[str] = []

    def get_connection_url(self) -> URL:
        """Build a URL object (SQLAlchemy escapes user/password safely)."""
        return URL.create(
            "mssql+pyodbc",
            username=self.settings.MSSQL_USERNAME,
            password=self.settings.MSSQL_PASSWORD,
            host=self.settings.MSSQL_HOST,
            location=int(self.settings.MSSQL_PORT),
            database=self.settings.MSSQL_DATABASE,
            query={"driver": self.settings.MSSQL_DRIVER},
        )

    def init_database(self):
        """Connect, reflect the DIM/FATTI schemas and build the SQLDatabase."""
        logger.info("Initializing database connection...")
        connection_url = self.get_connection_url()
        self.engine = create_engine(
            connection_url,
            pool_pre_ping=True,
            pool_recycle=3600,
            connect_args={"timeout": self.settings.MSSQL_CONNECT_TIMEOUT},
        )

        placeholders = ", ".join(f"'{schema}'" for schema in self.SCHEMAS)
        query = text(
            f"""
            SELECT DISTINCT
                t.TABLE_SCHEMA,
                t.TABLE_NAME
            FROM INFORMATION_SCHEMA.TABLES t
            WHERE t.TABLE_TYPE IN ('BASE TABLE', 'VIEW')
              AND t.TABLE_SCHEMA IN ({placeholders})
              AND t.TABLE_NAME <> 'sysdiagrams'
            ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
            """
        )

        with self.engine.connect() as conn:
            all_tables = [(row[0], row[1]) for row in conn.execute(query)]

        self.metadata = MetaData()
        for schema_name, table_name in all_tables:
            try:
                Table(
                    table_name,
                    self.metadata,
                    autoload_with=self.engine,
                    schema=schema_name,
                )
            except Exception as exc:  # noqa: BLE001 - one broken view must not stop startup
                logger.warning("Could not load %s.%s: %s", schema_name, table_name, exc)

        self.db = ReadOnlySQLDatabase(
            engine=self.engine,
            metadata=self.metadata,
            view_support=True,
            sample_rows_in_table_info=self.settings.SAMPLE_ROWS,
        )

        self.table_list = list(self.metadata.tables.keys())
        # The agent should see exactly the reflected tables/views.
        self.db.get_usable_table_names = lambda: self.table_list
        self.db.get_table_info = self._fixed_get_table_info

        logger.info("Database initialized. Loaded %d tables.", len(self.table_list))
        return self.db, self.table_list, self.engine

    def _resolve_table(self, table_name: str) -> Table | None:
        """Resolve ``schema.table``, ``table`` or a case variant to a Table."""
        if self.metadata is None:
            return None

        cleaned = table_name.strip().strip("[]").replace("]]", "]")
        if cleaned in self.metadata.tables:
            return self.metadata.tables[cleaned]

        lowered = cleaned.lower()
        for key, table in self.metadata.tables.items():
            if key.lower() == lowered:
                return table

        # ``sql_db_schema`` sometimes receives just the table name.
        if "." not in cleaned:
            matches = [
                table
                for key, table in self.metadata.tables.items()
                if key.rsplit(".", 1)[-1].lower() == lowered
            ]
            if len(matches) == 1:
                return matches[0]

        return None

    def _fixed_get_table_info(self, table_names: str | Iterable[str] | None = None) -> str:
        """Return DDL + sample rows for the requested tables.

        Overrides LangChain's implementation so sample queries use explicit
        column names and correctly quoted identifiers.
        """
        if table_names is None:
            table_names = self.table_list
        if isinstance(table_names, str):
            table_names = [name.strip() for name in table_names.split(",") if name.strip()]

        info_parts: list[str] = []
        for requested_name in table_names:
            table = self._resolve_table(str(requested_name))
            if table is None:
                info_parts.append(f"/* Table {requested_name} not found */")
                continue

            key = f"{table.schema}.{table.name}" if table.schema else table.name
            create_table = f"\nCREATE TABLE {key} (\n"
            columns = []
            for column in table.columns:
                column_info = f"  {column.name} {column.type}"
                if not column.nullable:
                    column_info += " NOT NULL"
                if column.primary_key:
                    column_info += " PRIMARY KEY"
                columns.append(column_info)
            create_table += ",\n".join(columns) + "\n)"

            if self.settings.SAMPLE_ROWS > 0 and table.columns:
                qualified = ".".join(
                    _quote_identifier(part)
                    for part in (table.schema, table.name)
                    if part
                )
                column_list = ", ".join(
                    _quote_identifier(column.name) for column in table.columns
                )
                sample_sql = (
                    f"SELECT TOP {self.settings.SAMPLE_ROWS} {column_list} "
                    f"FROM {qualified}"
                )
                try:
                    # Identifiers come from reflected metadata and are quoted;
                    # sample data is internal and never user-provided.
                    with self.engine.connect() as conn:
                        rows = conn.execute(text(sample_sql)).fetchall()
                    if rows:
                        create_table += (
                            f"\n\n/*\n{len(rows)} rows from {key} table:\n"
                        )
                        for row in rows:
                            create_table += f"{tuple(row)}\n"
                        create_table += "*/"
                except Exception as exc:  # noqa: BLE001 - samples are optional
                    create_table += f"\n/* Could not fetch sample rows: {exc} */"

            info_parts.append(create_table)

        return "\n\n".join(info_parts)

    def close(self) -> None:
        """Dispose of the connection pool."""
        if self.engine is not None:
            self.engine.dispose()
