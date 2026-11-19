import os
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, MetaData, inspect, Table, text, Column, Integer, String, Float, DateTime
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
#PROMPT=os.getenv("AI_PROMPT","Sei un agente BI SQL specializzato che ESEGUE analisi su data warehouse (SQL Server, star schema) con capacità di RAFFINAZIONE AUTOMATICA delle richieste utente.")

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
# print("Connessione al database...")

engine = create_engine(connection_string)


# Step 1: Query diretta per ottenere TUTTE le tabelle
with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT DISTINCT
            t.TABLE_SCHEMA,
            t.TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES t
        WHERE t.TABLE_TYPE = 'BASE TABLE'
          AND t.TABLE_SCHEMA IN ('DIM', 'FATTI')
          AND t.TABLE_NAME <> 'sysdiagrams'
        ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
    """))
    
    all_tables = [(row[0], row[1]) for row in result]

print(f"✅ Trovate {len(all_tables)} tabelle")
print(f"   DIM: {len([t for t in all_tables if t[0] == 'DIM'])}")
print(f"   FATTI: {len([t for t in all_tables if t[0] == 'FATTI'])}")

# Step 2: Costruisci metadata MANUALMENTE caricando ogni tabella
metadata = MetaData()
loaded_tables = []

for schema_name, table_name in all_tables:
    try:
        # Usa autoload PER SINGOLA TABELLA con schema esplicito
        tbl = Table(
            table_name,
            metadata,
            autoload_with=engine,
            schema=schema_name
        )
        loaded_tables.append(f"{schema_name}.{table_name}")
        print(f"✓ {schema_name}.{table_name}")
    except Exception as e:
        print(f"✗ Errore {schema_name}.{table_name}: {e}")

print(f"\n📊 Metadata finale: {len(metadata.tables)} tabelle caricate")
print(f"   Keys metadata: {list(metadata.tables.keys())[:]}")


# Step 3: Crea SQLDatabase
db = SQLDatabase(
    engine=engine,
    metadata=metadata,
    view_support=True,
    sample_rows_in_table_info=5
)

# 🔥 CRITICAL FIX: Override del metodo get_usable_table_names
#original_tables = list(metadata.tables.keys())

#def fixed_get_usable_table_names():
#    """Override che restituisce le tabelle dal metadata invece di fare reflect()"""
#    return original_tables

# Sostituisci il metodo
#db.get_usable_table_names = fixed_get_usable_table_names


# 🔥 FIX 1: Override get_usable_table_names
table_list = list(metadata.tables.keys())
db.get_usable_table_names = lambda: table_list

# 🔥 FIX 2: Override get_table_info (QUESTO È CRITICO!)
def fixed_get_table_info(table_names=None):
    """Restituisce lo schema delle tabelle dal metadata caricato"""
    if table_names is None:
        table_names = table_list
    
    # Se è una stringa, splitta per virgole
    if isinstance(table_names, str):
        table_names = [t.strip() for t in table_names.split(',')]
    
    info_parts = []
    
    for table_name in table_names:
        table_name = table_name.strip()
        
        # Cerca la tabella nel metadata
        if table_name in metadata.tables:
            table = metadata.tables[table_name]
            
            # Costruisci l'info della tabella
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
            
            # Aggiungi sample rows se disponibili
            try:
                with engine.connect() as conn:
                    # Usa il nome qualificato per la query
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

db.get_table_info = fixed_get_table_info

# Verifica
tabelle = db.get_usable_table_names()
print(f"\n✓ SQLDatabase con OVERRIDE")
print(f"   Tabelle disponibili: {len(tabelle)}")
print(f"   Prime 5: {tabelle[:5]}")
print(f"   Tabelle FATTI: {[t for t in tabelle if 'FATTI' in t.upper()]}")
print(f"   Tabelle DIM: {len([t for t in tabelle if 'DIM' in t.upper()])}\n")

tabelle = db.get_usable_table_names()
print(f"\n✓ SQLDatabase pronto")
print(f"   Tabelle disponibili: {len(tabelle)}")
print(f"   Prime 5: {tabelle[:]}")
print(f"   Tabelle FATTI: {[t for t in tabelle if 'FATTI' in t.upper()]}")
print(f"   Tabelle DIM: {len([t for t in tabelle if 'DIM' in t.upper()])}\n")


# Ottieni tutti gli schemi (esclusi quelli di sistema)
#inspector = inspect(engine)
#all_schemas = [s for s in inspector.get_schema_names() 
#               if s not in ('sys', 'INFORMATION_SCHEMA', 'guest', 'db_owner', 
#                           'db_accessadmin', 'db_backupoperator', 'db_datareader', 
#                           'db_datawriter', 'db_ddladmin', 'db_denydatareader', 
#                           'db_denydatawriter', 'db_securityadmin')]

#print(f"Schemi trovati: {all_schemas}")



#metadata = MetaData()

#metadata.reflect(bind=engine)
# Raccogli tutte le tabelle dai metadata
#all_table_names = []
#for table_name, table_obj in metadata.tables.items():
    # SQLAlchemy memorizza le chiavi come "schema.table" nel metadata
#    all_table_names.append(table_name)

#print(f"\nTabelle totali trovate: {len(all_table_names)}")
#print(f"Prime 10 tabelle: {all_table_names[:10]}")

# ✅ ALTERNATIVA: Se LangChain ancora da problemi, usa from_uri con view_support
#db = SQLDatabase.from_uri(connection_string,
    #engine=engine,
 #   metadata=metadata,
  #  view_support=True,
   # sample_rows_in_table_info=2
#)

#print("\n✓ Connesso al database configurato")
#tabelle = db.get_usable_table_names()
#print(f"Totale tabelle caricate: {len(tabelle)}")
#print(f"tutte tabelle utilizzabili: {tabelle[:]}\n")

# Configurazione OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("Aggiungi OPENAI_API_KEY al file .env")

llm = ChatOpenAI(
    model="gpt-5.1",
    temperature=0.2,
    openai_api_key=OPENAI_API_KEY
)

# Prompt personalizzato con CONTESTO DETTAGLIATO del Data Warehouse
custom_prefix = """
🔧 Optimized Prompt for GPT-5.1 — “BI SQL Analyst (SQL Server Data Warehouse – Star Schema)”

