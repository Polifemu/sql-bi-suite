# Possibili Sviluppi Futuri

Questa cartella contiene codice e componenti che sono stati sviluppati ma non sono attualmente utilizzati nell'architettura attiva. Sono stati spostati qui per mantenere il codebase principale pulito e manutenibile, pur conservando il lavoro svolto per possibili sviluppi futuri.

---

## 📁 Contenuti

### 1. `supervisor.py`
**Stato**: Non utilizzato nell'architettura corrente

**Descrizione**: Un agente Supervisor che era progettato per orchestrare dinamicamente gli altri agenti decidendo quali chiamare in base all'intento dell'utente.

**Funzionalità**:
- Analisi dell'intento dell'utente (necessità di SQL vs necessità di visualizzazione)
- Decisione dinamica su quali agenti attivare
- Pianificazione della visualizzazione ottimale in base alla richiesta

**Perché è stato rimosso**:
L'architettura attuale utilizza un **workflow lineare predeterminato** (Clarification → SQL Analyst → Data Processor → Viz Specialist → Chart Builder) che garantisce:
- **Deterministicità**: Comportamento prevedibile e coerente
- **Debuggabilità**: Facile identificare quale agente ha causato un errore
- **Semplicità**: Meno overhead decisionale

**Possibile utilizzo futuro**:
- Implementare routing intelligente per domande che non richiedono SQL (es. "Cos'è il margine di contribuzione?")
- Ottimizzare il workflow saltando agenti non necessari per query semplici
- Gestire richieste multi-modal (es. "Mostrami i dati E spiegami il trend")

---

### 2. `agent_legacy.py`
**Stato**: Non utilizzato (sostituito da multi-agent graph)

**Descrizione**: L'implementazione originale basata su `create_sql_agent` di LangChain, un singolo agente monolitico con memoria di conversazione.

**Funzionalità**:
- Agente SQL singolo con accesso diretto agli strumenti del database
- Sistema di prompt con placeholder per chat history
- Memory management tramite `MemorySaver`

**Perché è stato rimosso**:
Sostituito dall'architettura multi-agente specializzata che offre:
- **Separazione delle responsabilità**: Ogni agente ha un compito specifico
- **Migliore gestione della visualizzazione**: Agenti dedicati per analisi dati e chart building
- **Controllo granulare**: Possibilità di intervenire in ogni fase del processo

**Possibile utilizzo futuro**:
- Modalità "quick query" per domande semplici senza bisogno di visualizzazioni
- Fallback per query complesse che il multi-agent graph non riesce a gestire
- Testing e benchmark comparativi tra architetture

---

### 3. `prompts_legacy.py`
**Stato**: Prompt non utilizzati nell'architettura corrente

**Contenuto**:
- `SUPERVISOR_PROMPT`: Prompt per l'agente Supervisor
- `SQL_AGENT_PROMPT`: Prompt originale per un agente SQL monolitico con regole di business specifiche
- `CHART_AGENT_PROMPT`: Prompt per un agente di visualizzazione supervisore-based

**Perché sono stati rimossi**:
L'architettura attuale utilizza prompt più specifici per ogni agente:
- `CLARIFICATION_PROMPT`: Per l'agente di chiarimento
- `DATA_PROCESSOR_PROMPT`: Per la pulizia e trasformazione dati
- `VIZ_SPECIALIST_PROMPT`: Per la selezione intelligente del tipo di grafico
- `MSSQL_PROMPT`: Per la generazione SQL dialect-specific

**Possibile utilizzo futuro**:
- Recuperare le regole di business specifiche (es. FATTI tables separation) per integrarle nel sistema attuale
- Riutilizzare la logica di routing intelligente del Supervisor
- Template per nuovi prompt di agenti futuri

---

## 🔄 Come Riutilizzare Questo Codice

### Opzione 1: Architettura Ibrida
Integrare il Supervisor come "router iniziale" prima del workflow lineare:
```
User Query → Supervisor (decide route) → {
  - Simple Query: agent_legacy.py
  - Complex Analysis: Multi-agent graph
}
```

### Opzione 2: Modalità Avanzata
Attivare il Supervisor solo per utenti esperti che vogliono maggiore controllo:
```python
if st.session_state.get('advanced_mode'):
    use_supervisor_routing()
else:
    use_linear_graph()
```

### Opzione 3: A/B Testing
Confrontare le performance dei due approcci su un dataset di test queries.

---

## 📝 Note Tecniche

### Dipendenze Richieste
Se si vuole riattivare questo codice:
- `langchain_openai`
- `langchain_community.agent_toolkits`
- `langgraph.checkpoint.memory`

### Breaking Changes da Considerare
Se il codice viene riattivato, verificare:
1. **Compatibilità con lo stato corrente** (`AgentState` in `src/state.py`)
2. **Integrazione con DatabaseManager** (potrebbe richiedere adattamenti)
3. **Compatibilità con la UI** (`main.py` e `src/ui.py`)

---

## 💡 Idee per Sviluppi Futuri

1. **Supervisor Intelligente**: Usare un LLM più potente per decidere il workflow ottimale
2. **Caching Intelligente**: Riutilizzare i risultati del Supervisor per query simili
3. **Apprendimento**: Far imparare al Supervisor dai successi/fallimenti del workflow lineare
4. **Modalità Conversazionale**: Riattivare la memoria di conversazione per chat multi-turn

---

**Ultima modifica**: 2025-11-27  
**Autore**: Sistema Multi-Agente SQL BI
