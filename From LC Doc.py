import os
import requests
import pathlib
from langchain.chat_models import init_chat_model
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain.agents import create_agent
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from urllib.parse import quote_plus
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver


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
print(f"Tabelle disponibili: {db.get_usable_table_names()}\n")
engine = create_engine(connection_string, fast_executemany=True)
print("struttura delle tabelle:")
print(db.get_table_info())
print("\n"+"="*60+"\n")

 #Test connessione
#with engine.connect() as conn:
 #   r = conn.execute(text("SELECT * FROM DIM.LOCATIONS")).fetchone()
 #   print("Test OK:", r)

 # Configurazione OpenAI (o altro provider LLM)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("Aggiungi OPENAI_API_KEY al file .env")

os.environ["OPENAI_API_KEY"]=OPENAI_API_KEY

model=init_chat_model("gpt-4.1")


toolkit= SQLDatabaseToolkit(db=db, llm=model)
tools=toolkit.get_tools()

#looking for weapons
print("ecco l'armamentario")
for tool in tools:
    print (f"{tool.name}:{tool.description}\n")


system_prompt = """
You are an agent designed to interact with a SQL database.
Given an input question, create a syntactically correct {dialect} query to run,
then look at the results of the query and return the answer. Unless the user
specifies a specific number of examples they wish to obtain, always limit your
query to at most {top_k} results.

You can order the results by a relevant column to return the most interesting
examples in the database. Never query for all the columns from a specific table,
only ask for the relevant columns given the question.

You MUST double check your query before executing it. If you get an error while
executing a query, rewrite the query and try again.

DO NOT make any DML statements (INSERT, UPDATE, DELETE, DROP etc.) to the
database.

To start you should ALWAYS look at the tables in the database to see what you
can query. Do NOT skip this step.

Then you should query the schema of the most relevant tables.
""".format(
    dialect=db.dialect,
    top_k=5,
)

agent_executor=create_agent(model,tools,system_prompt=system_prompt,)



while True:
    try:
        # Chiedi la domanda all'utente
        domanda = input("Tu: ").strip()
        
        if domanda.lower() in ['exit', 'quit', 'esci']:
            print("Arrivederci! 👋")
            break
        
        if not domanda:
            continue
        
        # L'agente elabora la domanda
        print("\n🔍 Elaborazione...\n")
        risposta = agent_executor.invoke({"input": domanda},{"recursion_limit":100})
        
        print("\n" + "=" * 60)
        print("🤖 Risposta:")
        print(risposta['output'])
        print("=" * 60 + "\n")
        
    except KeyboardInterrupt:
        print("\n\nInterrotto dall'utente. Arrivederci! 👋")
        break
    except Exception as e:
        print(f"\n❌ Errore: {e}\n")