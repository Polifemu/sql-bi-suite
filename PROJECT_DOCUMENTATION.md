# SQL BI Agent - Documentazione Tecnica e Architetturale

## 1. Introduzione

Questo documento fornisce una documentazione dettagliata, **file per file, classe per classe e funzione per funzione**, del progetto **SQL AI Assistant**.
L'obiettivo è spiegare non solo il *cosa* (implementazione tecnica), ma soprattutto il *perché* (ratio/razionale) delle scelte progettuali.

---

## 2. Struttura del Progetto

Il progetto segue un'architettura modulare basata su **LangGraph** per l'orchestrazione di agenti multipli.

```
SQL_AI4.4/
├── main.py                 # Entry point dell'applicazione Streamlit
├── src/
│   ├── config.py           # Gestione configurazione e variabili d'ambiente
│   ├── state.py            # Definizione dello stato condiviso (AgentState)
│   ├── database.py         # Gestione connessione DB e reflection
│   ├── ui.py               # Componenti UI riutilizzabili
│   ├── ui_optimization.py  # UI per ottimizzazione metadati DB
│   ├── prompts.py          # Prompt per gli LLM
│   ├── agents/             # Logica degli agenti
│   │   ├── graph.py            # Definizione del grafo LangGraph
│   │   ├── sql_analyst.py      # Agente generazione SQL
│   │   ├── data_processor.py   # Agente elaborazione dati (Pandas)
│   │   ├── web_researcher.py   # Agente ricerca web
│   │   ├── bi_analyst.py       # Agente analisi BI
│   │   ├── viz_specialist.py   # Agente pianificazione grafici
│   │   ├── chart_builder.py    # Agente costruzione grafici (Plotly)
│   │   └── clarification_agent.py # Agente chiarimenti
│   └── utils/              # Funzioni di utilità
│       ├── sql_chain.py        # Chain LangChain per SQL
│       ├── conversation_memory.py # Gestione memoria conversazione
│       ├── web_search_tool.py  # Tool ricerca web
│       ├── metadata_cache.py   # Cache metadati
│       ├── metadata_optimizer.py # Ottimizzatore metadati
│       ├── query_validator.py  # Validatore query SQL
│       ├── schema_retriever.py # RAG per schema
│       ├── value_retriever.py  # RAG per valori
│       └── few_shot_retriever.py # RAG per esempi few-shot
```

---

## 3. Analisi Dettagliata (File per File)

### 3.1. Core Configuration & State

#### `src/config.py`
**Ratio**: Centralizzare la configurazione per evitare hardcoding e facilitare il deployment in ambienti diversi. Usa `pydantic` per validazione forte dei tipi.

*   **Classe `Settings(BaseSettings)`**
    *   **Descrizione**: Definisce tutte le variabili d'ambiente richieste (DB, OpenAI, API Keys).
    *   **Ratio**: L'uso di `BaseSettings` permette di caricare automaticamente dal file `.env` e validare che le chiavi essenziali (come `OPENAI_API_KEY`) siano presenti all'avvio, fallendo velocemente in caso di errore (Fail Fast).
    *   **Campi Chiave**:
        *   `MSSQL_*`: Credenziali database.
        *   `OPENAI_*`: Configurazione LLM (modello, temperatura).
        *   `RAG_ENABLED`: Flag per abilitare/disabilitare funzionalità complesse.

*   **Funzione `get_settings()`**
    *   **Descrizione**: Restituisce un'istanza singleton di `Settings`.
    *   **Decoratore `@lru_cache`**:
        *   **Ratio**: Evita di rileggere il file `.env` e ricreare l'oggetto `Settings` a ogni chiamata, migliorando le performance.

#### `src/state.py`
**Ratio**: Definire un contratto dati rigoroso tra gli agenti. In un sistema multi-agente, lo stato condiviso è l'unica forma di comunicazione.

*   **Classe `AgentState(TypedDict)`**
    *   **Descrizione**: Dizionario tipizzato che rappresenta la memoria a breve termine del grafo.
    *   **Ratio**: `TypedDict` offre autocompletamento e type checking statico, riducendo errori di accesso a chiavi inesistenti.
    *   **Campi Chiave**:
        *   `user_query`: L'input originale.
        *   `sql_query`: L'SQL generato (ponte tra NLP e Dati).
        *   `raw_data` vs `processed_data`: Separazione netta tra ciò che esce dal DB e ciò che viene visualizzato. Permette di pulire i dati per il grafico senza perdere informazioni per l'analisi BI o il download CSV.
        *   `viz_plans` & `charts`: Liste per supportare la generazione di *multipli* grafici per singola query.
        *   `conversation_history`: Memoria a lungo termine iniettata nello stato corrente.
        *   `clarification_*`: Campi per gestire il ciclo di feedback con l'utente.

---

### 3.2. Infrastructure & UI

#### `src/database.py`
**Ratio**: Astrarre la complessità di SQLAlchemy e LangChain SQLDatabase, fornendo metodi ottimizzati per l'AI (es. reflection selettiva).

