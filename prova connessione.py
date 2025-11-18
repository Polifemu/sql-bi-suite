import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from urllib.parse import quote_plus

load_dotenv()

# Leggi le credenziali dalle variabili d'ambiente
HOST = os.getenv("MSSQL_HOST")
PORT = os.getenv("MSSQL_PORT")
DATABASE = os.getenv("MSSQL_DATABASE")
USER = os.getenv("MSSQL_USERNAME")
PASSWORD = os.getenv("MSSQL_PASSWORD")
DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")

# Verifica che tutte le variabili necessarie siano impostate
if not all([HOST, PORT, DATABASE, USER, PASSWORD, DRIVER]):
    raise ValueError(
        "Devi impostare: MSSQL_HOST, MSSQL_PORT, MSSQL_DATABASE, "
        "MSSQL_USER, MSSQL_PASSWORD"
    )

# Escape dei caratteri speciali
password_escaped = quote_plus(PASSWORD)
driver_escaped = DRIVER.replace(" ", "+")

# Costruisci la connection string
connection_string = (
    f"mssql+pyodbc://{USER}:{password_escaped}@{HOST}:{PORT}/{DATABASE}"
    f"?driver={driver_escaped}"
)

# Crea la connessione al database tramite LangChain
try:
    db = SQLDatabase.from_uri(connection_string)
    print("✓ Connessione al database riuscita!")
    
    # Mostra informazioni sul database
    print(f"\nDatabase: {DATABASE}")
    print(f"Server: {HOST}:{PORT}")
    
    # Mostra le tabelle disponibili
    print("\nTabelle disponibili:")
    tables = db.get_usable_table_names()
    for i, table in enumerate(tables, 1):
        print(f"  {i}. {table}")
    
    # Test query semplice
    print("\nTest query...")
    result = db.run("SELECT SUM(REVENUE_AMOUNT), PARTNERS.PARTNER_NAME FROM [SAMPLE_DW].[FATTI].[FACT_TRANSACTIONS] left join DIM.PARTNERS on FACT_TRANSACTIONS.PARTNER_ID=PARTNERS.PARTNER_ID GROUP BY PARTNER_NAME")
    print(f"Versione SQL Server:\n{result}")
    
except Exception as e:
    print(f"✗ Errore di connessione: {e}")
    raise