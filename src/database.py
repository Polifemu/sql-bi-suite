import logging
from sqlalchemy import MetaData, Table, create_engine, text
from sqlalchemy.engine import URL

from src.config import get_settings
from src.utils.few_shot_retriever import FewShotRetriever
from src.utils.metadata_cache import MetadataCache
from src.utils.metadata_optimizer import MetadataOptimizer
from src.utils.schema_retriever import SchemaRetriever
from src.utils.sql_guard import ReadOnlySQLDatabase
from src.utils.value_retriever import ValueRetriever

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _quote_identifier(name: str) -> str:
    """Quote a SQL Server identifier (schema/table/column)."""
    return "[" + name.replace("]", "]]") + "]"


class DatabaseManager:
    def __init__(self):
        self.settings = get_settings()
        self.engine = None
        self.metadata = None
        self.db = None
        self.table_list = []
        self.metadata_cache = None
        self.schema_retriever = None
        self.value_retriever = None
        self.few_shot_retriever = None
        self._use_rag = self.settings.RAG_ENABLED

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
        """Inizializza la connessione al database."""
        logger.info("Initializing database connection...")
        try:
            self.engine = create_engine(
                self.get_connection_url(),
                pool_pre_ping=True,
                pool_recycle=3600,
                connect_args={"timeout": 10},
            )

            # Caricamento tabelle
            with self.engine.connect() as conn:
                result = conn.execute(
                    text(
                        """
                        SELECT DISTINCT
                            t.TABLE_SCHEMA,
                            t.TABLE_NAME,
                            t.TABLE_TYPE
                        FROM INFORMATION_SCHEMA.TABLES t
                        WHERE t.TABLE_TYPE IN ('BASE TABLE', 'VIEW')
                          AND t.TABLE_NAME <> 'sysdiagrams'
                        ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
                        """
                    )
                )
                all_tables = [(row[0], row[1]) for row in result]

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
                sample_rows_in_table_info=5,
            )

            # Override methods
            self.table_list = list(self.metadata.tables.keys())
            self.db.get_usable_table_names = lambda: self.table_list
            self.db.get_table_info = self._fixed_get_table_info

            # Initialize metadata cache
            if self.settings.METADATA_CACHE_ENABLED:
                logger.info("Initializing metadata cache...")
                self.metadata_cache = MetadataCache(self.engine)
                self.metadata_cache.initialize()

            # Initialize RAG schema retriever
            if self.settings.RAG_ENABLED and self.metadata_cache:
                logger.info("Initializing RAG schema retriever...")
                self.schema_retriever = SchemaRetriever(self.metadata_cache)

                logger.info("Initializing Value RAG...")
                self.value_retriever = ValueRetriever(self.engine)

                logger.info("Initializing Few-Shot RAG...")
                self.few_shot_retriever = FewShotRetriever()

            logger.info(
                "Database initialized successfully. Loaded %d tables.",
                len(self.table_list),
            )
            return self.db, self.table_list, self.engine

        except Exception as exc:
            logger.error("Failed to initialize database: %s", exc)
            raise

    def generate_metadata_optimization_queries(self) -> str:
        """Genera le query SQL per creare Extended Properties."""
        if not self.engine:
            raise RuntimeError(
                "Database engine not initialized. Call init_database() first."
            )

        logger.info("Generating metadata optimization queries...")
        optimizer = MetadataOptimizer(self.engine)
        optimizer.inspect_database()
        queries = optimizer.generate_optimization_queries()
        logger.info("Metadata optimization queries generated successfully.")
        return queries

    def _resolve_table(self, table_name: str) -> Table | None:
        """Resolve schema.table, table or a case variant to a Table."""
        if self.metadata is None:
            return None

        cleaned = table_name.strip().strip("[]").replace("]]", "]")
        if cleaned in self.metadata.tables:
            return self.metadata.tables[cleaned]

        lowered = cleaned.lower()
        for key, table in self.metadata.tables.items():
            if key.lower() == lowered:
                return table

        if "." not in cleaned:
            matches = [
                table
                for key, table in self.metadata.tables.items()
                if key.rsplit(".", 1)[-1].lower() == lowered
            ]
            if len(matches) == 1:
                return matches[0]

        return None

    def _fixed_get_table_info(self, table_names=None, user_query: str = None):
        """Ottiene info delle tabelle, con RAG opzionale."""
        # Se RAG abilitato e abbiamo una query, usa il retriever
        if self._use_rag and user_query and self.schema_retriever:
            logger.info("Using RAG to retrieve relevant tables")
            relevant_tables = self.schema_retriever.retrieve_relevant_tables(user_query)
            return self.schema_retriever.get_table_info_for_rag(relevant_tables)

        if table_names is None:
            table_names = self.table_list
        if isinstance(table_names, str):
            table_names = [name.strip() for name in table_names.split(",") if name.strip()]

        info_parts = []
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

            if table.columns:
                qualified = ".".join(
                    _quote_identifier(part)
                    for part in (table.schema, table.name)
                    if part
                )
                column_list = ", ".join(
                    _quote_identifier(column.name) for column in table.columns
                )
                sample_sql = f"SELECT TOP 5 {column_list} FROM {qualified}"
                try:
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
        if self.engine is not None:
            self.engine.dispose()