*   **Classe `DatabaseManager`**
    *   **Metodo `init_database()`**
        *   **Descrizione**: Inizializza engine e reflection.
        *   **Ratio**: Carica solo tabelle utente (`BASE TABLE`, `VIEW`), escludendo tabelle di sistema inutili che confonderebbero l'LLM e consumerebbero token.
    *   **Metodo `_fixed_get_table_info()`**
        *   **Descrizione**: Override del metodo standard di LangChain.
        *   **Ratio**: Esegue vere query `SELECT TOP 5` per includere dati reali nel prompt. Gli LLM capiscono molto meglio la semantica dei dati vedendo esempi concreti piuttosto che solo nomi di colonne.
    *   **Integrazione RAG**: Inizializza `SchemaRetriever` e `ValueRetriever` se abilitati, per gestire database con centinaia di tabelle iniettando nel prompt solo quelle rilevanti.

#### `src/ui.py`
**Ratio**: Separare la logica di visualizzazione (Streamlit) dalla logica di business.

*   **Classe `UIManager`**
    *   **Metodo `display_chat_history()`**
        *   **Descrizione**: Renderizza la chat.
        *   **Ratio**: Gestisce la complessità di visualizzare messaggi eterogenei (testo, grafici Plotly, tabelle, bottoni CSV) in un layout coerente. Implementa l'ordine visuale: Grafico -> CSV -> Analisi BI.
    *   **Metodo `process_response()`**
        *   **Descrizione**: Estrae l'ultimo messaggio dallo stato del grafo.

---

### 3.3. Agents (Il Cuore del Sistema)

#### `src/agents/graph.py`
**Ratio**: Definire la topologia del flusso di lavoro. È il "direttore d'orchestra".

*   **Funzione `create_graph()`**
    *   **Descrizione**: Costruisce il `StateGraph`.
    *   **Flusso**:
        1.  `clarification`: Entry point.
        2.  **Conditional Edge**: Se serve chiarimento -> `END` (attendi utente). Altrimenti -> `sql_analyst`.
        3.  **Linear Chain**: `sql_analyst` -> `data_processor` -> `web_researcher` -> `bi_analyst` -> `viz_specialist` -> `chart_builder`.
    *   **Ratio**: Il flusso è prevalentemente lineare per garantire stabilità, ma il check iniziale di chiarimento introduce un loop umano (Human-in-the-loop) fondamentale per gestire ambiguità.

#### `src/agents/clarification_agent.py`
**Ratio**: Prevenire errori a valle risolvendo ambiguità a monte. È meglio chiedere "quale anno?" subito che generare una query sbagliata.

*   **Funzione `run_clarification_agent`**
    *   **Descrizione**: Analizza la query utente rispetto allo schema.
    *   **Logica**: Usa un LLM per identificare termini ambigui o mancanti.
    *   **Ratio**: Include un check sulla `conversation_memory` per non chiedere cose già chieste. Se l'utente ha già detto "anno 2023", l'agente non deve richiederlo.

#### `src/agents/sql_analyst.py`
**Ratio**: Generare SQL sintatticamente corretto e semanticamente valido.

*   **Funzione `run_sql_analyst`**
    *   **Descrizione**: Genera, valida ed esegue SQL.
    *   **Ratio Temperatura 0.1**: Fondamentale per ridurre "allucinazioni" di sintassi.
    *   **Iniezione Contesto**:
        *   *Memoria*: Inserisce il riassunto delle query precedenti.
        *   *RAG*: Inserisce valori dal DB (es. nomi clienti corretti) e esempi few-shot.
    *   **Validazione (`QueryValidator`)**:
        *   **Ratio**: Gli LLM sbagliano spesso i dialetti (es. backticks MySQL su SQL Server). Il validatore corregge questi errori *prima* dell'esecuzione, o chiede all'LLM di rigenerare la query con il messaggio di errore specifico. Questo loop di auto-correzione aumenta drasticamente il tasso di successo.

#### `src/agents/data_processor.py`
**Ratio**: I dati grezzi SQL non sono sempre pronti per la visualizzazione o l'utente.

*   **Funzione `run_data_processor`**
    *   **Descrizione**: Pulisce e trasforma i dati usando Pandas.
    *   **Ratio**:
        *   *Analisi Metadati*: Profila i dati (tipi, null, range) *prima* di agire.
        *   *LLM Decision Maker*: Chiede all'LLM "come trasformare questi dati?". Esempio: se ci sono troppe categorie, l'LLM suggerisce di raggruppare le minori in "Altro".
        *   *Dual Output*: Produce `processed_data` (pulito per grafici, es. senza null) ma mantiene `raw_data` (completo per BI e CSV).

#### `src/agents/web_researcher.py`
**Ratio**: Arricchire i dati interni con contesto esterno (es. inflazione, competitor).

