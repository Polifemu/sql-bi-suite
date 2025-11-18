import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from urllib.parse import quote_plus
from pydantic.v1.fields import FieldInfo as FieldInfoV1

load_dotenv()
# Config da environment (imposta prima MSSQL_USER, MSSQL_PASSWORD, MSSQL_HOST, MSSQL_DATABASE, MSSQL_PORT, MSSQL_DRIVER)
USER = os.getenv("MSSQL_USER")
PASSWORD = os.getenv("MSSQL_PASSWORD")
HOST = os.getenv("MSSQL_HOST")
PORT = os.getenv("MSSQL_PORT", "1433")
DATABASE = os.getenv("MSSQL_DATABASE")
DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")  # o "ODBC Driver 17 for SQL Server"

driver_escaped = DRIVER.replace(" ", "+")

# Costruzione della connection string per autenticazione SQL
connection_string = (
    f"mssql+pyodbc://{USER}:{PASSWORD}@{HOST}:{PORT}/{DATABASE}"
    f"?driver={driver_escaped}"
)

# Se il server richiede crittografia/parametri aggiuntivi (Azure ecc.), aggiungi:
# connection_string += "&Encrypt=yes&TrustServerCertificate=no"

engine = create_engine(connection_string, fast_executemany=True)

# Test connessione
with engine.connect() as conn:
    r = conn.execute(text("SELECT * FROM DIM.ASSETS")).fetchone()
    print("Test OK:", r)