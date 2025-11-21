# Database Optimization for AI Agents (MS SQL Server)

Questa guida fornisce raccomandazioni pratiche per ottimizzare il tuo Data Warehouse su SQL Server (Star Schema) per renderlo "AI-Ready". L'obiettivo è facilitare la comprensione del contesto da parte dell'Agente AI e migliorare le performance delle query generate.

## 1. Semantic Layer & Metadati (Cruciale per l'AI)

L'AI non "vede" i dati come un umano; si basa sui metadati. Se i metadati sono poveri, l'AI "allucina" o genera query errate.

### ✅ Extended Properties (Dizionario Dati Integrato)
Usa le `Extended Properties` di SQL Server per documentare ogni tabella e colonna. L'agente può leggere queste descrizioni per capire il *significato* dei dati.

```sql
-- Esempio: Aggiungere descrizione a una tabella
EXEC sys.sp_addextendedproperty 
    @name = N'MS_Description', 
    @value = N'Contiene i dettagli anagrafici dei clienti attivi e storici.', 
    @level0type = N'SCHEMA', @level0name = N'DIM', 
    @level1type = N'TABLE',  @level1name = N'CUSTOMERS';

-- Esempio: Aggiungere descrizione a una colonna (es. spiegare un codice)
EXEC sys.sp_addextendedproperty 
    @name = N'MS_Description', 
    @value = N'Stato del cliente: A=Attivo, S=Sospeso, C=Cancellato', 
    @level0type = N'SCHEMA', @level0name = N'DIM', 
    @level1type = N'TABLE',  @level1name = N'CUSTOMERS', 
    @level2type = N'COLUMN', @level2name = N'STATO_COD';
```

### ✅ Naming Convention "Parlante"
Anche se hai detto che i campi sono parlanti, assicurati che siano *consistenti*.
- **Evita**: `k_cli`, `imp_tot`, `dt_ins`
- **Usa**: `ClienteKey`, `ImportoTotaleVendita`, `DataInserimento`
- **Prefissi**: Usa prefissi chiari per le chiavi (es. `PK_`, `FK_`) per aiutare l'AI a identificare le relazioni.

## 2. Architettura & Viste Semplificate

L'AI lavora meglio su strutture "piatte" e denormalizzate o su viste che nascondono la complessità tecnica.

### ✅ Viste "AI-Friendly"
Crea un layer di Viste (Schema `AI_VIEW` o simile) sopra il tuo Star Schema.
- **Join Pre-fatte**: Se l'AI chiede spesso "Vendite per Cliente", crea una vista `AI_VIEW.SALES_CUSTOMERS` che ha già la join fatta. Questo riduce drasticamente gli errori di join dell'AI.
- **Calcoli Comuni**: Inserisci le metriche calcolate (es. `Margine %`) direttamente nella vista. Non chiedere all'AI di calcolare `(Prezzo - Costo) / Prezzo` ogni volta.

```sql
CREATE VIEW AI_VIEW.SALES_ANALYSIS AS
SELECT 
    v.DataKey,
    c.NomeCliente,
    p.NomeProdotto,
    v.Quantita,
    v.ImportoVendita,
    (v.ImportoVendita - v.CostoTotale) as Margine,
    CASE WHEN v.ImportoVendita > 1000 THEN 'Alto Valore' ELSE 'Standard' END as FasciaVendita
FROM FATTI.SALES v
JOIN DIM.CUSTOMERS c ON v.ClienteKey = c.ClienteKey
JOIN DIM.PRODOTTI p ON v.ProdottoKey = p.ProdottoKey;
```

## 3. Ottimizzazione Performance (Query Speed)

L'AI aspetta la risposta del DB. Se la query è lenta, l'esperienza utente degrada (timeout).

### ✅ Columnstore Indexes
Per le tabelle dei **FATTI** (che immagino siano grandi), usa i **Clustered Columnstore Indexes**.
- Riducono lo spazio su disco (compressione 10x).
- Velocizzano le aggregazioni (SUM, COUNT, AVG) che l'AI fa spessissimo.

```sql
CREATE CLUSTERED COLUMNSTORE INDEX CCI_SALES 
ON FATTI.SALES;
```

### ✅ Foreign Keys (Vincoli)
Assicurati che tutte le relazioni tra FATTI e DIMENSIONI siano fisicamente definite con `FOREIGN KEY`.
- Anche se non applichi l'integrità referenziale (es. `NOCHECK`), la *presenza* del vincolo aiuta l'optimizer di SQL Server E aiuta l'AI a capire come collegare le tabelle interrogando `INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS`.

## 4. Sicurezza & Governance

### ✅ Utente DB Dedicato a Sola Lettura
Non connettere l'AI come `sa` o admin.
- Crea un utente `AI_Agent_User`.
- Dai permessi `db_datareader` solo sugli schemi necessari (`DIM`, `FATTI` o meglio solo `AI_VIEW`).
- **NEGA** esplicitamente permessi di `DELETE`, `UPDATE`, `DROP`.

```sql
-- Esempio creazione utente limitato
CREATE USER AI_Agent_User FOR LOGIN AI_Agent_Login;
GRANT SELECT ON SCHEMA::AI_VIEW TO AI_Agent_User;
DENY UPDATE, DELETE, INSERT ON SCHEMA::AI_VIEW TO AI_Agent_User;
```

## Checklist Riassuntiva per "AI-Readiness"

1.  [ ] **Documentazione**: Tutte le colonne ambigue hanno `Extended Properties`.
2.  [ ] **Semantica**: I nomi delle colonne sono in linguaggio naturale (Italiano o Inglese, ma coerente).
3.  [ ] **Semplificazione**: Esistono Viste che appiattiscono le relazioni complesse.
4.  [ ] **Performance**: Le tabelle dei Fatti hanno indici Columnstore.
5.  [ ] **Relazioni**: Le Foreign Keys sono definite (anche se non attive) per esplicitare i link.
