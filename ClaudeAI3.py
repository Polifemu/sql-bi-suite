import os
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, MetaData, inspect, Table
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

# Ottieni tutti gli schemi (esclusi quelli di sistema)
inspector = inspect(engine)
all_schemas = [s for s in inspector.get_schema_names() 
               if s not in ('sys', 'INFORMATION_SCHEMA', 'guest', 'db_owner', 
                           'db_accessadmin', 'db_backupoperator', 'db_datareader', 
                           'db_datawriter', 'db_ddladmin', 'db_denydatareader', 
                           'db_denydatawriter', 'db_securityadmin')]

print(f"Schemi trovati: {all_schemas}")

# ✅ SOLUZIONE: Specifica solo gli schemi che vuoi usare (evita duplicati)
# Usa solo DIM e FATTI, ignora TMP e dbo
target_schemas = ['DIM', 'FATTI']

metadata = MetaData()

# Rifletti solo gli schemi target
for schema in target_schemas:
    try:
        metadata.reflect(bind=engine, schema=schema, views=False)
        print(f"✓ Schema {schema} caricato")
    except Exception as e:
        print(f"⚠️ Errore nel riflettere schema {schema}: {e}")

# Raccogli tutte le tabelle dai metadata
all_table_names = []
for table_name, table_obj in metadata.tables.items():
    # SQLAlchemy memorizza le chiavi come "schema.table" nel metadata
    all_table_names.append(table_name)

print(f"\nTabelle totali trovate: {len(all_table_names)}")
print(f"Prime 10 tabelle: {all_table_names[:10]}")

# ✅ SOLUZIONE DEFINITIVA: Passa esplicitamente i nomi delle tabelle che hai già trovato
# Estrai solo i nomi delle tabelle (senza schema) dal metadata
table_names_for_langchain = []
for full_name in all_table_names:
    # full_name è tipo "DIM.AGENTS"
    if '.' in full_name:
        schema, table = full_name.split('.', 1)
        # LangChain vuole schema e nome separati
        table_names_for_langchain.append(full_name)

print(f"Tabelle da passare a LangChain: {table_names_for_langchain[:5]}...")

db = SQLDatabase(
    engine=engine,
    metadata=metadata,
    include_tables=table_names_for_langchain,  # ✅ Lista esplicita!
    view_support=True,
    sample_rows_in_table_info=2
)

print("\n✓ Connesso al database configurato")
tabelle = db.get_usable_table_names()
print(f"Totale tabelle caricate: {len(tabelle)}")
print(f"Prime 10 tabelle utilizzabili: {tabelle[:10]}\n")

# Configurazione OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("Aggiungi OPENAI_API_KEY al file .env")

llm = ChatOpenAI(
    model="gpt-4",
    temperature=0.7,
    openai_api_key=OPENAI_API_KEY
)

# Prompt personalizzato con info sugli schemi
custom_prefix = f"""
Sei un esperto di database SQL Server. Hai accesso a un database SQL Server in sola lettura.

SCHEMI DISPONIBILI: {', '.join(target_schemas)}

IMPORTANTE - Sintassi SQL Server:
- Usa TOP N invece di LIMIT: SELECT TOP 5 * FROM tabella
- Le tabelle sono negli schemi DIM e FATTI
- Per riferire una tabella usa sempre: [SCHEMA].[TABELLA]
  Esempi: 
    • SELECT TOP 10 * FROM [DIM].[CUSTOMERS]
    • SELECT COUNT(*) FROM [FATTI].[FACT_TRANSACTIONS]
    • SELECT * FROM [DIM].[AGENTS] WHERE ...
- Nomi con spazi richiedono parentesi quadre: [Nome Tabella]
- Usa GETDATE() per la data corrente
- Usa CAST() o CONVERT() per conversioni di tipo

STRUTTURA DATABASE:
- Schema DIM: contiene le dimensioni (CUSTOMERS, AGENTS, SUPPLIERS, ASSETS, LOCATIONS, ecc.)
- Schema FATTI: contiene le tabelle dei fatti (FACT_TRANSACTIONS, FACT_BUDGET)

Procedura:
1. Esamina lo schema delle tabelle disponibili con sql_db_list_tables
2. Verifica la struttura con sql_db_schema
3. Scrivi query SQL Server corrette usando [SCHEMA].[TABELLA]
4. Esegui la query
5. Interpreta i risultati chiaramente

Rispondi sempre in italiano all'utente.
"""

# Crea l'agente SQL con memoria usando LangGraph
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
    if tabelle:
        config = {"configurable": {"thread_id": "test_session"}}
        # Prova con CUSTOMERS se esiste
        test_query = "Quali tabelle sono disponibili nel database?"
        test_result = agent_executor.invoke(
            {"input": test_query},
            config=config
        )
        print("\n✓ Test superato!\n")
except Exception as e:
    print(f"\n⚠️ Attenzione: {e}\n")

print("=" * 60)
print("\nEsempi di domande:")
print("- Quali tabelle ci sono nel database?")
print("- Mostrami le prime 5 righe di DIM.CUSTOMERS")
print("- Quante righe ci sono in FATTI.FACT_TRANSACTIONS?")
print("- Quali colonne ha la tabella DIM.AGENTS?")
print("- Conta quanti clienti ci sono")
print("\n" + "=" * 60)

# Modalità interattiva con memoria persistente
print("\n🤖 Chatta con il tuo database SQL Server (CON MEMORIA)!")
print("(Scrivi 'exit', 'quit' o 'esci' per uscire)")
print("(Scrivi 'tabelle' per la lista delle tabelle)")
print("(Scrivi 'schema NOME_TABELLA' per vedere la struttura)")
print("(Scrivi 'nuova' per iniziare una nuova sessione)\n")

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
            dim_tables = [t for t in tabelle if t.startswith('DIM.') or '.DIM.' in t or (not '.' in t and t.upper() in [x.split('.')[-1] for x in tabelle if 'DIM' in x])]
            fatti_tables = [t for t in tabelle if t.startswith('FATTI.') or '.FATTI.' in t]
            
            if dim_tables or any('DIM' in t.upper() for t in tabelle):
                print("\n  📁 Schema DIM (Dimensioni):")
                for t in [x for x in tabelle if 'DIM' in x.upper()][:15]:
                    print(f"     • {t}")
            
            if fatti_tables or any('FATTI' in t.upper() for t in tabelle):
                print("\n  📁 Schema FATTI:")
                for t in [x for x in tabelle if 'FATTI' in x.upper()]:
                    print(f"     • {t}")
            
            print(f"\n  Totale: {len(tabelle)} tabelle\n")
            continue
        
        if domanda.lower().startswith('schema '):
            table_name = domanda[7:].strip()
            try:
                print(f"\n🔍 Struttura di {table_name}:")
                print(db.get_table_info_no_throw([table_name]))
            except Exception as e:
                print(f"Errore: {e}")
                print("Prova con: schema [SCHEMA].[TABELLA] (es: schema DIM.CUSTOMERS)")
            print()
            continue
        
        if domanda.lower() == 'nuova':
            session_counter += 1
            session_id = f"session_{session_counter}"
            print(f"\n🆕 Nuova sessione avviata! (ID: {session_id})\n")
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
        print("\n\nInterrotto dall'utente. Arrivederci! 👋")
        break
    except Exception as e:
        print(f"\n❌ Errore: {e}")
        print("Prova a riformulare la domanda.\n")