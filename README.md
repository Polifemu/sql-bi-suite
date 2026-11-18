# SQL AI Assistant

Assistente BI in linguaggio naturale su un data warehouse SQL Server con schema
a stella (`DIM` / `FATTI`). L'app usa LangChain + OpenAI e una UI Streamlit:
l'agente genera ed esegue query SQL, poi la UI mostra tabella, grafico e analisi.

## Funzionalità

- Chat in italiano con memoria della conversazione (ultimi N messaggi).
- Riflessione automatica dello schema `DIM`/`FATTI` e dei campioni di righe.
- **Sola lettura applicata a runtime**: ogni query passa da `src/sql_guard.py`
  prima di raggiungere il database (una sola istruzione `SELECT`/`WITH`, niente
  DML/DDL, `EXEC`, `SELECT INTO`, procedure di sistema, `OPENROWSET`, ecc.).
- Output strutturato: tipo grafico, CSV, configurazione assi e analisi BI.
- Gestione errori con messaggi non sensibili e log lato server.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # poi compila i valori reali
streamlit run main.py
```

Variabili richieste: `MSSQL_HOST`, `MSSQL_DATABASE`, `MSSQL_USERNAME`,
`MSSQL_PASSWORD`, `OPENAI_API_KEY`. Vedi `.env.example` per tutte le opzioni.

## Sicurezza

- Usa un utente SQL Server **di sola lettura** (`db_datareader` sui soli schemi
  necessari). Il guard applicativo è una seconda barriera, non sostituisce i
  permessi del database.
- Non committare mai `.env`. Se una chiave o una password è finita nella storia
  Git, **ruotala subito** e segui `SECURITY.md` (script incluso in
  `scripts/purge-env-history.sh`).
- Le query generate possono contenere dati aziendali: valuta le policy di
  invio dati verso il provider LLM.

## Struttura

```
main.py              # entry point Streamlit
src/config.py        # settings Pydantic (.env con path assoluto)
src/database.py      # engine SQLAlchemy + reflection + SQLDatabase readonly
src/sql_guard.py     # validazione read-only + ReadOnlySQLDatabase
src/agent.py         # costruzione dell'agente LangChain
src/prompts.py       # prompt e contratto di output
src/ui.py            # rendering Streamlit e parsing dei blocchi
tests/               # test unitari (guard, parsing, config)
legacy/              # vecchia dashboard, solo riferimento storico
```

## Test

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

I test non richiedono database né chiavi OpenAI: coprono il guard SQL, il
parsing dell'output e la configurazione.
