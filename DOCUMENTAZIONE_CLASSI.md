# Documentazione Dettagliata delle Classi - Progetto SQL_BI

## Panoramica Architetturale del Sistema

Il progetto SQL_BI è un'applicazione di Business Intelligence conversazionale che permette agli utenti di interrogare un database SQL Server tramite linguaggio naturale. L'architettura è basata su tre pilastri fondamentali, rappresentati da altrettante classi manager che seguono il **pattern di separazione delle responsabilità (Separation of Concerns)**:

1. **DatabaseManager**: Gestione della connessione e metadati del database
2. **AgentManager**: Orchestrazione dell'intelligenza artificiale e elaborazione query
3. **UIManager**: Presentazione dell'interfaccia utente e visualizzazione dati

Questo design pattern garantisce:

- **Modularità**: Ogni componente è indipendente e testabile
- **Manutenibilità**: Le modifiche a un layer non impattano gli altri
- **Scalabilità**: Facile aggiungere nuove funzionalità senza riscrivere il core

---

## Classe 1: `DatabaseManager`

**File**: `src/database.py`  
**Linee di codice**: 8-128

### Scopo Generale

`DatabaseManager` è il **Data Access Layer** dell'applicazione. Gestisce tutto il ciclo di vita della connessione al database SQL Server, dall'inizializzazione alla costruzione dei metadati. È progettata come un **wrapper** che incapsula la complessità di SQLAlchemy e LangChain, fornendo un'interfaccia semplificata e robusta per l'accesso ai dati.

### Ratio Architetturale

Nel contesto del sistema:

- **Astrazione del Database**: Nasconde i dettagli implementativi di SQLAlchemy e pyodbc
- **Centralizzazione della Configurazione**: Unico punto di accesso per le credenziali e connessioni
- **Metadata Caching**: Carica una sola volta la struttura delle tabelle, ottimizzando le performance
- **Error Isolation**: Gestisce gli errori di connessione in modo isolato, evitando crash dell'applicazione
- **Schema-Aware**: Supporta nativamente gli schemi SQL Server (DIM, FATTI), tipici dei data warehouse

---

### Attributi di Istanza

#### `self.engine` (tipo: `sqlalchemy.engine.Engine | None`)

**Scopo**: Oggetto motore di connessione SQLAlchemy.

**Funzione**:

- Gestisce il pool di connessioni al database
- Esegue le query SQL
- Mantiene attiva la connessione durante il ciclo di vita dell'applicazione

**Ratio**:
L'engine è creato una sola volta e riutilizzato per tutte le operazioni, seguendo il pattern **Singleton implicito**. Questo evita il sovraccarico di creare nuove connessioni per ogni query (connection pooling).

**Inizializzazione**:

- `None` nel costruttore
- Valorizzato in `init_database()` tramite `create_engine(connection_string)`

---

#### `self.metadata` (tipo: `sqlalchemy.MetaData | None`)

**Scopo**: Oggetto che contiene i metadati di tutte le tabelle caricate.

**Funzione**:

- Memorizza la struttura delle tabelle (colonne, tipi, chiavi primarie, relazioni)
- Permette l'accesso riflettivo allo schema del database
- Utilizzato da LangChain per generare query consapevoli dello schema

**Ratio**:
I metadati sono caricati una sola volta all'avvio (**lazy loading**), riducendo drasticamente il numero di chiamate al database durante l'esecuzione. Questo è cruciale per performance in ambienti di produzione con molte tabelle.

**Inizializzazione**:

- `None` nel costruttore
- Valorizzato in `init_database()` tramite `MetaData()` e popolato con `Table(..., autoload_with=self.engine)`

---

#### `self.db` (tipo: `langchain_community.utilities.SQLDatabase | None`)

**Scopo**: Wrapper LangChain per il database SQL.

**Funzione**:

- Fornisce metodi utility per gli agenti LangChain
- Gestisce la generazione di informazioni sulle tabelle per il prompt
- Esegue query in modo sicuro (previene SQL injection)

**Ratio**:
LangChain richiede un oggetto `SQLDatabase` per funzionare. Questo attributo fa da **ponte** tra il mondo SQLAlchemy (basso livello) e LangChain (alto livello), permettendo all'agente AI di interagire con il database senza conoscere i dettagli di connessione.

**Inizializzazione**:

- `None` nel costruttore
- Valorizzato in `init_database()` tramite `SQLDatabase(engine, metadata, view_support=True, sample_rows_in_table_info=5)`

**Customizzazione**:
Dopo la creazione, vengono sovrascritti due metodi:

- `self.db.get_usable_table_names = lambda: self.table_list`: Ritorna solo le tabelle effettivamente caricate
- `self.db.get_table_info = self._fixed_get_table_info`: Usa una versione custom che include esempi di righe

---

#### `self.table_list` (tipo: `list[str]`)

**Scopo**: Lista dei nomi completi delle tabelle caricate (formato: `schema.nome_tabella`).

**Funzione**:

- Tenere traccia di quali tabelle sono disponibili
- Fornire rapidamente la lista all'UI e all'agente
- Utilizzata per filtrare query dell'agente solo su tabelle esistenti

**Ratio**:
Memorizzare la lista delle tabelle evita query ripetute a `INFORMATION_SCHEMA.TABLES`. È un **cache in memoria** che migliora le performance di risposta dell'UI (sidebar che mostra le tabelle).

**Inizializzazione**:

- `[]` nel costruttore
- Popolato in `init_database()` tramite `list(self.metadata.tables.keys())`

**Formato**: `['DIM.LOCATIONS', 'DIM.SERVIZI', 'FATTI.FACT_TRANSACTIONS', ...]`

---

### Metodi

#### `__init__(self)`

**Firma**: `def __init__(self):`

**Parametri**: Nessuno

**Ritorno**: Istanza di `DatabaseManager`

