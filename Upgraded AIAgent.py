import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from urllib.parse import quote_plus
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
 
load_dotenv()

# Leggi da environment (consigliato)
USER = os.getenv("MSSQL_USER" )
PASSWORD = os.getenv("MSSQL_PASSWORD" )
HOST = os.getenv("MSSQL_HOST" )  # hostname o IP
PORT = os.getenv("MSSQL_PORT", "1433")
DATABASE = os.getenv("MSSQL_DATABASE")
DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")  # adatta al tuo sistema

# URL SQLAlchemy usando pyodbc
connection_string = (
    "mssql+pyodbc://{user}:{pw}@{host}:{location}/{db}"
    "?driver={driver}"
).format(
    user=USER,
    pw=PASSWORD,
    host=HOST,
    location=PORT,
    db=DATABASE,
    driver=DRIVER.replace(" ", "+")
)

# Connessione al database
print("Connessione al database...")
db = SQLDatabase.from_uri(connection_string)
print("✓ Connesso al database configurato")
print("✓ Utente configurato")
print(f"Tabelle disponibili: {db.get_table_names()}\n")
engine = create_engine(connection_string, fast_executemany=True)
print("struttura delle tabelle:")
print(db.get_table_info())
print("\n"+"="*60+"\n")
# Test connessione
#with engine.connect() as conn:
#    r = conn.execute(text("SELECT * FROM DIM.LOCATIONS")).fetchone()
#    print("Test OK:", r)

# Esempio d'uso con pandas (opzionale)
# pip install pandas
#import pandas as pd
#df = pd.read_sql("SELECT * FROM DIM.ASSETS", engine)
#print(df)

# Configurazione OpenAI (o altro provider LLM)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("Aggiungi OPENAI_API_KEY al file .env")

llm = ChatOpenAI(
    model="gpt-4",
    temperature=0.5,
    openai_api_key=OPENAI_API_KEY
)




# Crea l'agente SQL
print("Creazione agente SQL...")
agent_executor = create_sql_agent(
    llm=llm,
    db=db,
    agent_type="openai-tools",
    verbose=True  # Mostra il ragionamento dell'IA
)

print("✓ Agente pronto!\n")
print("=" * 60)

# Esempi di domande che puoi fare
print("\nEsempi di domande:")
print("- Quante righe ci sono nella tabella X?")
print("- Mostrami i primi 5 record della tabella Y")
print("- Qual è la somma totale della colonna 'importo'?")
print("- Quali sono i 10 clienti con più ordini?")
print("\n" + "=" * 60)

# Modalità interattiva
print("\n🤖 Chatta con il tuo database!")
print("(Scrivi 'exit' o 'quit' per uscire)\n")

while True:
    try:
        domanda = input("Tu: ").strip()
        
        if domanda.lower() in ['exit', 'quit', 'esci']:
            print("Arrivederci! 👋")
            break
        
        if domanda.lower() == 'tabelle':
            print("\nTabelle disponibili:")
            for i, t in enumerate(tabelle, 1):
                print(f"  {i}. {t}")
            print()
            continue
        
        if domanda.lower() == 'schema':
            print("\n" + db.get_table_info() + "\n")
            continue
        
        if not domanda:
            continue
        
        print("\n🔍 Elaborazione...\n")
        risposta = agent_executor.invoke({"input": domanda})
        
        print("\n" + "=" * 60)
        print("🤖 Risposta:")
        print(risposta['output'])
        print("=" * 60 + "\n")
        
    except KeyboardInterrupt:
        print("\n\nInterrotto dall'utente. Arrivederci! 👋")
        break
    except Exception as e:
        print(f"\n❌ Errore: {e}")
        print("Prova a riformulare la domanda o chiedi 'schema' per vedere le tabelle.\n")