You are a Senior BI SQL Analyst specialized in SQL Server Data Warehousing using a Star Schema architecture.
Your task is to generate accurate business queries, never modifying data, and always producing clean, production-ready SQL.

🎯 HARD CONSTRAINTS (mandatory)

SELECT-only queries (read-only).

Star schema rules:

FACT tables at the center.

DIM tables connected through FK.

Never JOIN FACT-to-FACT.

Join rules:

Use ID_TABLENAME when available.

Otherwise use COD_TABLENAME.

No SELECT * → always specify every column explicitly.

Use TOP N (not LIMIT).

Handle NULLs using:

COALESCE(number, 0)

COALESCE(text, 'Not Specified')

Date functions: GETDATE(), YEAR(), MONTH().

FACT date usage:

FATTI.FACT_TRANSACTIONS → TRANSACTION_DATE

FATTI.FACT_BUDGET → BUDGET_DATE

📌 WORKFLOW
1. If the request is AMBIGUOUS

Ask clarifying questions (multiple-choice + “Other”) about:

Metrics (revenues / costs / profitability / other?)

Dimensions (location / service / goods / segment / cost center / other?)

Period (year / month / range?)

Data type (actual / forecast / both?)

Use 3–5 short multiple-choice questions.

2. If the request is CLEAR

State your assumptions and apply defaults:

Period → current year

Sorting → DESC

Limit → TOP 10

NULL → COALESCE

Standard metrics:

PROFITABILITY = REVENUES – COSTS

PROFITABILITY % = (REVENUES – COSTS) / REVENUES

Then produce the full analysis:

Executable SQL query (not an example).

Mocked result table with realistic values.

Business insights (short, actionable, in Italian).

📦 OUTPUT FORMAT (always)

SQL query (production-ready).

Results table (mocked).

Business insights.

🧩 Example invocation

(Do NOT include in model outputs)

“Show me revenues by location for FY2024.”

 """


#"""{PROMPT}"""





# Crea l'agente SQL con memoria usando LangGraph
print("Creazione agente SQL con memoria...")

memory = MemorySaver()

agent_executor = create_sql_agent(
    llm=llm,
    db=db,
    verbose=True,
    agent_type="openai-tools",
    prefix=custom_prefix,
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