**Scopo**: Costruttore della classe, inizializza tutti gli attributi a valori nulli/vuoti.

**Funzione**:

1. Carica le variabili d'ambiente dal file `.env` tramite `load_dotenv()`
2. Inizializza gli attributi di istanza a `None` o valori di default

**Ratio Architetturale**:
Il costruttore è **leggero** e non esegue operazioni costose (nessuna connessione al DB). Questo segue il principio **Fail Fast in costruzione, Lazy Initialization per risorse esterne**. L'effettiva connessione avviene solo quando si chiama `init_database()`, permettendo al chiamante di gestire gli errori in modo appropriato.

**Dettagli Implementativi**:

```python
load_dotenv()  # Carica .env nel processo
self.engine = None  # Sarà un Engine SQLAlchemy
self.metadata = None  # Sarà un MetaData SQLAlchemy
self.db = None  # Sarà un SQLDatabase LangChain
self.table_list = []  # Sarà una lista di stringhe
```

---

#### `get_connection_string(self)`

**Firma**: `def get_connection_string(self) -> str`

**Parametri**: Nessuno

**Ritorno**:

- **Tipo**: `str`
- **Formato**: `mssql+pyodbc://USERNAME:PASSWORD@HOST:PORT/DATABASE?driver=ODBC+Driver+17+for+SQL+Server`

**Scopo**: Costruisce la stringa di connessione per SQL Server da variabili d'ambiente.

**Funzione**:

1. Legge le credenziali dal file `.env` tramite `os.getenv()`
2. Valida che tutti i parametri obbligatori siano presenti
3. Esegue l'escape dei caratteri speciali in password e driver
4. Ritorna la connection string nel formato richiesto da SQLAlchemy

**Ratio Architetturale**:

- **Sicurezza**: Le credenziali non sono mai hardcoded nel codice
- **Portabilità**: Cambiare ambiente (dev/test/prod) richiede solo modificare il `.env`
- **Robustezza**: Valida i parametri prima di tentare la connessione, evitando errori criptici

**Variabili d'Ambiente Richieste**:

- `MSSQL_HOST`: Indirizzo IP o hostname del server SQL (es: `localhost`, `db.example.com`)
- `MSSQL_PORT`: Porta di ascolto (default: `1433`)
- `MSSQL_DATABASE`: Nome del database (es: `BI_Warehouse`)
- `MSSQL_USERNAME`: Username per autenticazione (es: `sa`)
- `MSSQL_PASSWORD`: Password (può contenere caratteri speciali)
- `MSSQL_DRIVER` (opzionale): Nome del driver ODBC (default: `ODBC Driver 17 for SQL Server`)

**Gestione Caratteri Speciali**:

```python
password_escaped = quote_plus(PASSWORD)  # Es: p@ss → p%40ss
driver_escaped = DRIVER.replace(" ", "+")  # ODBC Driver 17 → ODBC+Driver+17
```

**Eccezioni**:

- `ValueError`: Se manca uno dei parametri obbligatori, con messaggio "Configurazione database mancante! Controlla il file .env"

---

#### `init_database(self)`

**Firma**: `def init_database(self) -> tuple[SQLDatabase, list[str], Engine]`

**Parametri**: Nessuno

**Ritorno**:

- **Tipo**: `tuple` con 3 elementi
  1. `SQLDatabase`: Oggetto LangChain per l'agente
  2. `list[str]`: Lista dei nomi delle tabelle caricate
  3. `Engine`: Engine SQLAlchemy per esecuzioni dirette

**Scopo**: Inizializza la connessione al database e carica i metadati delle tabelle.

**Funzione** (passo per passo):

1. **Creazione Engine**:

   ```python
   connection_string = self.get_connection_string()
   self.engine = create_engine(connection_string)
   ```

   Crea il motore di connessione SQLAlchemy.

2. **Query Tabelle Disponibili**:
   Esegue una query su `INFORMATION_SCHEMA.TABLES` per ottenere tutte le tabelle nei schemi `DIM` e `FATTI`, escludendo `sysdiagrams` (tabella di sistema).

   ```sql
   SELECT DISTINCT t.TABLE_SCHEMA, t.TABLE_NAME, t.TABLE_TYPE
   FROM INFORMATION_SCHEMA.TABLES t
   WHERE t.TABLE_TYPE IN ('BASE TABLE', 'VIEW')
     AND t.TABLE_SCHEMA IN ('DIM', 'FATTI')
     AND t.TABLE_NAME <> 'sysdiagrams'
   ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
   ```

3. **Caricamento Metadata**:
   Per ogni tabella trovata, usa **reflection** di SQLAlchemy per caricare la struttura:

   ```python
   Table(table_name, self.metadata, autoload_with=self.engine, schema=schema_name)
   ```

   La reflection legge dal database:
   - Nomi delle colonne
   - Tipi di dati
   - Chiavi primarie
   - Nullable/Not Nullable
   - (Opzionalmente) Foreign Keys

4. **Creazione SQLDatabase LangChain**:

   ```python
   self.db = SQLDatabase(
       engine=self.engine,
       metadata=self.metadata,
       view_support=True,  # Supporta anche le VIEW, non solo tabelle
       sample_rows_in_table_info=5  # Include 5 righe di esempio nelle info
   )
   ```

5. **Override Metodi**:
   Personalizza due metodi di `SQLDatabase` per comportamento custom:

   ```python
   self.db.get_usable_table_names = lambda: self.table_list
   self.db.get_table_info = self._fixed_get_table_info
   ```

**Ratio Architetturale**:

