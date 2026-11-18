# SQL BI Agent (LangGraph)

Assistente BI su SQL Server: un agente SQL genera ed esegue query in sola
lettura, un secondo agente trasforma i risultati in grafici Plotly. UI Streamlit.

## Architettura

```
Utente -> SQL agent -> Chart agent -> END
            |               |
        sql_answer      charts + explanation
```

- `src/agents/graph.py`: grafo LangGraph e stato condiviso. `messages` usa
  `add_messages` (i nodi appendono, non sovrascrivono); `sql_answer`,
  `explanation` e `charts` sono campi espliciti.
- `src/agents/sql.py`: `create_sql_agent` (LangChain AgentExecutor) con prompt
  che include la cronologia (`chat_history`).
- `src/agents/chart.py`: catena LLM + `JsonOutputParser` -> modello Pydantic
  `PlotlyChart` (`data`, `layout`, `config`).
- `src/database.py`: engine SQLAlchemy, reflection `DIM`/`FATTI`, campioni di
  righe con identificatori quotati.
- `src/sql_guard.py`: **sola lettura applicata a runtime** (una sola istruzione
  `SELECT`/`WITH`, niente DML/DDL, `EXEC`, `SELECT INTO`, `OPENROWSET`, ecc.).

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # compila i valori reali
streamlit run main.py
```

Variabili richieste: `MSSQL_HOST`, `MSSQL_DATABASE`, `MSSQL_USERNAME`,
`MSSQL_PASSWORD`, `OPENAI_API_KEY`. Vedi `.env.example`.

## Sicurezza

- Usa un utente SQL Server di sola lettura (`db_datareader` sui soli schemi
  necessari). Il guard applicativo è una seconda barriera.
- Non committare `.env`; se credenziali sono finite nella storia Git, ruotale e
  ripulisci la storia (`git filter-repo`/BFG).
- I risultati delle query possono contenere dati aziendali: valuta le policy di
  invio al provider LLM.

## Test

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

I test non richiedono database né chiavi OpenAI.

## Documentazione

- `DB_OPTIMIZATION.md`: come rendere il DWH SQL Server "AI-ready".
- `legacy/`: vecchio agente singolo e dashboard storica, solo riferimento.
