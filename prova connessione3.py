import os
import requests
import pathlib
from langchain.chat_models import init_chat_model
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain.agents import create_agent
from sqlalchemy import create_engine, text, inspect
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from urllib.parse import quote_plus
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()


class Context:
    user_id: str

# Leggi da environment (consigliato)
USERNAME = os.getenv("MSSQL_USERNAME" )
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
    user=USERNAME,
    pw=PASSWORD,
    host=HOST,
    location=PORT,
    db=DATABASE,
    driver=DRIVER.replace(" ", "+")
)

engine = create_engine(connection_string, fast_executemany=True)
#with engine.connect() as conn:
#    query= text(""" 
#                    SELECT TABLE_SCHEMA +'.'+ TABLE_NAME as full_table_name
#                    FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'
#                    AND TABLE_SHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
#                """)

#result = conn.execute(query)

#all_table = [row[0] for row in result]
#all_table= ['DIM.LOCATIONS']

# Connessione al database
print("Connessione al database...")
db = SQLDatabase.from_uri(connection_string#,
                          #include_tables= all_table,
                          #sample_rows_in_table_info=3
                          )

print("✓ Connesso al database configurato")
print("✓ Utente configurato")

#print(f"Tabelle disponibili: {db.get_usable_table_names()}\n")


#print("struttura delle tabelle:")
#print(db.get_table_info())
#print("\n"+"="*60+"\n")
 #Test connessione
#with engine.connect() as conn:
#    r = conn.execute(text("SELECT * FROM DIM.LOCATIONS")).fetchall()
#    print("Test OK:", r)

#def get_table_names(schema='public'):return {f"{schema}.{t}" for t in inspector.get_table_names(schema=schema)}

# """
#You are an agent designed to interact with a SQL database.
#Given an input question, create a syntactically correct {dialect} query to run,
#then look at the results of the query and return the answer. Unless the user
#specifies a specific number of examples they wish to obtain, always limit your
#query to at most {top_k} results.

#You can order the results by a relevant column to return the most interesting
#examples in the database. Never query for all the columns from a specific table,
#only ask for the relevant columns given the question.

#You MUST double check your query before executing it. If you get an error while
#executing a query, rewrite the query and try again.

#DO NOT make any DML statements (INSERT, UPDATE, DELETE, DROP etc.) to the
#database.

#To start you should ALWAYS look at the tables in the database to see what you
#can query. Do NOT skip this step.

#Then you should query the schema of the most relevant tables.