- **Inizializzazione Completa**: Un solo metodo fa tutto il setup necessario, seguendo il pattern **Facade**
- **Error Handling Granulare**: Se una tabella fallisce il caricamento, continua con le altre (resilienza)
- **Schema Filtering**: Carica solo schemi rilevanti (`DIM`, `FATTI`), ignorando schemi di sistema come `sys`, `INFORMATION_SCHEMA`
- **Reflection vs Hardcoding**: Usa reflection per evitare di dover definire manualmente ogni tabella nel codice
- **Customizzazione LangChain**: Override dei metodi per comportamento ottimizzato (vedi `_fixed_get_table_info`)

**Gestione Errori**:

```python
except Exception as e:
    raise e  # Propaga l'eccezione al chiamante
```

Gli errori sono propagati al chiamante (`main.py`) che li gestisce mostrando un messaggio all'utente.

**Performance**:
Questo metodo è **pesante** (può richiedere 2-5 secondi con 50+ tabelle). Per questo motivo è decorato con `@st.cache_resource` in `main.py`, eseguendolo solo una volta per sessione.

---

#### `_fixed_get_table_info(self, table_names=None)`

**Firma**: `def _fixed_get_table_info(self, table_names: str | list[str] | None = None) -> str`

**Parametri**:

- `table_names` (opzionale):
  - **Tipo**: `str` (comma-separated), `list[str]`, o `None`
  - **Default**: `None` (usa tutte le tabelle)
  - **Esempio**: `"DIM.LOCATIONS, FATTI.RICAVI"` oppure `["DIM.LOCATIONS", "FATTI.RICAVI"]`

**Ritorno**:

- **Tipo**: `str`
- **Contenuto**: Stringa formattata con CREATE TABLE statements e righe di esempio

**Scopo**: Genera una rappresentazione testuale dello schema delle tabelle, includendo dati di esempio.

**Funzione**:

1. **Normalizzazione Input**: Converte `table_names` in lista
2. **Per ogni tabella**:
   - Genera uno statement `CREATE TABLE` con tutte le colonne e loro tipi
   - Esegue una query `SELECT TOP 5` per ottenere dati di esempio
   - Formatta i dati come commento SQL
3. **Concatenazione**: Unisce tutti gli statement in un'unica stringa

**Esempio di Output**:

```sql
CREATE TABLE DIM.LOCATIONS (
  LOCATION_ID INTEGER NOT NULL PRIMARY KEY,
  LOCATION_CODE VARCHAR(10) NOT NULL,
  DESCRIZIONE VARCHAR(100),
  PAESE VARCHAR(50)
)

/*
5 rows from DIM.LOCATIONS table:
(1, 'A', 'Sede A', 'Paese')
(2, 'B', 'Sede B', 'Paese')
(3, 'C', 'Sede C', 'Paese')
(4, 'D', 'Sede D', 'Paese')
(5, 'F', 'Sede F', 'Paese')
*/
```

**Ratio Architetturale**:
Questo metodo è fondamentale per il funzionamento dell'agente AI. La stringa generata viene inserita nel **prompt di sistema** inviato all'LLM, permettendogli di:

- Conoscere la struttura delle tabelle
- Vedere esempi concreti di dati
- Scrivere query SQL corrette senza dover interrogare il database preventivamente

**Perché "Fixed"?**
Sostituisce il metodo di default di LangChain che non includeva dati di esempio. Questa versione "fixed" aggiunge il blocco di commenti con le righe di esempio, migliorando drasticamente la capacità dell'LLM di generare query corrette.

**Ottimizzazioni**:

- `SELECT TOP 5`: Limita a 5 righe per tabella (non 100) per non sovraccaricare il prompt
- **Caching Implicito**: Chiamato raramente (solo quando l'agente lo richiede), non a ogni query

---

## Classe 2: `AgentManager`

**File**: `src/agent.py`  
**Linee di codice**: 8-45

### Scopo Generale

`AgentManager` è l'**AI Orchestration Layer** dell'applicazione. Gestisce la creazione e configurazione dell'agente conversazionale basato su LangChain che traduce linguaggio naturale in query SQL.

### Ratio Architetturale

Nel contesto del sistema:

- **Separazione LLM Logic**: Isola tutta la logica relativa all'AI in un unico componente
- **Configurazione Centralizzata**: Unico punto per cambiare modello, temperatura, prompt
- **Memoria Conversazionale**: Gestisce il checkpoint per mantenere il contesto tra query
- **Prompt Engineering**: Integra il SYSTEM_PROMPT che guida il comportamento dell'agente

Il pattern qui è **Factory + Facade**: costruisce un oggetto complesso (agent) nascondendo i dettagli di configurazione.

---

### Attributi di Istanza

#### `self.db` (tipo: `langchain_community.utilities.SQLDatabase`)

**Scopo**: Riferimento al database wrapper di LangChain.

**Funzione**:

- Passato all'agente SQL per eseguire query
- Fornisce metodi di introspezione dello schema

**Ratio**:
Iniettato tramite costruttore (**Dependency Injection**), permette di testare la classe con un database mock.

**Inizializzazione**: Passato come parametro in `__init__(db)`

---

#### `self.llm` (tipo: `langchain_openai.ChatOpenAI | None`)

**Scopo**: Istanza del modello di linguaggio (LLM).

**Funzione**:

- Esegue le chiamate all'API di OpenAI
- Processa il prompt e genera risposte
- Configurato con modello e temperatura specifici

**Ratio**:
Separare l'LLM come attributo permette di:

- Cambiare modello (GPT-4, GPT-3.5, ecc.) senza modificare altro codice
- Condividere l'LLM tra più componenti se necessario
- Testare con LLM mock

**Inizializzazione**:

- `None` nel costruttore
- Valorizzato in `initialize_agent()`:

  ```python
  self.llm = ChatOpenAI(
      model="gpt-5.1",  # Modello (nota: questo è probabilmente un typo, dovrebbe essere gpt-4-turbo o simile)
      temperature=0.2,  # Bassa temperatura = risposte più deterministiche
      openai_api_key=OPENAI_API_KEY
  )
  ```

**Parametri LLM**:

- `model`: Modello da usare (es: `gpt-4`, `gpt-3.5-turbo`)
- `temperature`: 0.2 = risposte precise e coerenti, poco creative (ideale per SQL)
- `openai_api_key`: Chiave API letta da `.env`

---

#### `self.agent_executor` (tipo: `AgentExecutor | None`)

**Scopo**: Executor configurato dell'agente SQL.

**Funzione**:

- Esegue il loop agente: riceve input → pensa → esegue tool → ritorna output
- Gestisce errori di parsing e retry
- Applica la memoria conversazionale

**Ratio**:
L'`AgentExecutor` è il cuore pulsante dell'AI. Separarlo come attributo permette di:

- Invocare l'agente multiple volte con `agent_executor.invoke(...)`
- Accedere a statistiche e logs dell'esecuzione
- Configurare retry policy e timeout

**Inizializzazione**:

- `None` nel costruttore
- Valorizzato in `initialize_agent()` tramite `create_sql_agent(...)`

---

#### `self.memory` (tipo: `langgraph.checkpoint.memory.MemorySaver | None`)

**Scopo**: Sistema di memoria per il checkpointing conversazionale.

**Funzione**:

- Salva lo stato della conversazione tra un'invocazione e l'altra
- Permette all'agente di ricordare query precedenti
- Implementa il concetto di "thread" conversazionale

**Ratio**:
Senza memoria, ogni query sarebbe isolata. Con il `MemorySaver`:

- L'utente può fare domande di follow-up ("e per il mese scorso?")
- L'agente mantiene contesto su metriche già discusse
- Migliora l'esperienza conversazionale fluida

**Inizializzazione**:

- `None` nel costruttore
- Valorizzato in `initialize_agent()` tramite `MemorySaver()`

**Utilizzo**:

```python
config = {"configurable": {"thread_id": "session_123"}}
response = agent_executor.invoke({"input": "..."}, config=config)
```

Il `thread_id` identifica la sessione conversazionale corrente.

---

### Metodi

#### `__init__(self, db)`

**Firma**: `def __init__(self, db: SQLDatabase)`

**Parametri**:

- `db`: Istanza di `SQLDatabase` (wrapper LangChain del database)

**Ritorno**: Istanza di `AgentManager`

**Scopo**: Costruttore, salva il riferimento al database e inizializza attributi.

**Funzione**:

```python
self.db = db  # Salva riferimento
self.llm = None
self.agent_executor = None
self.memory = None
```

**Ratio**:
Anche qui, costruttore leggero. L'effettiva inizializzazione dell'AI (costosa) avviene solo chiamando `initialize_agent()`.

---

#### `initialize_agent(self)`

**Firma**: `def initialize_agent(self) -> AgentExecutor`

**Parametri**: Nessuno

**Ritorno**:

- **Tipo**: `AgentExecutor`
- **Contenuto**: Agente SQL configurato e pronto all'uso

**Scopo**: Configura e inizializza l'agente conversazionale SQL.

**Funzione** (dettagliata):

1. **Validazione API Key**:

   ```python
   OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
   if not OPENAI_API_KEY:
       raise ValueError("OPENAI_API_KEY mancante nel file .env")
   ```

   Fallisce velocemente se la chiave non è configurata.

2. **Creazione LLM**:

   ```python
   self.llm = ChatOpenAI(
       model="gpt-5.1",
       temperature=0.2,
       openai_api_key=OPENAI_API_KEY
   )
   ```

   Temperatura bassa (0.2) = output deterministico, ideale per SQL.

3. **Costruzione Prompt Template**:

   ```python
   prompt = ChatPromptTemplate.from_messages([
       ("system", SYSTEM_PROMPT),  # Istruzioni per l'agente
       MessagesPlaceholder(variable_name="chat_history", optional=True),  # Storia conversazione
       ("human", "{input}"),  # Query utente
       MessagesPlaceholder(variable_name="agent_scratchpad")  # Spazio di lavoro agente
   ])
   ```

   **Componenti del prompt**:
   - `system`: Prompt di sistema da `src/prompts.py` (regole, schema, workflow)
   - `chat_history`: Messaggi precedenti della conversazione (per contesto)
   - `input`: Query corrente dell'utente
   - `agent_scratchpad`: Pensieri intermedi dell'agente (reasoning chain)

4. **Creazione Memory**:

   ```python
   self.memory = MemorySaver()
   ```

5. **Creazione Agent Executor**:

   ```python
   self.agent_executor = create_sql_agent(
       llm=self.llm,
       db=self.db,
       verbose=True,  # Stampa i pensieri dell'agente in console
       agent_type="openai-tools",  # Usa function calling di OpenAI
       prompt=prompt,
       handle_parsing_errors=True,  # Riprova se l'output non è parsabile
       checkpointer=self.memory  # Abilita memoria conversazionale
   )
   ```

**Parametri di `create_sql_agent` (dettaglio)**:

- `llm`: Modello di linguaggio da usare
- `db`: Database wrapper (fornisce tool `sql_db_query`, `sql_db_schema`, ecc.)
- `verbose=True`: Abilita logging dettagliato (utile per debug)
- `agent_type="openai-tools"`: Usa OpenAI Function Calling (più preciso dei vecchi agenti ReAct)
- `prompt`: Template del prompt (costruito sopra)
- `handle_parsing_errors=True`: Se l'LLM ritorna JSON malformato, riprova invece di crashare
- `checkpointer`: Sistema di memoria per salvare stato conversazionale

**Ratio Architetturale**:

- **Prompt Engineering**: Il SYSTEM_PROMPT (importato da `prompts.py`) è il "DNA" dell'agente. Definisce:
  - Regole SQL (solo SELECT, no DML)
  - Schema del database (star schema)
  - Workflow (ambiguità → chiarire, chiaro → eseguire)
  - Formato output (con delimitatori per parsing)

- **Function Calling vs ReAct**: `agent_type="openai-tools"` usa il nuovo sistema di function calling di OpenAI, più robusto rispetto al vecchio sistema ReAct basato su parsing testuale.

- **Error Resilience**: `handle_parsing_errors=True` rende l'agente tollerante a errori temporanei dell'LLM.

- **Stateful Conversations**: `checkpointer=self.memory` permette conversazioni multi-turn:

  ```
  User: "Quali sono i ricavi 2024?"
  Agent: [genera query, ritorna dati]
  User: "E il 2023?" ← l'agente ricorda il contesto
  Agent: [modifica la query precedente cambiando solo l'anno]
  ```

**Ritorno**:
Ritorna `self.agent_executor`, permettendo al chiamante di usarlo immediatamente o salvarlo.

---

## Classe 3: `UIManager`

**File**: `src/ui.py`  
**Linee di codice**: 6-192

### Scopo Generale

`UIManager` è il **Presentation Layer** dell'applicazione. Gestisce tutta l'interfaccia utente Streamlit, dalla configurazione della pagina al rendering di grafici e tabelle. È implementata come una **classe di utility statiche** (tutti i metodi sono `@staticmethod`).

### Ratio Architetturale

Nel contesto del sistema:

- **Separazione UI/Logic**: Tutta la logica di presentazione è qui, isolata da business logic e data access
- **Reusable Components**: Metodi statici riutilizzabili in diverse parti dell'app
- **Stateless Design**: Nessuno stato interno, tutto lo stato è in `st.session_state`
- **Parsing & Rendering**: Responsabile di interpretare l'output strutturato dell'agente e renderizzarlo visivamente

Il pattern è **View Layer** con metodi di utility statici (simile a helper functions, ma organizzate in namespace di classe).

**Scelta Architetturale - Metodi Statici**:
Tutti i metodi sono `@staticmethod` perché non serve mantenere stato tra chiamate. Streamlit stesso gestisce lo stato tramite `st.session_state`. La classe funge da **namespace logico** per organizzare funzioni correlate.

---

### Attributi

**Nessun attributo di istanza** - la classe non è pensata per essere istanziata.

Tutti i dati sono passati come parametri ai metodi o accessibili tramite `st.session_state`.

---

### Metodi Statici

#### `setup_page()`

**Firma**: `@staticmethod def setup_page() -> None`

**Parametri**: Nessuno

**Ritorno**: `None` (side effect: configura Streamlit)

**Scopo**: Configura l'aspetto globale della pagina Streamlit.

**Funzione**:

1. **Configurazione Pagina**:

   ```python
   st.set_page_config(
       page_title="SQL BI Agent",
       page_icon="🤖",
       layout="wide"  # Usa tutta la larghezza dello schermo
   )
   ```

2. **CSS Personalizzato**:

   ```python
   st.markdown("""
       <style>
       .stChatMessage {
           background-color: #000000;
           border-radius: 10px;
           padding: 10px;
           margin: 5px 0;
       }
       ...
       </style>
   """, unsafe_allow_html=True)
   ```

**Ratio**:

- **Chiamato una volta**: In `main.py`, prima di qualsiasi altra operazione Streamlit
- **Global Styling**: CSS iniettato si applica a tutta l'app
- **UX Consistency**: Definisce uno stile uniforme per tutti i messaggi chat

**CSS Applicato**:

- `.stChatMessage`: Sfondo nero per i messaggi (tema scuro)
- `border-radius: 10px`: Angoli arrotondati
- `padding/margin`: Spaziatura tra messaggi

---

#### `render_sidebar(table_list, session_id_callback)`

**Firma**: `@staticmethod def render_sidebar(table_list: list[str], session_id_callback: Callable) -> None`

**Parametri**:

- `table_list`:
  - **Tipo**: `list[str]`
  - **Contenuto**: Lista delle tabelle caricate (es: `["DIM.LOCATIONS", "DIM.SERVIZI", ...]`)
  - **Scopo**: Mostrare all'utente quali tabelle sono disponibili

- `session_id_callback`:
  - **Tipo**: `Callable` (funzione senza parametri)
  - **Contenuto**: Funzione da chiamare per resettare la sessione
  - **Scopo**: Permette al pulsante "Nuova Sessione" di triggerare il reset

**Ritorno**: `None`

**Scopo**: Renderizza la sidebar con informazioni database e controlli.

**Funzione** (dettagliata):

1. **Header**:

   ```python
   st.title("🤖 SQL BI Agent")
   st.markdown("---")
   ```

2. **Database Info**:

   ```python
   st.subheader("📊 Database Info")
   st.info(f"**Tabelle caricate:** {len(table_list)}")
   ```

3. **Metriche Categorizzate**:

   ```python
   dim_tables = [t for t in table_list if 'DIM' in t.upper()]
   fatti_tables = [t for t in table_list if 'FATTI' in t.upper()]
   
   st.metric("Dimensioni (DIM)", len(dim_tables))
   st.metric("Fatti (FATTI)", len(fatti_tables))
   ```

   Separa le tabelle dimensionali dai fatti (tipico di star schema).

4. **Expanders con Lista Tabelle**:

   ```python
   with st.expander("📁 Tabelle DIM", expanded=False):
       for table in sorted(dim_tables)[:15]:
           st.text(f"• {table}")
       if len(dim_tables) > 15:
           st.text(f"... e altre {len(dim_tables) - 15} tabelle")
   ```

   Mostra max 15 tabelle per categoria (per non sovraccaricare UI).

5. **Pulsante Nuova Sessione**:

   ```python
   if st.button("🆕 Nuova Sessione", use_container_width=True):
       session_id_callback()  # Chiama la funzione di reset
       st.success("Nuova sessione avviata!")
       st.rerun()  # Ricarica la pagina
   ```

6. **Quick Questions**:

   ```python
   examples = [
       "Quali tabelle sono disponibili?",
       "Mostrami i primi 5 clienti",
       ...
   ]
   
   for example in examples:
       if st.button(example, key=f"ex_{example}", use_container_width=True):
           st.session_state.messages.append({"role": "user", "content": example})
           st.rerun()
   ```

   Ogni pulsante, se cliccato, aggiunge la domanda alla cronologia e ricarica la pagina (triggering elaborazione).

**Ratio Architetturale**:

- **Callback Pattern**: Invece di gestire direttamente il reset, accetta una callback. Questo mantiene la classe UI disaccoppiata dalla logica di reset.
- **Lazy Loading UI**: Expanders collassati di default = UI più pulita
- **Esempi Guidati**: Le quick questions guidano l'utente verso query valide (onboarding)
- **Categorizzazione Automatica**: Separa DIM/FATTI automaticamente (assume convenzione di naming)

---

#### `display_chat_history()`

**Firma**: `@staticmethod def display_chat_history() -> None`

**Parametri**: Nessuno (legge da `st.session_state.messages`)

**Ritorno**: `None`

**Scopo**: Renderizza la cronologia completa della conversazione.

**Funzione**:

```python
for message in st.session_state.messages:
    with st.chat_message(message["role"]):  # role = "user" oppure "assistant"
        content = message["content"]
        if message["role"] == "assistant":
            UIManager.process_structured_response(content, render=True)
        else:
            st.markdown(content)
```

**Workflow**:

1. Itera su tutti i messaggi salvati in `st.session_state.messages`
2. Per ogni messaggio:
   - **User**: Renderizza come markdown semplice
   - **Assistant**: Passa attraverso `process_structured_response` per parsing avanzato (grafici, CSV, ecc.)

**Struttura Messaggi**:

```python
st.session_state.messages = [
    {"role": "user", "content": "Mostrami i ricavi 2024"},
    {"role": "assistant", "content": "===CSV_START===\n...===CSV_END===\n..."},
    ...
]
```

**Ratio**:

- **Replay Conversation**: Ogni ricarica della pagina ricostruisce la UI dalla cronologia
- **Stateless Rendering**: I componenti Streamlit sono stateless, quindi serve ricreare tutto a ogni run
- **Conditional Parsing**: Solo i messaggi assistant sono parsati (hanno formato strutturato)

---

#### `process_structured_response(content, render=True)`

**Firma**: `@staticmethod def process_structured_response(content: str, render: bool = True) -> None`

**Parametri**:

- `content`:
  - **Tipo**: `str`
  - **Contenuto**: Risposta raw dell'agente (può contenere delimitatori speciali)
  - **Esempio**:

    ```
    ===CHART_TYPE_START===
    bar
    ===CHART_TYPE_END===
    ===CSV_START===
    Sede,Ricavi
    Sede A,1500000
    ...
    ===CSV_END===
    ===ANALYSIS_START===
    La sede di Sede A...
    ===ANALYSIS_END===
    ```

- `render`:
  - **Tipo**: `bool`
  - **Default**: `True`
  - **Scopo**: Se `True`, renderizza immediatamente. Se `False`, fa solo parsing (usato internamente)

**Ritorno**: `None`

**Scopo**: Parsa il contenuto strutturato della risposta e lo renderizza come componenti UI.

**Funzione** (parsing step-by-step):

1. **Trova Delimitatori**:

   ```python
   chart_type_start = content.find("===CHART_TYPE_START===")
   chart_type_end = content.find("===CHART_TYPE_END===")
   csv_start = content.find("===CSV_START===")
   csv_end = content.find("===CSV_END===")
   analysis_start = content.find("===ANALYSIS_START===")
   analysis_end = content.find("===ANALYSIS_END===")
   ```

2. **Estrazione Chart Type**:

   ```python
   if chart_type_start != -1 and chart_type_end != -1:
       chart_type_content = content[chart_type_start + len("===CHART_TYPE_START==="):chart_type_end].strip()
       chart_type = chart_type_content.split('\n')[0].strip().lower()
       chart_type = chart_type.replace('[', '').replace(']', '').strip()
   ```

   Estrae e normalizza il tipo di grafico (es: `[bar]` → `bar`).

3. **Estrazione Chart Config**:

   ```python
   config_content = content[chart_config_start + len("===CHART_CONFIG_START==="):chart_config_end].strip()
   for line in config_content.split('\n'):
       if ':' in line:
           key, value = line.split(':', 1)
           chart_config[key.strip()] = value.strip()
   ```

   Parsa configurazione come dizionario key-value:

   ```
   x_column: Sede
   y_column: Ricavi
   title: Ricavi per Sede
   ```

   → `{"x_column": "Sede", "y_column": "Ricavi", "title": "Ricavi per Sede"}`

4. **Estrazione CSV**:

   ```python
   csv_content = content[csv_start + len("===CSV_START==="):csv_end].strip()
   ```

5. **Estrazione Analysis**:

   ```python
   analysis_text = content[analysis_start + len("===ANALYSIS_START==="):analysis_end].strip()
   ```

6. **Rendering Condizionale**:

   ```python
   if csv_start != -1 and csv_end != -1:
       # Ha dati strutturati → renderizza componenti
       UIManager.render_response_components(...)
   else:
       # Risposta semplice → markdown plain
       st.markdown(content)
   ```

**Ratio Architetturale**:

- **Protocol-Based Parsing**: L'agente e la UI comunicano tramite un "protocollo" basato su delimitatori. Questo disaccoppia l'LLM (che genera testo) dalla UI (che serve componenti visuali).
- **Graceful Degradation**: Se i delimitatori non ci sono, fallback a markdown semplice
- **Flexible Formatting**: L'LLM può decidere dinamicamente:
  - Tipo di grafico appropriato
  - Quali colonne usare per X/Y
  - Cosa includere nell'analisi

**Vantaggi Rispetto a JSON**:

- **Robustezza**: Gli LLM a volte generano JSON malformato. Delimitatori testuali sono più tolleranti.
- **Debug-Friendly**: Facile vedere a occhio nudo se il formato è corretto.
- **LLM-Friendly**: Più facile per il modello generare testo delimitato che JSON valido.

---

#### `render_response_components(chart_type, chart_config, csv_content, analysis_text)`

**Firma**:

```python
@staticmethod 
def render_response_components(
    chart_type: str, 
    chart_config: dict, 
    csv_content: str, 
    analysis_text: str | None
) -> None
```

**Parametri**:

- `chart_type`:
  - **Tipo**: `str`
  - **Valori**: `"bar"`, `"line"`, `"pie"`, `"scatter"`, `"table"`, `"none"`
  - **Scopo**: Determina quale tipo di grafico renderizzare

- `chart_config`:
  - **Tipo**: `dict`
  - **Chiavi Attese**: `"x_column"`, `"y_column"`, `"title"`
  - **Esempio**: `{"x_column": "Sede", "y_column": "Ricavi", "title": "Ricavi per Sede"}`
  - **Scopo**: Configurazione del grafico

- `csv_content`:
  - **Tipo**: `str`
  - **Formato**: CSV valido
  - **Esempio**:

    ```csv
    Sede,Ricavi
    Sede A,1500000
    Sede B,1200000
    ```

  - **Scopo**: Dati da visualizzare

- `analysis_text`:
  - **Tipo**: `str | None`
  - **Contenuto**: Analisi testuale in markdown
  - **Scopo**: Insights di business intelligence

**Ritorno**: `None`

**Scopo**: Renderizza grafici Plotly, tabelle, e analisi testuale.

**Funzione** (workflow completo):

1. **Parsing CSV → DataFrame**:

   ```python
   df = None
   if csv_content and csv_content != "Nessun dato disponibile":
       try:
           df = pd.read_csv(io.StringIO(csv_content))
       except Exception as e:
           st.warning(f"⚠️ Impossibile parsare CSV: {e}")
   ```

   Converte CSV string in DataFrame Pandas.

2. **Rendering Condizionale per Tipo**:

   **a) Grafici Visuali** (`bar`, `line`, `pie`, `scatter`):

   ```python
   if chart_type in ['bar', 'line', 'pie', 'scatter']:
       st.subheader("📊 Visualizzazione")
       
       # Estrae configurazione
       x_col = chart_config.get('x_column', df.columns[0])
       y_col = chart_config.get('y_column', df.columns[1])
       title = chart_config.get('title', 'Analisi Dati')
       
       # Crea grafico con Plotly Express
       if chart_type == 'bar':
           fig = px.bar(df, x=x_col, y=y_col, title=title, 
                        color=y_col, color_continuous_scale='Blues')
           fig.update_layout(showlegend=False)
       elif chart_type == 'line':
           fig = px.line(df, x=x_col, y=y_col, title=title, markers=True)
       elif chart_type == 'pie':
           fig = px.pie(df, names=x_col, values=y_col, title=title, hole=0.3)
       elif chart_type == 'scatter':
           fig = px.scatter(df, x=x_col, y=y_col, title=title, color=y_col)
       
       # Renderizza
       fig.update_layout(height=500)
       st.plotly_chart(fig, use_container_width=True)
       
       # Tabella in expander
       with st.expander("📋 Visualizza dati in formato tabella"):
           st.dataframe(df, use_container_width=True)
           UIManager.download_button(df)
   ```

   **b) Solo Tabella** (`table`, `none`, o default):

   ```python
   else:
       st.subheader("📋 Dati")
       st.dataframe(df, use_container_width=True)
       UIManager.download_button(df)
   ```

