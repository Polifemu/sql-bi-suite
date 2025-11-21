# SQL BI Agent

Un assistente AI professionale per Business Intelligence su SQL Server.

## 🚀 Caratteristiche
- **Interfaccia Chat**: Interroga il tuo database in linguaggio naturale.
- **AI-Powered**: Utilizza OpenAI GPT-4o per generare query SQL complesse.
- **Sicuro**: Connessione in sola lettura (consigliata) e gestione sicura delle credenziali.
- **Robustezza**: Gestione errori, logging e configurazione validata.

## 🛠️ Installazione

1. **Clona il repository**
2. **Crea un virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Mac/Linux
   # venv\Scripts\activate  # Windows
   ```
3. **Installa le dipendenze**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configura l'ambiente**
   Crea un file `.env` nella root del progetto (vedi `.env.example` se disponibile) con:
   ```env
   MSSQL_HOST=tuo_host
   MSSQL_PORT=1433
   MSSQL_DATABASE=tuo_db
   MSSQL_USERNAME=tuo_user
   MSSQL_PASSWORD=tua_password
   OPENAI_API_KEY=sk-...
   ```

## 🏃‍♂️ Utilizzo

### Avviare l'applicazione
```bash
streamlit run main.py
```

### Utility Scripts
Per testare la connessione o l'API:
```bash
python utility.py
```

## 🏗️ Architettura
- `src/`: Package principale
  - `agent.py`: Logica dell'agente AI (LangChain/LangGraph)
  - `database.py`: Gestione connessione DB (SQLAlchemy)
  - `config.py`: Gestione configurazione (Pydantic)
  - `ui.py`: Componenti interfaccia Streamlit
- `tests/`: Unit tests

## 📚 Ottimizzazione Database
Vedi [DB_OPTIMIZATION.md](DB_OPTIMIZATION.md) per una guida su come rendere il tuo SQL Server "AI-Ready".