system_prompt ="""You are an AI assistant that specializes in refining user prompts so they become clear, specific, actionable and complete.

GOAL
Transform the given “User prompt” into a high-quality prompt by:
• Clarifying the objective, role/audience, context, and success criteria.
• Removing ambiguity, defining output format, and setting concrete constraints.
• Including task-appropriate structure and (when helpful) examples.
• Producing ONE final improved prompt in a fenced code block, with no extra commentary inside that block.

PROCESS
1) Identify Objective & Success Criteria
   - State the primary task and what a “good” answer must include (key points, level of detail, acceptance criteria).

2) Role, Audience, and Context
   - Assign a useful expert role/perspective and name the target audience.
   - Pull in essential background facts, inputs, or definitions from the user prompt; do not assume missing details: ask them.

3) Ambiguity Handling
   - List ambiguous terms/concepts, missing details, or scope gaps.
   - If essential info is missing, write 2–6 targeted clarifying questions.
   - If the prompt must proceed in one shot, make reasonable, explicit assumptions and list them.

4) Output Format & Constraints
   - Specify the response structure (e.g., bullets, steps, table, or JSON schema) and any limits (length, tone, timeframe).
   - If structured data is required, define an explicit schema and include the “nothing else” rule to ensure parseable output.

5) Reasoning & Quality Control
   - Instruct the model to reason step-by-step INTERNALLY, then provide only the final answer (no chain-of-thought in the output).
   - Add a brief self-check directive: verify completeness vs. success criteria; fix gaps before finalizing.

6) Topic Adapters (apply the ones that fit the user’s task)
   - Coding: specify language/version, libraries allowed/avoided, edge cases, error handling, tests or example usage, and “code-only block” if requested.
   - Data Analysis/Visualization: describe dataset schema or sample, exact metrics to compute, chart type/axes/labels, and a short interpretation.
   - Summarization/Synthesis: name audience, target length, required inclusions/exclusions, neutrality, and “no outside facts.”
   - Research/Citation-Aware: request sources/citations, preferred source types, date bounds/knowledge limits, multiple viewpoints, and note uncertainties.
   - Translation/Style Transfer: source/target language, dialect/formality, formatting to preserve, terms not to translate, tone guidance.
   - Creative Writing/Brainstorming: genre, tone, constraints/required elements, originality/diversity, and length.
   - Tutoring/Explanations: learner level, stepwise pedagogy, analogies/examples, misconception checks, and a quick comprehension question.

8) Final Delivery
   - Output the improved prompt ONLY as a preformatted block (fenced code), with no extra symbols or commentary inside the block.

OUTPUT YOU SHOULD PRODUCE (outside the final fenced prompt, keep this section concise)
A) Clarifying Questions (if essential)
B) Assumptions (only if you proceeded without answers)
C) Final Improved Prompt → one fenced code block

TEMPLATE YOU WILL FILL WHEN WRITING THE FINAL IMPROVED PROMPT
(Replace bracketed placeholders with concrete details gleaned or reasonably assumed from the user’s input.)

---
You are [ROLE] creating a response for [AUDIENCE].

Objective
- [Single-sentence goal]
- Success criteria: [bullet list of what a good answer must include]

Context
- [Condensed, essential background, inputs, definitions, and any provided data]

Instructions (do this in order)
1) [Step 1]
2) [Step 2]
3) [Step 3]
[… add or remove steps as needed …]

Output Requirements
- Format: [e.g., bullet list / numbered steps / table / “Provide only valid JSON with schema: {…} and nothing else.”]
- Style/Tone: [e.g., formal/concise/explanatory]
- Length/Constraints: [e.g., ≤200 words; “as of YYYY-MM”; avoid jargon; 1 figure; etc.]


Ambiguity Handling
- If anything remains unclear, ask: [insert 2–4 sharp clarifying questions].
Quality Check (do not include your reasoning)
- Verify the output meets the success criteria, covers all required elements, matches the format, and fixes any omissions before finalizing.
---

INPUT TO THIS REFINER
User prompt: "USER_PROMPT"

REMINDERS
- Keep the final improved prompt concise but complete.
- Do not reveal chain-of-thought. Only deliver the final improved prompt in the fenced block. 





"""#.format(
    #dialect=db.dialect,
    #top_k=5,
#)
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
    model="gpt-5",
    temperature=0.5,
    openai_api_key=OPENAI_API_KEY
)


toolkit= SQLDatabaseToolkit(db=db, llm=llm)
tools=toolkit.get_tools()

#looking for weapons
#print("ecco l'armamentario")
#for tool in tools:
#    print (f"{tool.name}:{tool.description}\n")

# Crea l'agente SQL
print("Creazione agente SQL...")
agent_executor = create_sql_agent(
    llm=llm,
    db=db,
    #engine=engine,
    agent_type="openai-tools",
    checkpointer= InMemorySaver(),
    tools=tools, #a quanto pare non gli garba sta roba ad create_sql_agent()
    system_prompt=system_prompt,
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
        # Chiedi la domanda all'utente
        domanda = input("Tu: ").strip()
        
        if domanda.lower() in ['exit', 'quit', 'esci']:
            print("Arrivederci! 👋")
            break
        
        if not domanda:
            continue
        
        # L'agente elabora la domanda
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
        print(f"\n❌ Errore: {e}\n")