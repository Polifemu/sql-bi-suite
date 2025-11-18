import os
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, MetaData, Table, text
from urllib.parse import quote_plus
from typing import List, Dict, Any, Optional, Tuple
import json
from datetime import datetime, timedelta
import hashlib
import pickle
import pandas as pd
from pathlib import Path
import threading
import time

# Carica le variabili d'ambiente
load_dotenv()

# ============================================================================
# CONFIGURAZIONE
# ============================================================================

# Database
HOST = os.getenv("MSSQL_HOST")
PORT = os.getenv("MSSQL_PORT")
DATABASE = os.getenv("MSSQL_DATABASE")
USERNAME = os.getenv("MSSQL_USERNAME")
PASSWORD = os.getenv("MSSQL_PASSWORD")
DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")

# Cache e Export
CACHE_DIR = Path(os.getenv("CACHE_DIR", "./cache"))
EXPORT_DIR = Path(os.getenv("EXPORT_DIR", "./exports"))
MAX_CACHE_SIZE_MB = int(os.getenv("MAX_CACHE_SIZE_MB", "100"))
CACHE_TTL_HOURS = int(os.getenv("CACHE_TTL_HOURS", "24"))
ENABLE_QUERY_CACHING = os.getenv("ENABLE_QUERY_CACHING", "true").lower() == "true"
MAX_CONCURRENT_QUERIES = int(os.getenv("MAX_CONCURRENT_QUERIES", "3"))

# Crea directory
CACHE_DIR.mkdir(exist_ok=True)
EXPORT_DIR.mkdir(exist_ok=True)

if not all([HOST, PORT, DATABASE, USERNAME, PASSWORD]):
    raise ValueError("Imposta tutte le variabili MSSQL nel file .env")

password_escaped = quote_plus(PASSWORD)
driver_escaped = DRIVER.replace(" ", "+")
connection_string = (
    f"mssql+pyodbc://{USERNAME}:{password_escaped}@{HOST}:{PORT}/{DATABASE}"
    f"?driver={driver_escaped}"
)

# ============================================================================
# CLASSE CACHE QUERY
# ============================================================================

