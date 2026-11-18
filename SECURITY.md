# Security policy

## Credenziali

- Non committare mai `.env`, token o password. Usa `.env.example` come modello.
- Usa un utente SQL Server di sola lettura, limitato agli schemi necessari.
- Il guard applicativo (`src/sql_guard.py`) è una seconda barriera: non
  sostituisce i permessi del database.

## Incidente: `.env` nella storia Git

Il primo commit (`8a675b4`) contiene un file `.env` con credenziali reali; il
commit successivo (`4810504`) lo ha rimosso solo dall'HEAD, non dalla storia.

Procedura obbligatoria:

1. **Revocare la API key OpenAI** e **cambiare la password MSSQL**.
2. Verificare che nessun altro servizio usi quelle credenziali.
3. Da un clone pulito, eseguire:

```bash
./scripts/purge-env-history.sh
```

Lo script usa `git filter-repo` per rimuovere `.env` da tutta la storia e
force-pusha i ref. Dopo la riscrittura:

- tutti i collaboratori devono ri-clonare il repository;
- i branch/PR basati sulla vecchia storia vanno rebasati o ricreati;
- GitHub può conservare oggetti in cache: se necessario, chiedere la purge al
  supporto GitHub.

La rotazione delle credenziali è indispensabile: riscrivere la storia non
annulla un'esposizione già avvenuta.