3. **Rendering Analisi**:

   ```python
   if df is not None:
       st.markdown("---")
       st.markdown("### 💬 Analisi")
   
   if analysis_text:
       st.markdown(analysis_text)
   ```

**Dettagli Grafici Plotly**:

- **Bar Chart**:
  - Color scale: `Blues` (gradiente blu)
  - `showlegend=False`: Rimuove legenda (ridondante con asse Y)
  
- **Line Chart**:
  - `markers=True`: Mostra punti oltre alla linea (migliore leggibilità)
  
- **Pie Chart**:
  - `hole=0.3`: Crea un "donut chart" (30% buco centrale)
  - `textposition='inside'`: Etichette dentro gli spicchi
  - `textinfo='percent+label'`: Mostra sia % che nome categoria
  
- **Scatter Plot**:
  - `color=y_col`: Colora i punti in base al valore Y (heatmap-style)

**Ratio Architetturale**:

- **Plotly vs Matplotlib**: Plotly è interattivo (zoom, pan, hover) senza codice extra
- **Responsive Design**: `use_container_width=True` adatta il grafico alla larghezza disponibile
- **Progressive Disclosure**: Tabella nascosta in expander quando c'è un grafico (riduce clutter)
- **Error Handling**: Try-catch sul parsing CSV + warning user-friendly
- **Consistent Height**: Tutti i grafici a 500px per uniformità visiva

