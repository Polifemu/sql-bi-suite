import logging
from sqlalchemy import create_engine, MetaData, Table, text
from langchain_community.utilities import SQLDatabase
from urllib.parse import quote_plus
from src.config import get_settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self):
        self.settings = get_settings()
        self.engine = None
        self.metadata = None
        self.db = None
        self.table_list = []

    def get_connection_string(self):
        try:
            password_escaped = quote_plus(self.settings.MSSQL_PASSWORD)
            driver_escaped = self.settings.MSSQL_DRIVER.replace(" ", "+")
            
            return (
                f"mssql+pyodbc://{self.settings.MSSQL_USERNAME}:{password_escaped}"
                f"@{self.settings.MSSQL_HOST}:{self.settings.MSSQL_PORT}"
                f"/{self.settings.MSSQL_DATABASE}?driver={driver_escaped}"
            )
        except Exception as e:
            logger.error(f"Error building connection string: {e}")
            raise

    def init_database(self):
        """
        Inizializza la connessione al database.
        """
        logger.info("Initializing database connection...")
        try:
            connection_string = self.get_connection_string()
            self.engine = create_engine(connection_string)
            
            # Caricamento tabelle
            with self.engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT DISTINCT
                        t.TABLE_SCHEMA,
                        t.TABLE_NAME,
                        t.TABLE_TYPE
                    FROM INFORMATION_SCHEMA.TABLES t
                    WHERE t.TABLE_TYPE IN ('BASE TABLE', 'VIEW')
                      AND t.TABLE_SCHEMA IN ('DIM', 'FATTI')
                      AND t.TABLE_NAME <> 'sysdiagrams'
                    ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
                """))
                all_tables = [(row[0], row[1]) for row in result]
            
            self.metadata = MetaData()
            loaded_tables = []
            
            for schema_name, table_name in all_tables:
                try:
                    Table(table_name, self.metadata, autoload_with=self.engine, schema=schema_name)
                    loaded_tables.append(f"{schema_name}.{table_name}")
                except Exception as e:
                    logger.warning(f"Could not load {schema_name}.{table_name}: {e}")
            
            self.db = SQLDatabase(
                engine=self.engine,
                metadata=self.metadata,
                view_support=True,
                sample_rows_in_table_info=5
            )
            
            # Override methods
            self.table_list = list(self.metadata.tables.keys())
            self.db.get_usable_table_names = lambda: self.table_list
            self.db.get_table_info = self._fixed_get_table_info
            
            logger.info(f"Database initialized successfully. Loaded {len(self.table_list)} tables.")
            return self.db, self.table_list, self.engine
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise e

    def _fixed_get_table_info(self, table_names=None):
        if table_names is None:
            table_names = self.table_list
        
        if isinstance(table_names, str):
            table_names = [t.strip() for t in table_names.split(',')]
        
        info_parts = []
        
        for table_name in table_names:
            table_name = table_name.strip()
            
            if table_name in self.metadata.tables:
                table = self.metadata.tables[table_name]
                create_table = f"\nCREATE TABLE {table_name} (\n"
                
                columns = []
                for column in table.columns:
                    col_info = f"  {column.name} {column.type}"
                    if not column.nullable:
                        col_info += " NOT NULL"
                    if column.primary_key:
                        col_info += " PRIMARY KEY"
                    columns.append(col_info)
                
                create_table += ",\n".join(columns)
                create_table += "\n)"
                
                try:
                    with self.engine.connect() as conn:
                        sample_query = text(f"SELECT TOP 5 * FROM {table_name}")
                        result = conn.execute(sample_query)
                        rows = result.fetchall()
                        
                        if rows:
                            create_table += f"\n\n/*\n{len(rows)} rows from {table_name} table:\n"
                            for row in rows:
                                create_table += str(tuple(row)) + "\n"
                            create_table += "*/"
                except Exception as e:
                    create_table += f"\n/* Could not fetch sample rows: {e} */"
                
                info_parts.append(create_table)
            else:
                info_parts.append(f"/* Table {table_name} not found in metadata */")
        
        return "\n\n".join(info_parts)
