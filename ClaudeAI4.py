import os
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus

# Carica le variabili d'ambiente
load_dotenv()

# Configurazione database
HOST = os.getenv("MSSQL_HOST")
PORT = os.getenv("MSSQL_PORT")
DATABASE = os.getenv("MSSQL_DATABASE")
USERNAME = os.getenv("MSSQL_USERNAME")
PASSWORD = os.getenv("MSSQL_PASSWORD")
DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")

if not all([HOST, PORT, DATABASE, USERNAME, PASSWORD]):
    raise ValueError("Imposta tutte le variabili MSSQL nel file .env")

# Costruisci connection string
password_escaped = quote_plus(PASSWORD)
driver_escaped = DRIVER.replace(" ", "+")
connection_string = (
    f"mssql+pyodbc://{USERNAME}:{password_escaped}@{HOST}:{PORT}/{DATABASE}"
    f"?driver={driver_escaped}"
)

# Connessione al database
print("Connessione al database...")
engine = create_engine(connection_string)

# Test connessione e conta tabelle
with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT 
            SCHEMA_NAME(schema_id) as schema_name,
            name as table_name
        FROM sys.tables 
        WHERE SCHEMA_NAME(schema_id) IN ('DIM', 'FATTI')
        ORDER BY schema_name, name
    """))
    
    all_tables = []
    for row in result:
        schema = row[0]
        table = row[1]
        all_tables.append(f"{schema}.{table}")
    
    print(f"✓ Trovate {len(all_tables)} tabelle negli schemi DIM e FATTI")
    print(f"Prime 10: {all_tables[:10]}")

# ✅ SOLUZIONE DEFINITIVA: Usa schema parameter in from_uri
# Questo forza LangChain a cercare in quegli schemi specifici
db = SQLDatabase.from_uri(
    connection_string,
    schema="DIM",  # Schema principale
    include_tables=all_tables,  # Lista completa con schema.table
    sample_rows_in_table_info=2
)

print("\n✓ Connesso al database configurato")
tabelle = db.get_usable_table_names()
print(f"Totale tabelle caricate in LangChain: {len(tabelle)}")
print(f"Prime 10 tabelle: {tabelle[:10]}\n")

# Se ancora non funziona, ultima spiaggia: non usare include_tables
if len(tabelle) == 0:
    print("⚠️ Tentativo alternativo senza include_tables...")
    db = SQLDatabase.from_uri(
        connection_string,
        schema="DIM",
        sample_rows_in_table_info=2
    )
    tabelle = db.get_usable_table_names()
    print(f"Tabelle trovate: {len(tabelle)}")

# Configurazione OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("Aggiungi OPENAI_API_KEY al file .env")

llm = ChatOpenAI(
    model="gpt-4",
    temperature=0.7,
    openai_api_key=OPENAI_API_KEY
)

# Prompt personalizzato
custom_prefix = f"""
Sei un esperto di database SQL Server. Hai accesso a un database SQL Server in sola lettura.

SCHEMI DISPONIBILI: DIM, FATTI

IMPORTANTE - Sintassi SQL Server:
- Usa TOP N invece di LIMIT: SELECT TOP 5 * FROM tabella
- Le tabelle sono negli schemi DIM e FATTI
- Per riferire una tabella puoi usare:
  • [SCHEMA].[TABELLA] (raccomandato): SELECT * FROM [DIM].[CUSTOMERS]
  • Oppure solo [TABELLA] se il contesto è chiaro
- Usa GETDATE() per la data corrente
- Usa CAST() o CONVERT() per conversioni di tipo

STRUTTURA DATABASE:
- Schema DIM: dimensioni (CUSTOMERS, AGENTS, SUPPLIERS, ASSETS, LOCATIONS, CALENDAR, ecc.)
- Schema FATTI: tabelle dei fatti (FACT_TRANSACTIONS, FACT_BUDGET)

Esempio di tabelle disponibili:
{chr(10).join(f"  • {t}" for t in all_tables[:15])}
... e altre ancora

Procedura:
1. Usa sql_db_list_tables per vedere le tabelle disponibili
2. Usa sql_db_schema per verificare la struttura delle tabelle
3. Scrivi query SQL Server corrette
4. Esegui con sql_db_query
5. Interpreta i risultati

Rispondi sempre in italiano all'utente.
"""

# Crea l'agente SQL con memoria
print("Creazione agente SQL con memoria...")

memory = MemorySaver()

agent_executor = create_sql_agent(
    llm=llm,
    db=db,
    verbose=True,
    agent_type="openai-tools",
    prefix=custom_prefix,
    max_iterations=10,
    max_execution_time=60,
    handle_parsing_errors=True,
    checkpointer=memory
)

print("✓ Agente pronto!\n")
print("=" * 60)

# Test automatico
print("\n🧪 Test di connessione...")
try:
    config = {"configurable": {"thread_id": "test_session"}}
    test_result = agent_executor.invoke(
        {"input": "Quante tabelle ci sono disponibili? Elencane alcune."},
        config=config
    )
    print("\n✓ Test superato!\n")
except Exception as e:
    print(f"\n⚠️ Attenzione: {e}\n")

print("=" * 60)
print("\nEsempi di domande:")
print("- Quali tabelle ci sono?")
print("- Mostrami le prime 5 righe di CUSTOMERS")
print("- Quante righe in FACT_TRANSACTIONS?")
print("- Quali colonne ha la tabella AGENTS?")
print("- Conta i clienti per regione")
print("\n" + "=" * 60)

# Modalità interattiva
print("\n🤖 Chatta con il tuo database SQL Server!")
print("(Scrivi 'exit', 'quit' o 'esci' per uscire)")
print("(Scrivi 'tabelle' per la lista completa)")
print("(Scrivi 'nuova' per nuova sessione)\n")

session_id = "main_session"
session_counter = 1

while True:
    try:
        domanda = input("Tu: ").strip()
        
        if domanda.lower() in ['exit', 'quit', 'esci']:
            print("Arrivederci! 👋")
            break
        
        if domanda.lower() == 'tabelle':
            print("\n📊 Tabelle disponibili:")
            dim_tables = [t for t in all_tables if t.startswith('DIM.')]
            fatti_tables = [t for t in all_tables if t.startswith('FATTI.')]
            
            print("\n  📁 Schema DIM:")
            for t in dim_tables:
                print(f"     • {t}")
            
            print("\n  📁 Schema FATTI:")
            for t in fatti_tables:
                print(f"     • {t}")
            
            print(f"\n  Totale: {len(all_tables)} tabelle\n")
            continue
        
        if domanda.lower() == 'nuova':
            session_counter += 1
            session_id = f"session_{session_counter}"
            print(f"\n🆕 Nuova sessione! (ID: {session_id})\n")
            continue
        
        if not domanda:
            continue
        
        print("\n🔍 Elaborazione...\n")
        
        config = {"configurable": {"thread_id": session_id}}
        
        risposta = agent_executor.invoke(
            {"input": domanda},
            config=config
        )
        
        print("\n" + "=" * 60)
        print("🤖 Risposta:")
        print(risposta['output'])
        print("=" * 60 + "\n")
        
    except KeyboardInterrupt:
        print("\n\nInterrotto. Arrivederci! 👋")
        break
    except Exception as e:
        print(f"\n❌ Errore: {e}")
        print("Prova a riformulare.\n")