class QueryCache:
    """Sistema di caching intelligente per query SQL"""
    
    def __init__(self, cache_dir: Path, ttl_hours: int = 24, max_size_mb: int = 100):
        self.cache_dir = cache_dir
        self.ttl = timedelta(hours=ttl_hours)
        self.max_size_mb = max_size_mb
        self.hits = 0
        self.misses = 0
        self.index_file = cache_dir / "cache_index.json"
        self.index = self._load_index()
        
        # Cleanup thread
        self.cleanup_thread = threading.Thread(target=self._periodic_cleanup, daemon=True)
        self.cleanup_thread.start()
    
    def _load_index(self) -> Dict:
        """Carica l'indice della cache"""
        if self.index_file.exists():
            try:
                with open(self.index_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_index(self):
        """Salva l'indice della cache"""
        with open(self.index_file, 'w') as f:
            json.dump(self.index, f, indent=2)
    
    def _get_query_hash(self, query: str) -> str:
        """Genera hash univoco per la query"""
        return hashlib.md5(query.strip().lower().encode()).hexdigest()
    
    def _get_cache_size_mb(self) -> float:
        """Calcola dimensione totale cache"""
        total_size = 0
        for cache_file in self.cache_dir.glob("*.pkl"):
            total_size += cache_file.stat().st_size
        return total_size / (1024 * 1024)
    
    def get(self, query: str) -> Optional[Tuple[List, List]]:
        """Recupera risultati dalla cache"""
        query_hash = self._get_query_hash(query)
        
        if query_hash not in self.index:
            self.misses += 1
            return None
        
        entry = self.index[query_hash]
        cache_file = self.cache_dir / f"{query_hash}.pkl"
        
        # Verifica TTL
        cached_time = datetime.fromisoformat(entry['timestamp'])
        if datetime.now() - cached_time > self.ttl:
            self.misses += 1
            self._remove_entry(query_hash)
            return None
        
        # Carica dati
        try:
            with open(cache_file, 'rb') as f:
                data = pickle.load(f)
                entry['hits'] += 1
                entry['last_access'] = datetime.now().isoformat()
                self._save_index()
                self.hits += 1
                return data
        except:
            self.misses += 1
            self._remove_entry(query_hash)
            return None
    
    def set(self, query: str, columns: List, rows: List):
        """Salva risultati in cache"""
        # Verifica dimensione cache
        if self._get_cache_size_mb() > self.max_size_mb:
            self._evict_lru()
        
        query_hash = self._get_query_hash(query)
        cache_file = self.cache_dir / f"{query_hash}.pkl"
        
        # Salva dati
        with open(cache_file, 'wb') as f:
            pickle.dump((columns, rows), f)
        
        # Aggiorna indice
        self.index[query_hash] = {
            'query': query[:200],
            'timestamp': datetime.now().isoformat(),
            'last_access': datetime.now().isoformat(),
            'hits': 0,
            'size_kb': cache_file.stat().st_size / 1024
        }
        self._save_index()
    
    def _remove_entry(self, query_hash: str):
        """Rimuove entry dalla cache"""
        cache_file = self.cache_dir / f"{query_hash}.pkl"
        if cache_file.exists():
            cache_file.unlink()
        if query_hash in self.index:
            del self.index[query_hash]
            self._save_index()
    
    def _evict_lru(self):
        """Rimuove entry meno recentemente usate"""
        if not self.index:
            return
        
        # Ordina per ultimo accesso
        sorted_entries = sorted(
            self.index.items(),
            key=lambda x: x[1].get('last_access', ''),
            reverse=False
        )
        
        # Rimuovi 20% delle entry più vecchie
        num_to_remove = max(1, len(sorted_entries) // 5)
        for query_hash, _ in sorted_entries[:num_to_remove]:
            self._remove_entry(query_hash)
    
    def _periodic_cleanup(self):
        """Cleanup periodico della cache"""
        while True:
            time.sleep(3600)  # Ogni ora
            self._cleanup_expired()
    
    def _cleanup_expired(self):
        """Rimuove entry scadute"""
        now = datetime.now()
        expired = []
        
        for query_hash, entry in self.index.items():
            cached_time = datetime.fromisoformat(entry['timestamp'])
            if now - cached_time > self.ttl:
                expired.append(query_hash)
        
        for query_hash in expired:
            self._remove_entry(query_hash)
    
    def get_stats(self) -> Dict:
        """Statistiche cache"""
        total_requests = self.hits + self.misses
        hit_rate = (self.hits / total_requests * 100) if total_requests > 0 else 0
        
        return {
            'hits': self.hits,
            'misses': self.misses,
            'hit_rate': f"{hit_rate:.1f}%",
            'entries': len(self.index),
            'size_mb': f"{self._get_cache_size_mb():.2f}",
            'max_size_mb': self.max_size_mb
        }
    
    def clear(self):
        """Pulisce tutta la cache"""
        for cache_file in self.cache_dir.glob("*.pkl"):
            cache_file.unlink()
        self.index = {}
        self._save_index()
        self.hits = 0
        self.misses = 0

# ============================================================================
# CLASSE EXPORT MANAGER
# ============================================================================

class ExportManager:
    """Gestisce export dei risultati in vari formati"""
    
    def __init__(self, export_dir: Path):
        self.export_dir = export_dir
        self.export_history = []
    
    def export_to_csv(self, data: pd.DataFrame, name: str = None) -> str:
        """Export in CSV"""
        if name is None:
            name = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        filepath = self.export_dir / f"{name}.csv"
        data.to_csv(filepath, index=False, encoding='utf-8-sig')
        
        self._add_to_history('csv', filepath, len(data))
        return str(filepath)
    
    def export_to_excel(self, data: pd.DataFrame, name: str = None, 
                        sheet_name: str = "Data") -> str:
        """Export in Excel con formattazione"""
        if name is None:
            name = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        filepath = self.export_dir / f"{name}.xlsx"
        
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            data.to_excel(writer, sheet_name=sheet_name, index=False)
            
            # Formattazione base
            workbook = writer.book
            worksheet = writer.sheets[sheet_name]
            
            # Auto-width colonne
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        self._add_to_history('excel', filepath, len(data))
        return str(filepath)
    
    def export_to_json(self, data: pd.DataFrame, name: str = None) -> str:
        """Export in JSON"""
        if name is None:
            name = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        filepath = self.export_dir / f"{name}.json"
        data.to_json(filepath, orient='records', indent=2, force_ascii=False)
        
        self._add_to_history('json', filepath, len(data))
        return str(filepath)
    
    def export_multi_sheet_excel(self, datasets: Dict[str, pd.DataFrame], 
                                  name: str = None) -> str:
        """Export multiplo in Excel con sheet separate"""
        if name is None:
            name = f"export_multi_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        filepath = self.export_dir / f"{name}.xlsx"
        
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            for sheet_name, data in datasets.items():
                data.to_excel(writer, sheet_name=sheet_name[:31], index=False)
        
        total_rows = sum(len(df) for df in datasets.values())
        self._add_to_history('excel_multi', filepath, total_rows)
        return str(filepath)
    
    def _add_to_history(self, export_type: str, filepath: Path, row_count: int):
        """Traccia export nella cronologia"""
        self.export_history.append({
            'type': export_type,
            'filepath': str(filepath),
            'rows': row_count,
            'timestamp': datetime.now().isoformat(),
            'size_kb': filepath.stat().st_size / 1024
        })
    
    def get_history(self, last_n: int = 10) -> List[Dict]:
        """Ottieni cronologia export"""
        return self.export_history[-last_n:]
    
    def cleanup_old_exports(self, days: int = 7):
        """Rimuovi export più vecchi di N giorni"""
        cutoff = datetime.now() - timedelta(days=days)
        removed = 0
        
        for export_file in self.export_dir.glob("*"):
            if export_file.is_file():
                file_time = datetime.fromtimestamp(export_file.stat().st_mtime)
                if file_time < cutoff:
                    export_file.unlink()
                    removed += 1
        
        return removed

# ============================================================================
# MEMORIA CONVERSAZIONALE AVANZATA
# ============================================================================

class EnhancedConversationMemory:
    """Gestisce la memoria conversazionale con context awareness"""
    
    def __init__(self, max_history: int = 15):
        self.max_history = max_history
        self.conversations: Dict[str, List[Dict]] = {}
        self.query_results: Dict[str, List[Any]] = {}
        self.metadata: Dict[str, Dict] = {}
    
    def add_message(self, session_id: str, role: str, content: str, 
                    query: Optional[str] = None, result: Optional[Any] = None):
        """Aggiunge un messaggio alla cronologia"""
        if session_id not in self.conversations:
            self.conversations[session_id] = []
            self.query_results[session_id] = []
            self.metadata[session_id] = {
                'created_at': datetime.now().isoformat(),
                'query_count': 0
            }
        
        message = {
            'role': role,
            'content': content,
            'timestamp': datetime.now().isoformat()
        }
        
        if query:
            message['query'] = query
            self.metadata[session_id]['query_count'] += 1
        
        if result is not None:
            message['result_preview'] = str(result)[:200]
            self.query_results[session_id].append(result)
        
        self.conversations[session_id].append(message)
        
        if len(self.conversations[session_id]) > self.max_history * 2:
            self.conversations[session_id] = self.conversations[session_id][-self.max_history * 2:]
            self.query_results[session_id] = self.query_results[session_id][-self.max_history:]
    
    def get_context(self, session_id: str, last_n: int = 5) -> str:
        """Recupera il contesto della conversazione"""
        if session_id not in self.conversations:
            return ""
        
        recent_messages = self.conversations[session_id][-last_n * 2:]
        
        context_parts = ["Cronologia conversazione recente:"]
        for msg in recent_messages:
            role_label = "Utente" if msg['role'] == 'user' else "Assistente"
            context_parts.append(f"{role_label}: {msg['content']}")
            if 'query' in msg:
                context_parts.append(f"  Query SQL: {msg['query']}")
        
        return "\n".join(context_parts)
    
    def get_previous_queries(self, session_id: str, n: int = 3) -> List[str]:
        """Recupera le ultime N query eseguite"""
        if session_id not in self.conversations:
            return []
        
        queries = []
        for msg in reversed(self.conversations[session_id]):
            if 'query' in msg:
                queries.append(msg['query'])
                if len(queries) >= n:
                    break
        
        return list(reversed(queries))
    
    def get_last_result(self, session_id: str) -> Optional[Any]:
        """Recupera l'ultimo risultato"""
        if session_id in self.query_results and self.query_results[session_id]:
            return self.query_results[session_id][-1]
        return None
    
    def clear_session(self, session_id: str):
        """Pulisce una sessione specifica"""
        if session_id in self.conversations:
            del self.conversations[session_id]
            del self.query_results[session_id]
            del self.metadata[session_id]
    
    def get_stats(self, session_id: str) -> Dict:
        """Statistiche della sessione"""
        if session_id not in self.metadata:
            return {}
        
        return {
            'messages': len(self.conversations.get(session_id, [])),
            'queries': self.metadata[session_id]['query_count'],
            'created_at': self.metadata[session_id]['created_at']
        }

# ============================================================================
# QUERY PROCESSOR CON CACHE
# ============================================================================

class MultiQueryProcessor:
    """Gestisce l'esecuzione di query multiple con caching"""
    
    def __init__(self, db: SQLDatabase, engine, cache: Optional[QueryCache] = None):
        self.db = db
        self.engine = engine
        self.cache = cache
        self.last_results: List[pd.DataFrame] = []
    
    def execute_query_with_cache(self, query: str) -> Tuple[List, List]:
        """Esegue query con supporto cache"""
        # Controlla cache
        if self.cache and ENABLE_QUERY_CACHING:
            cached = self.cache.get(query)
            if cached:
                print("   ⚡ Risultato da cache")
                return cached
        
        # Esegui query
        with self.engine.connect() as conn:
            result = conn.execute(text(query))
            columns = list(result.keys())
            rows = result.fetchall()
            
            # Salva in cache
            if self.cache and ENABLE_QUERY_CACHING:
                self.cache.set(query, columns, rows)
            
            return columns, rows
    
    def execute_queries(self, queries: List[str]) -> List[Dict[str, Any]]:
        """Esegue multiple query"""
        results = []
        self.last_results = []
        
        for idx, query in enumerate(queries):
            try:
                columns, rows = self.execute_query_with_cache(query)
                
                # Converti in DataFrame
                df = pd.DataFrame(rows, columns=columns)
                self.last_results.append(df)
                
                results.append({
                    'query_index': idx + 1,
                    'query': query,
                    'success': True,
                    'dataframe': df,
                    'row_count': len(rows)
                })
            except Exception as e:
                results.append({
                    'query_index': idx + 1,
                    'query': query,
                    'success': False,
                    'error': str(e)
                })
        
        return results
    
    def get_last_dataframes(self) -> List[pd.DataFrame]:
        """Recupera gli ultimi DataFrame generati"""
        return self.last_results

# ============================================================================
# SETUP DATABASE
# ============================================================================

print("🔌 Connessione al database...")
engine = create_engine(connection_string)

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT DISTINCT t.TABLE_SCHEMA, t.TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES t
        WHERE t.TABLE_TYPE = 'BASE TABLE'
          AND t.TABLE_SCHEMA IN ('DIM', 'FATTI')
          AND t.TABLE_NAME <> 'sysdiagrams'
        ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
    """))
    all_tables = [(row[0], row[1]) for row in result]

print(f"✅ Trovate {len(all_tables)} tabelle")

metadata = MetaData()
for schema_name, table_name in all_tables:
    try:
        Table(table_name, metadata, autoload_with=engine, schema=schema_name)
    except Exception as e:
        print(f"⚠️ {schema_name}.{table_name}: {e}")

db = SQLDatabase(engine=engine, metadata=metadata, view_support=True, sample_rows_in_table_info=5)

table_list = list(metadata.tables.keys())
db.get_usable_table_names = lambda: table_list

def fixed_get_table_info(table_names=None):
    if table_names is None:
        table_names = table_list
    if isinstance(table_names, str):
        table_names = [t.strip() for t in table_names.split(',')]
    
    info_parts = []
    for table_name in table_names:
        table_name = table_name.strip()
        if table_name in metadata.tables:
            table = metadata.tables[table_name]
            create_table = f"\nCREATE TABLE {table_name} (\n"
            columns = []
            for column in table.columns:
                col_info = f"  {column.name} {column.type}"
                if not column.nullable:
                    col_info += " NOT NULL"
                if column.primary_key:
                    col_info += " PRIMARY KEY"
                columns.append(col_info)
            create_table += ",\n".join(columns) + "\n)"
            
            try:
                with engine.connect() as conn:
                    sample_query = text(f"SELECT TOP 5 * FROM {table_name}")
                    result = conn.execute(sample_query)
                    rows = result.fetchall()
                    if rows:
                        create_table += f"\n\n/*\n{len(rows)} rows from {table_name}:\n"
                        for row in rows:
                            create_table += str(tuple(row)) + "\n"
                        create_table += "*/"
            except Exception as e:
                create_table += f"\n/* Error fetching samples: {e} */"
            
            info_parts.append(create_table)
    
    return "\n\n".join(info_parts)

db.get_table_info = fixed_get_table_info

# ============================================================================
# INIZIALIZZA COMPONENTI
# ============================================================================

print("\n🚀 Inizializzazione componenti...")

# Cache
query_cache = QueryCache(CACHE_DIR, CACHE_TTL_HOURS, MAX_CACHE_SIZE_MB)
print(f"✅ Cache attiva: {CACHE_DIR} (TTL: {CACHE_TTL_HOURS}h, Max: {MAX_CACHE_SIZE_MB}MB)")

# Export
export_manager = ExportManager(EXPORT_DIR)
print(f"✅ Export manager: {EXPORT_DIR}")

# Memoria
enhanced_memory = EnhancedConversationMemory(max_history=15)
print("✅ Memoria conversazionale avanzata")

# Query processor
multi_query_processor = MultiQueryProcessor(db, engine, query_cache)
print("✅ Query processor con cache")

# LLM e Agente
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("Aggiungi OPENAI_API_KEY al file .env")

llm = ChatOpenAI(model="gpt-4", temperature=0, openai_api_key=OPENAI_API_KEY)

custom_prefix = """
Sei un agente BI SQL avanzato con capacità di caching, export e memoria conversazionale.

FUNZIONALITÀ:
- Query con cache automatico per performance
- Export risultati in CSV/Excel/JSON
- Memoria conversazionale completa

CONTESTO: {conversation_context}
QUERY PRECEDENTI: {previous_queries}
"""

memory = MemorySaver()
agent_executor = create_sql_agent(
    llm=llm, db=db, verbose=True, agent_type="openai-tools",
    prefix=custom_prefix, handle_parsing_errors=True, checkpointer=memory
)

print("\n✅ Sistema completo pronto!\n" + "="*60)

# ============================================================================
# FUNZIONI HELPER
# ============================================================================

def show_help():
    print("""
╔════════════════════════════════════════════════════════════╗
║                  COMANDI DISPONIBILI                        ║
╠════════════════════════════════════════════════════════════╣
║ SISTEMA                                                     ║
║  exit/quit     - Esci                                      ║
║  help          - Mostra aiuto                              ║
║  clear         - Pulisci schermo                           ║
╠════════════════════════════════════════════════════════════╣
║ DATABASE                                                    ║
║  tabelle       - Lista tabelle                             ║
║  schema [TAB]  - Struttura tabella                         ║
╠════════════════════════════════════════════════════════════╣
║ MEMORIA                                                     ║
║  storia        - Cronologia conversazione                  ║
║  stats         - Statistiche sessione                      ║
║  nuova         - Nuova sessione                            ║
╠════════════════════════════════════════════════════════════╣
║ CACHE                                                       ║
║  cache stats   - Statistiche cache                         ║
║  cache clear   - Pulisci cache                             ║
╠════════════════════════════════════════════════════════════╣
║ EXPORT (usa dopo una query)                                ║
║  export csv [nome]   - Esporta in CSV                      ║
║  export excel [nome] - Esporta in Excel                    ║
║  export json [nome]  - Esporta in JSON                     ║
║  exports             - Cronologia export                   ║
╚════════════════════════════════════════════════════════════╝
""")

def handle_export_command(cmd: str, processor: MultiQueryProcessor, 
                         export_mgr: ExportManager) -> bool:
    """Gestisce comandi di export"""
    parts = cmd.split()
    
    if len(parts) < 2:
        print("❌ Uso: export <csv|excel|json> [nome]")
        return True
    
    export_type = parts[1].lower()
    name = parts[2] if len(parts) > 2 else None
    
    # Recupera ultimi risultati
    dataframes = processor.get_last_dataframes()
    
    if not dataframes:
        print("❌ Nessun risultato da esportare. Esegui prima una query!")
        return True
    
    try:
        if len(dataframes) == 1:
            df = dataframes[0]
            
            if export_type == 'csv':
                filepath = export_mgr.export_to_csv(df, name)
            elif export_type == 'excel':
                filepath = export_mgr.export_to_excel(df, name)
            elif export_type == 'json':
                filepath = export_mgr.export_to_json(df, name)
            else:
                print(f"❌ Formato non supportato: {export_type}")
                return True
            
            print(f"✅ Export completato: {filepath}")
            print(f"   Righe esportate: {len(df)}")
        else:
            # Multiple query -> multi-sheet Excel
            datasets = {f"Query_{i+1}": df for i, df in enumerate(dataframes)}
            filepath = export_mgr.export_multi_sheet_excel(datasets, name)
            print(f"✅ Export multi-sheet completato: {filepath}")
            print(f"   Sheet: {len(datasets)}, Righe totali: {sum(len(df) for df in dataframes)}")
    
    except Exception as e:
        print(f"❌ Errore export: {e}")
    
    return True

# ============================================================================
# LOOP INTERATTIVO
# ============================================================================

print("\n🤖 SQL Agent Avanzato con Cache, Export e Memoria!")
show_help()

session_id = "main_session"
session_counter = 1

while True:
    try:
        domanda = input("\n💬 Tu: ").strip()
        
        if not domanda:
            continue
        
        # Comandi di sistema
        if domanda.lower() in ['exit', 'quit', 'esci']:
            print("\n📊 Statistiche finali:")
            print(f"Cache: {query_cache.get_stats()}")
            print(f"Export: {len(export_manager.get_history())} file creati")
            print("\n👋 Arrivederci!")
            break
        
        if domanda.lower() == 'help':
            show_help()
            continue
        
        if domanda.lower() == 'clear':
            os.system('cls' if os.name == 'nt' else 'clear')
            continue
        
        # Cache
        if domanda.lower() == 'cache stats':
            stats = query_cache.get_stats()
            print("\n📊 Statistiche Cache:")
            for key, value in stats.items():
                print(f"   {key}: {value}")
            continue
        
        if domanda.lower() == 'cache clear':
            query_cache.clear()
            print("✅ Cache pulita!")
            continue
        
        # Export
        if domanda.lower().startswith('export '):
            handle_export_command(domanda, multi_query_processor, export_manager)
            continue
        
        if domanda.lower() == 'exports':
            history = export_manager.get_history()
            print("\n📁 Cronologia Export:")
            for exp in history:
                print(f"   {exp['timestamp'][:19]} | {exp['type']:10} | {exp['rows']:5} righe | {exp['size_kb']:.1f} KB")
            continue
        
        # Memoria
        if domanda.lower() == 'stats':
            stats = enhanced_memory.get_stats(session_id)
            cache_stats = query_cache.get_stats()
            print(f"\n📊 Statistiche:")
            print(f"   Sessione: {stats}")
            print(f"   Cache: {cache_stats}")
            continue
        
        if domanda.lower() == 'storia':
            context = enhanced_memory.get_context(session_id, last_n=10)
            print(f"\n📜 Cronologia:\n{context}\n")
            continue
        
        if domanda.lower() == 'nuova':
            session_counter += 1
            session_id = f"session_{session_counter}"
            print(f"\n🆕 Nuova sessione avviata! (ID: {session_id})")
            continue
        
        # Database
        if domanda.lower() == 'tabelle':
            tabelle = db.get_usable_table_names()
            print("\n📊 Tabelle disponibili:")
            dim_tables = [t for t in tabelle if 'DIM' in t.upper()]
            fatti_tables = [t for t in tabelle if 'FATTI' in t.upper()]
            
            if dim_tables:
                print("\n  📁 Schema DIM:")
                for t in dim_tables[:15]:
                    print(f"     • {t}")
            if fatti_tables:
                print("\n  📈 Schema FATTI:")
                for t in fatti_tables:
                    print(f"     • {t}")
            print(f"\n  Totale: {len(tabelle)} tabelle")
            continue
        
        if domanda.lower().startswith('schema '):
            table_name = domanda[7:].strip()
            try:
                print(f"\n🔍 Struttura di {table_name}:")
                print(db.get_table_info([table_name]))
            except Exception as e:
                print(f"❌ Errore: {e}")
            continue
        
        # Query normale
        enhanced_memory.add_message(session_id, 'user', domanda)
        
        print("\n🔄 Elaborazione...")
        
        conversation_context = enhanced_memory.get_context(session_id, last_n=3)
        previous_queries = enhanced_memory.get_previous_queries(session_id, n=3)
        
        enriched_prefix = custom_prefix.format(
            conversation_context=conversation_context if conversation_context else "Nessuna cronologia",
            previous_queries="\n".join(previous_queries) if previous_queries else "Nessuna query precedente"
        )
        
        config = {"configurable": {"thread_id": session_id}}
        
        risposta = agent_executor.invoke({"input": domanda}, config=config)
        
        enhanced_memory.add_message(session_id, 'assistant', risposta['output'])
        
        print("\n" + "="*60)
        print("🤖 Risposta:")
        print(risposta['output'])
        print("="*60)
        
        # Mostra hint export
        if multi_query_processor.last_results:
            print("\n💡 Suggerimento: Usa 'export csv/excel/json [nome]' per esportare")
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Interruzione")
        break
    except Exception as e:
        print(f"\n❌ Errore: {e}")