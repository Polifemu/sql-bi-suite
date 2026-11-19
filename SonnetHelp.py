import os
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, text, MetaData, inspect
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

# SOLUZIONE: Usa SQLAlchemy MetaData per caricare TUTTI gli schemi
from sqlalchemy import MetaData, inspect

engine = create_engine(connection_string)

# Ottieni tutti gli schemi (esclusi quelli di sistema)
inspector = inspect(engine)
all_schemas = [s for s in inspector.get_schema_names() 
               if s not in ('sys', 'INFORMATION_SCHEMA', 'guest', 'db_owner')]

print(f"Schemi trovati: {all_schemas}")

# Crea metadata che riflette TUTTI gli schemi
metadata = MetaData()
for schema in all_schemas:
    metadata.reflect(bind=engine, schema=schema, views=False)

# Ottieni lista completa delle tabelle con schema
all_tables_with_schema = []
for schema in all_schemas:
    tables = inspector.get_table_names(schema=schema)
    for table in tables:
        all_tables_with_schema.append(f"{schema}.{table}")

# Aggiungi anche tabelle dello schema di default (dbo)
default_tables = inspector.get_table_names()
all_tables_with_schema.extend(default_tables)

print(f"Tabelle totali trovate: {len(all_tables_with_schema)}")
print(f"Prime 10: {all_tables_with_schema[:]}")

#db = SQLDatabase.from_uri(
#    connection_string,
#    schema="DIM,FATTI"  # Lista schemi separati da virgola
#)

# Crea SQLDatabase con le tabelle specificate
db = SQLDatabase(
    engine=engine,
    metadata=metadata,
    include_tables=all_tables_with_schema,
    sample_rows_in_table_info=2
)

print("✓ Connesso al database configurato")
tabelle = db.get_usable_table_names()
print(f"Totale tabelle: {len(tabelle)}")
print(f"Prime 10 tabelle: {tabelle[:]}\n")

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
custom_prefix = """
Sei un esperto di database SQL Server. Hai accesso a un database SQL Server in sola lettura.

IMPORTANTE - Sintassi SQL Server:
- Usa TOP N invece di LIMIT: SELECT TOP 5 * FROM tabella
- Non usare LIMIT (sintassi MySQL/PostgreSQL)
- Nomi tabelle e colonne con spazi richiedono [Nome Tabella]
- Usa GETDATE() per la data corrente
- Usa CAST() o CONVERT() per conversioni di tipo

Procedura:
1. Esamina lo schema delle tabelle disponibili
2. Verifica i nomi esatti delle colonne
3. Scrivi query SQL Server corrette
4. Esegui la query
5. Interpreta i risultati chiaramente

Rispondi sempre in italiano all'utente.
"""

# Crea l'agente SQL con memoria usando LangGraph
print("Creazione agente SQL con memoria...")

# Crea il memory saver
memory = MemorySaver()

# Crea l'agente con il nuovo approccio
agent_executor = create_sql_agent(
    llm=llm,
    db=db,
    verbose=True,
    agent_type="openai-tools",  # Tipo agente moderno
    prefix=custom_prefix,
    max_iterations=10,
    max_execution_time=60,
    handle_parsing_errors=True,
    checkpointer=memory  # Usa checkpointer invece di memory
)

print("✓ Agente pronto!\n")
print("=" * 60)

# Test automatico
print("\n🧪 Test di connessione...")
try:
    if tabelle:
        # Usa thread_id per la memoria conversazionale
        config = {"configurable": {"thread_id": "test_session"}}
        test_result = agent_executor.invoke(
            {"input": f"Mostrami le prime 3 righe della tabella {tabelle[0]}"},
            config=config
        )
        print("\n✓ Test superato!\n")
except Exception as e:
    print(f"\n⚠️ Attenzione: {e}\n")

print("=" * 60)
print("\nEsempi di domande:")
print("- Mostrami le prime 5 righe della tabella X")
print("- Quante righe ci sono nella tabella Y?")
print("- Quali sono le colonne della tabella Z?")
print("- Conta i record dove colonna > 100")
print("\n" + "=" * 60)

# Modalità interattiva con memoria persistente
print("\n🤖 Chatta con il tuo database SQL Server (CON MEMORIA)!")
print("(Scrivi 'exit', 'quit' o 'esci' per uscire)")
print("(Scrivi 'tabelle' per la lista delle tabelle)")
print("(Scrivi 'schema' per la struttura)")
print("(Scrivi 'nuova' per iniziare una nuova sessione)\n")

# Thread ID per mantenere la conversazione
session_id = "main_session"
session_counter = 1

while True:
    try:
        domanda = input("Tu: ").strip()
        
        if domanda.lower() in ['exit', 'quit', 'esci']:
            print("Arrivederci! 👋")
            break
        
        if domanda.lower() == 'tabelle':
            print("\nTabelle disponibili:")
            for i, t in enumerate(tabelle[:20], 1):
                print(f"  {i}. {t}")
            if len(tabelle) > 20:
                print(f"  ... e altre {len(tabelle) - 20} tabelle")
            print()
            continue
        
        if domanda.lower() == 'schema':
            print("\n" + db.get_table_info() + "\n")
            continue
        
        if domanda.lower() == 'nuova':
            session_counter += 1
            session_id = f"session_{session_counter}"
            print(f"\n🆕 Nuova sessione avviata! (ID: {session_id})\n")
            continue
        
        if not domanda:
            continue
        
        print("\n🔍 Elaborazione...\n")
        
        # Configurazione con thread_id per la memoria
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
        print("\n\nInterrotto dall'utente. Arrivederci! 👋")
        break
    except Exception as e:
        print(f"\n❌ Errore: {e}")
        print("Prova a riformulare la domanda.\n")