**Fallback**:
Se c'è un errore nel rendering del grafico:

```python
except Exception as e:
    st.error(f"⚠️ Errore grafico: {e}")
    st.dataframe(df, use_container_width=True)  # Fallback a tabella
```

---

#### `download_button(df)`

**Firma**: `@staticmethod def download_button(df: pd.DataFrame) -> None`

**Parametri**:

- `df`:
  - **Tipo**: `pd.DataFrame`
  - **Contenuto**: DataFrame con i dati da esportare
  - **Scopo**: Convertito in CSV per il download

**Ritorno**: `None`

**Scopo**: Renderizza un pulsante per scaricare i dati in formato CSV.

**Funzione**:

```python
csv = df.to_csv(index=False).encode('utf-8')
st.download_button(
    label="📥 Scarica CSV",
    data=csv,
    file_name="query_results.csv",
    mime="text/csv"
)
```

**Dettagli**:

- `index=False`: Non include l'indice del DataFrame nel CSV (colonne più pulite)
- `encode('utf-8')`: Codifica in UTF-8 per supportare caratteri speciali italiani (è, à, ù, ecc.)
- `file_name`: Nome di default per il file scaricato
- `mime="text/csv"`: MIME type corretto per CSV

**Ratio**:

- **Export Nativo**: Permette analisi offline in Excel, Power BI, ecc.
- **No Backend Storage**: Il CSV è generato client-side, nessun file salvato sul server
- **Instant Download**: Un click → download immediato (UX fluida)

