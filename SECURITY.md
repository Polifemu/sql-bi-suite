# Security policy

## Credenziali

- Non committare mai `.env`, token o password. Usa `.env.example` come modello.
- Usa un utente SQL Server di sola lettura, limitato agli schemi necessari.
- Il guard applicativo (`src/sql_guard.py`) è una seconda barriera: non
  sostituisce i permessi del database.
- Se una credenziale viene esposta, revocala immediatamente e ruotala; la sola
  rimozione del file non è sufficiente.

## Dati

Questo repository contiene identificatori e dati di esempio **sintetici**.
Adatta prompt e configurazione al tuo data warehouse senza inserire nomi reali
di server, database, tabelle o persone.
