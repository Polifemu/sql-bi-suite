# SQL-BI (snapshot documentato)

Questo repository è uno snapshot di **SQL_AI** con documentazione aggiuntiva
(`DOCUMENTAZIONE_CLASSI.md`). La versione mantenuta è:

- https://github.com/your-org/SQL_AI

Le correzioni di sicurezza e qualità di SQL_AI sono state riportate anche qui:

- guard SQL read-only (`src/sql_guard.py`)
- config validata (`src/config.py`)
- memoria conversazione via `chat_history`
- parsing UI/CSV robusto
- test e requisiti pinned

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run main.py
```

## Test

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```
