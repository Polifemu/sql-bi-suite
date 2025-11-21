import os
import streamlit as st
from sqlalchemy import create_engine, MetaData, Table, text
from langchain_community.utilities import SQLDatabase
from urllib.parse import quote_plus
from dotenv import load_dotenv

class DatabaseManager:
    def __init__(self):
        load_dotenv()
        self.engine = None
        self.metadata = None
        self.db = None
        self.table_list = []

    def get_connection_string(self):
        HOST = os.getenv("MSSQL_HOST")
        PORT = os.getenv("MSSQL_PORT")
        DATABASE = os.getenv("MSSQL_DATABASE")
        USERNAME = os.getenv("MSSQL_USERNAME")
        PASSWORD = os.getenv("MSSQL_PASSWORD")
        DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")
        
        if not all([HOST, PORT, DATABASE, USERNAME, PASSWORD]):
            raise ValueError("Configurazione database mancante! Controlla il file .env")
            
        password_escaped = quote_plus(PASSWORD)
        driver_escaped = DRIVER.replace(" ", "+")
        
        return f"mssql+pyodbc://{USERNAME}:{password_escaped}@{HOST}:{PORT}/{DATABASE}?driver={driver_escaped}"

    def init_database(self):
        """
        Inizializza la connessione al database.
        """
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
                    print(f"Warning: Could not load {schema_name}.{table_name}: {e}")
            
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
            
            return self.db, self.table_list, self.engine
            
        except Exception as e:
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