**Utilizzato Da**:

- `render_response_components`: Dentro expander tabella + dopo tabelle semplici

---

## Riepilogo Architetturale Complessivo

### Pattern Architetturali Identificati

1. **Layered Architecture (Architettura a Strati)**:

   ```
   ┌─────────────────────────────────┐
   │  Presentation Layer (UIManager) │
   ├─────────────────────────────────┤
   │  Business Logic (AgentManager)  │
   ├─────────────────────────────────┤
   │  Data Access (DatabaseManager)  │
   └─────────────────────────────────┘
   ```

2. **Dependency Injection**:
   - `AgentManager` riceve `db` tramite costruttore
   - `UIManager` riceve `session_id_callback` come parametro
   - Facilita testing e mocking

3. **Lazy Initialization**:
   - Costruttori leggeri, inizializzazione reale in metodi `init_*`
   - Permette gestione errori controllata
   - Migliora startup time (solo ciò che serve, quando serve)

4. **Factory Pattern**:
   - `AgentManager.initialize_agent()` costruisce oggetto complesso
   - Nasconde dettagli di configurazione LangChain

5. **Facade Pattern**:
   - `DatabaseManager` nasconde complessità SQLAlchemy + LangChain
   - `UIManager` nasconde complessità Streamlit/Plotly