*   **Funzione `run_web_researcher`**
    *   **Descrizione**: Cerca su web se necessario.
    *   **Ratio**: È un agente *condizionale*. L'LLM decide se cercare. Non cerca sempre per risparmiare tempo e costi. Se la query è "fatturato interno", non cerca. Se è "confronta fatturato con inflazione", cerca.

#### `src/agents/bi_analyst.py`
**Ratio**: Trasformare i numeri in narrazione. L'utente vuole insight, non solo tabelle.

*   **Funzione `run_bi_analyst`**
    *   **Descrizione**: Genera commenti narrativi.
    *   **Ratio**: Analizza sia `raw_data` che `web_research_results`. Produce un JSON strutturato (Executive Summary, Key Points) per una visualizzazione UI pulita.
    *   **Web Comparison**: Se `web_researcher` trova dati esterni (es. inflazione), `bi_analyst` li usa per contestualizzare i dati interni (es. "La crescita del 5% è superiore all'inflazione del 2%").

#### `src/agents/viz_specialist.py`
**Ratio**: Separare la decisione ("quale grafico fare") dall'esecuzione ("come scrivere codice Plotly").

*   **Funzione `run_viz_specialist`**
    *   **Descrizione**: Produce un `viz_plan` (JSON).
    *   **Ratio**:
        *   *Analisi Statistica*: Calcola trend, cardinalità e tipi di dato per scegliere il grafico migliore (es. Line per temporali, Bar per categorie).
        *   *Multi-Chart*: Può generare una lista di piani se i dati sono complessi.
        *   *Indipendenza*: Non scrive codice Python, ma specifiche astratte. Questo rende facile cambiare libreria grafica in futuro.

#### `src/agents/chart_builder.py`
**Ratio**: Esecuzione deterministica e sicura della visualizzazione.

*   **Funzione `run_chart_builder`**
    *   **Descrizione**: Converte `viz_plan` in oggetti `plotly.graph_objects.Figure`.
    *   **Ratio**: **Nessun LLM qui**. Scrivere codice grafico con LLM è prono a errori. Usiamo logica Python pura che mappa le specifiche JSON (tipo, assi, colori) in chiamate Plotly. Garantisce che se il piano è valido, il grafico viene generato al 100%.
    *   **Features**: Palette colori professionali, annotazioni automatiche (max/min), layout scuro ottimizzato.

---

### 3.4. Utilities

#### `src/utils/conversation_memory.py`
**Ratio**: Gestire il contesto in una conversazione multi-turno è complesso.

*   **Classe `ConversationMemoryManager`**
    *   **Descrizione**: Gestisce storia, chiarimenti e metriche.
    *   **Ratio**:
        *   *Merge Chiarimenti*: Se l'utente chiarisce "anno=2023" alla query 1, questo deve valere per la query 2.
        *   *Estrazione Metriche*: Se l'utente definisce "Margine = Ricavi - Costi", il sistema lo ricorda.
        *   *Smart Context*: Non passa tutta la chat all'LLM (troppi token), ma un riassunto intelligente delle ultime query e delle definizioni attive.

#### `src/utils/web_search_tool.py`
**Ratio**: Astrazione sui provider di ricerca.

*   **Classe `WebSearchTool`**
    *   **Descrizione**: Wrapper per Tavily e DuckDuckGo.
    *   **Ratio**: Pattern *Fallback*. Prova prima Tavily (migliore per dati strutturati), se fallisce o manca chiave, usa DuckDuckGo (gratis).

#### `src/utils/sql_chain.py`
**Ratio**: Configurazione specifica di LangChain per SQL.

*   **Funzione `create_sql_query_chain`**
    *   **Descrizione**: Crea la chain di generazione.
    *   **Ratio**: Personalizza i prompt per dialetto (MSSQL vs altri) e inietta dinamicamente lo schema filtrato.

---

## 4. Main Entry Point

#### `main.py`
**Ratio**: Orchestrazione del ciclo di vita dell'applicazione Streamlit.

*   **Flusso**:
    1.  **Setup**: Inizializza DB e Grafo (cachati con `@st.cache_resource`).
    2.  **Session State**: Inizializza memoria e variabili di sessione.
    3.  **Sidebar**: Gestisce navigazione e info DB.
    4.  **Chat Loop**:
        *   Cattura input utente.
        *   Esegue il grafo (`graph.stream`).
        *   Gestisce lo streaming degli stati intermedi (feedback visivo "Sto pensando...").
        *   Gestisce l'interruzione per chiarimenti (`clarification_needed`).
        *   Renderizza output finale (Grafici -> CSV -> BI).
        *   Aggiorna la memoria conversazionale.

---

## 5. Conclusioni Architetturali

L'architettura è progettata per essere:
1.  **Resiliente**: Fallback su ogni livello (DB connection, Web Search, Chart generation).
2.  **Deterministica dove serve**: SQL execution e Chart building sono codice, non AI.
3.  **Flessibile dove serve**: Data processing e BI analysis sono AI per adattarsi ai dati.
4.  **User-Centric**: Priorità a velocità, feedback visivo e gestione intelligente del contesto.
