# SQL BI Suite (anonimizzata)

Repository unico che raccoglie i progetti SQL/BI come branch separati.
Tutti i dati sensibili sono stati rimossi o sostituiti con valori sintetici:
host, database, schemi, tabelle, colonne, esempi, nomi, email e path locali.

## Branch

| Branch | Progetto |
|---|---|
| `sql-ai` | Assistente SQL + Streamlit (LangChain) |
| `sql-bi` | Assistente SQL + grafici (LangGraph) |
| `sql-bi-docs` | Snapshot documentato di SQL_AI |
| `sql-ai-4-2` | Evoluzione multi-agente con RAG |
| `text-to-sql-bi` | Multi-agente con BI analyst e web research |
| `langchain` | Esperimenti e prompt LangChain |

## Note

- Ogni branch è una storia Git indipendente.
- Le credenziali vanno fornite tramite `.env` locale (mai committato).
- I nomi di schema/tabelle nei prompt sono **sintetici**: adattali al tuo DWH.