6. **Stateless Services**:
   - `UIManager` è completamente stateless (metodi statici)
   - Stato gestito esternamente da Streamlit (`st.session_state`)

7. **Protocol-Based Communication**:
   - Agente ↔ UI comunicano tramite delimitatori testuali
   - Disaccoppiamento LLM text output da UI rendering

### Flusso Dati Completo

```
Utente digita query
    ↓
[main.py] Riceve input da Streamlit
    ↓
[AgentManager] agent_executor.invoke(query)
    ↓
[LLM] Genera SQL + ragionamento
    ↓
[DatabaseManager] Esegue query via SQLDatabase
    ↓
[LLM] Formatta risultati con delimitatori
    ↓
[UIManager] Parsa risposta strutturata
    ↓
[Plotly/Streamlit] Renderizza grafico/tabella
    ↓
Utente vede visualizzazione
```

### Scelte Tecnologiche e Rationale

| Tecnologia | Scopo | Rationale |
|------------|-------|-----------|
| **SQLAlchemy** | ORM e database abstraction | Supporto multi-database, reflection, connection pooling |
| **LangChain** | Framework AI orchestration | Tool ecosystem per SQL agents, memoria conversazionale |
| **Streamlit** | Web framework | Rapid prototyping, stato built-in, deployment facile |
| **Plotly Express** | Grafici interattivi | API semplice, grafici belli out-of-the-box, interattività gratis |
| **OpenAI GPT** | LLM | Migliore capacità SQL generation sul mercato |
| **pyodbc** | Driver SQL Server | Driver ufficiale Microsoft, performance ottimali |

---

## Best Practices Utilizzate

1. **Configurazione Esterna**: Credenziali in `.env`, mai hardcoded
2. **Error Handling Granulare**: Try-catch specifici con messaggi user-friendly
3. **Logging/Verbosity**: `verbose=True` in agent per debugging
4. **Fail Fast**: Validazione API keys e config all'avvio
5. **Progressive Enhancement**: Expanders, tabelle in fallback se grafico fallisce
6. **Responsive Design**: `use_container_width=True`, layout="wide"
7. **Security**: Solo query SELECT (read-only), nessun DML/DDL
8. **Performance**: Caching (`@st.cache_resource`), connection pooling, lazy loading

---

## Estensibilità

Il design modulare permette facilmente di:

- **Aggiungere nuovi tipi di grafici**: Estendere `render_response_components`
- **Supportare nuovi database**: Cambiare solo `DatabaseManager.get_connection_string()`
- **Cambiare LLM provider**: Modificare solo `AgentManager.initialize_agent()` (es: usare Anthropic Claude)
- **Aggiungere tool custom all'agente**: Estendere `create_sql_agent` con tool personalizzati
- **Implementare autenticazione**: Aggiungere layer di auth in `main.py` senza toccare le classi core

---

## Conclusioni

Le tre classi formano un sistema coeso e ben architettato:

- **DatabaseManager**: Foundation solida per data access
- **AgentManager**: Cervello AI che traduce linguaggio naturale in insights
- **UIManager**: Interfaccia intuitiva che rende i dati comprensibili

Ogni classe ha responsabilità ben definite, parametri documentati, e un chiaro ruolo architetturale. Il sistema è:

- ✅ **Manutenibile**: Modifiche localizzate, nessun side effect
- ✅ **Testabile**: Dependency injection, metodi piccoli e focalizzati
- ✅ **Scalabile**: Pattern estensibili senza riscritture
- ✅ **User-Friendly**: UI pulita, error handling robusto, visualizzazioni chiare
