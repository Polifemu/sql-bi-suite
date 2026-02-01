"""
Utility Scripts per SQL BI Assistant
Contiene script di manutenzione, testing e amministrazione
"""

import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
import json
from dotenv import load_dotenv

load_dotenv()

# ============================================================================
# TEST CONNESSIONE DATABASE
# ============================================================================

def test_database_connection():
    """Testa la connessione al database SQL Server"""
    print("\n🔍 Test Connessione Database...")
    
    try:
        import pyodbc
        from urllib.parse import quote_plus
        
        HOST = os.getenv("MSSQL_HOST")
        PORT = os.getenv("MSSQL_PORT")
        DATABASE = os.getenv("MSSQL_DATABASE")
        USERNAME = os.getenv("MSSQL_USERNAME")
        PASSWORD = os.getenv("MSSQL_PASSWORD")
        DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")
        
        if not all([HOST, PORT, DATABASE, USERNAME, PASSWORD]):
            print("❌ Variabili d'ambiente mancanti!")
            return False
        
        conn_str = (
            f"DRIVER={{{DRIVER}}};"
            f"SERVER={HOST},{PORT};"
            f"DATABASE={DATABASE};"
            f"UID={USERNAME};"
            f"PWD={PASSWORD}"
        )
        
        conn = pyodbc.connect(conn_str, timeout=10)
        cursor = conn.cursor()
        
        # Test query
        cursor.execute("SELECT @@VERSION")
        version = cursor.fetchone()[0]
        
        cursor.execute("SELECT DB_NAME()")
        db_name = cursor.fetchone()[0]
        
        print(f"✅ Connessione riuscita!")
        print(f"   Database: {db_name}")
        print(f"   Versione: {version[:50]}...")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Errore connessione: {e}")
        return False

# ============================================================================
# TEST API OPENAI
# ============================================================================

def test_openai_api():
    """Testa la connessione all'API OpenAI"""
    print("\n🔍 Test API OpenAI...")
    
    try:
        from langchain_openai import ChatOpenAI
        
        api_key = os.getenv("OPENAI_API_KEY")
        
        if not api_key:
            print("❌ OPENAI_API_KEY non trovata nel .env")
            return False
        
        print(f"   API Key: {api_key[:10]}...{api_key[-4:]}")
        
        llm = ChatOpenAI(
            model="gpt-4",
            temperature=0,
            openai_api_key=api_key,
            timeout=10
        )
        
        response = llm.invoke("Dimmi solo 'OK' se funzioni")
        
        print(f"✅ API OpenAI funzionante!")
        print(f"   Risposta: {response.content}")
        
        return True
        
    except Exception as e:
        print(f"❌ Errore API: {e}")
        return False

# ============================================================================
# ANALISI CACHE
# ============================================================================

def analyze_cache():
    """Analizza e mostra statistiche dettagliate della cache"""
    print("\n📊 Analisi Cache...")
    
    try:
        from ClaudeAI_Enhanced import query_cache, CACHE_DIR
        
        stats = query_cache.get_stats()
        
        print(f"\n📈 Statistiche Generali:")
        print(f"   Entries: {stats['entries']}")
        print(f"   Hit Rate: {stats['hit_rate']}")
        print(f"   Size: {stats['size_mb']} / {stats['max_size_mb']} MB")
        
        # Analisi index
        if query_cache.index:
            print(f"\n🔍 Top 5 Query più Utilizzate:")
            sorted_queries = sorted(
                query_cache.index.items(),
                key=lambda x: x[1].get('hits', 0),
                reverse=True
            )
            
            for idx, (hash_key, entry) in enumerate(sorted_queries[:5], 1):
                query_preview = entry['query'][:60] + "..." if len(entry['query']) > 60 else entry['query']
                print(f"   {idx}. Hits: {entry['hits']:3d} | {query_preview}")
            
            # Query più vecchie
            print(f"\n🕐 Query più Vecchie:")
            oldest = sorted(
                query_cache.index.items(),
                key=lambda x: x[1].get('timestamp', ''),
                reverse=False
            )
            
            for idx, (hash_key, entry) in enumerate(oldest[:3], 1):
                age_hours = (datetime.now() - datetime.fromisoformat(entry['timestamp'])).total_seconds() / 3600
                query_preview = entry['query'][:60] + "..."
                print(f"   {idx}. Età: {age_hours:.1f}h | {query_preview}")
        
        return True
        
    except Exception as e:
        print(f"❌ Errore: {e}")
        return False

# ============================================================================
# PULIZIA COMPLETA
# ============================================================================

def full_cleanup(confirm=False):
    """Pulizia completa di cache ed export"""
    print("\n🗑️  Pulizia Completa Sistema...")
    
    if not confirm:
        response = input("\n⚠️  Questo eliminerà TUTTA la cache e TUTTI gli export. Continuare? (yes/no): ")
        if response.lower() != 'yes':
            print("❌ Operazione annullata")
            return False
    
    try:
        from ClaudeAI_Enhanced import query_cache, export_manager, CACHE_DIR, EXPORT_DIR
        
        # Pulisci cache
        print("\n🧹 Pulizia cache...")
        initial_cache_size = query_cache._get_cache_size_mb()
        query_cache.clear()
        print(f"   ✅ Liberati {initial_cache_size:.2f} MB")
        
        # Pulisci export
        print("\n🧹 Pulizia export...")
        removed = 0
        for export_file in EXPORT_DIR.glob("*"):
            if export_file.is_file():
                export_file.unlink()
                removed += 1
        print(f"   ✅ Rimossi {removed} file")
        
        # Pulisci memoria sessioni
        print("\n🧹 Pulizia memoria sessioni...")
        from ClaudeAI_Enhanced import enhanced_memory
        sessions = list(enhanced_memory.conversations.keys())
        for session_id in sessions:
            enhanced_memory.clear_session(session_id)
        print(f"   ✅ Pulite {len(sessions)} sessioni")
        
        print("\n✅ Pulizia completata con successo!")
        return True
        
    except Exception as e:
        print(f"❌ Errore durante pulizia: {e}")
        return False

# ============================================================================
# BENCHMARK PERFORMANCE
# ============================================================================

def benchmark_queries():
    """Esegue benchmark delle query con e senza cache"""
    print("\n⚡ Benchmark Performance...")
    
    try:
        from ClaudeAI_Enhanced import multi_query_processor, query_cache
        import time
        
        test_queries = [
            "SELECT TOP 100 * FROM DIM.CUSTOMERS",
            "SELECT COUNT(*) FROM FATTI.SALES",
            "SELECT TOP 50 * FROM DIM.PRODOTTI"
        ]
        
        print("\n🔄 Test senza cache...")
        query_cache.clear()
        
        times_no_cache = []
        for query in test_queries:
            start = time.time()
            multi_query_processor.execute_query_with_cache(query)
            elapsed = time.time() - start
            times_no_cache.append(elapsed)
            print(f"   {query[:50]}... : {elapsed:.3f}s")
        
        print("\n⚡ Test con cache...")
        times_with_cache = []
        for query in test_queries:
            start = time.time()
            multi_query_processor.execute_query_with_cache(query)
            elapsed = time.time() - start
            times_with_cache.append(elapsed)
            print(f"   {query[:50]}... : {elapsed:.3f}s")
        
        avg_no_cache = sum(times_no_cache) / len(times_no_cache)
        avg_with_cache = sum(times_with_cache) / len(times_with_cache)
        speedup = avg_no_cache / avg_with_cache if avg_with_cache > 0 else 0
        
        print(f"\n📊 Risultati:")
        print(f"   Tempo medio senza cache: {avg_no_cache:.3f}s")
        print(f"   Tempo medio con cache:   {avg_with_cache:.3f}s")
        print(f"   Speedup:                 {speedup:.2f}x")
        
        return True
        
    except Exception as e:
        print(f"❌ Errore benchmark: {e}")
        return False

# ============================================================================
# BACKUP CONFIGURAZIONE
# ============================================================================

def backup_configuration():
    """Crea backup della configurazione corrente"""
    print("\n💾 Backup Configurazione...")
    
    try:
        from ClaudeAI_Enhanced import query_cache, CACHE_DIR, EXPORT_DIR
        
        backup_data = {
            'timestamp': datetime.now().isoformat(),
            'cache_stats': query_cache.get_stats(),
            'cache_index': query_cache.index,
            'env_vars': {
                'ENABLE_QUERY_CACHING': os.getenv('ENABLE_QUERY_CACHING'),
                'CACHE_TTL_HOURS': os.getenv('CACHE_TTL_HOURS'),
                'MAX_CACHE_SIZE_MB': os.getenv('MAX_CACHE_SIZE_MB'),
                'DATABASE': os.getenv('MSSQL_DATABASE'),
            }
        }
        
        backup_file = Path("./backup") / f"config_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        backup_file.parent.mkdir(exist_ok=True)
        
        with open(backup_file, 'w') as f:
            json.dump(backup_data, f, indent=2)
        
        print(f"✅ Backup salvato: {backup_file}")
        print(f"   Dimensione: {backup_file.stat().st_size / 1024:.2f} KB")
        
        return True
        
    except Exception as e:
        print(f"❌ Errore backup: {e}")
        return False

# ============================================================================
# REPORT STATO SISTEMA
# ============================================================================

def system_status_report():
    """Genera report completo dello stato del sistema"""
    print("\n" + "="*60)
    print("📋 REPORT STATO SISTEMA")
    print("="*60)
    
    try:
        from ClaudeAI_Enhanced import (
            query_cache, export_manager, enhanced_memory,
            table_list, CACHE_DIR, EXPORT_DIR
        )
        
        # Database
        print("\n🗄️  DATABASE:")
        print(f"   Host: {os.getenv('MSSQL_HOST')}")
        print(f"   Database: {os.getenv('MSSQL_DATABASE')}")
        print(f"   Tabelle: {len(table_list)}")
        dim_count = len([t for t in table_list if 'DIM' in t.upper()])
        fatti_count = len([t for t in table_list if 'FATTI' in t.upper()])
        print(f"   - DIM: {dim_count}")
        print(f"   - FATTI: {fatti_count}")
        
        # Cache
        print("\n💾 CACHE:")
        cache_stats = query_cache.get_stats()
        for key, value in cache_stats.items():
            print(f"   {key}: {value}")
        
        # Export
        print("\n📁 EXPORT:")
        export_history = export_manager.get_history(last_n=100)
        print(f"   Directory: {EXPORT_DIR}")
        print(f"   File totali: {len(export_history)}")
        if export_history:
            total_size = sum(e['size_kb'] for e in export_history)
            print(f"   Dimensione totale: {total_size / 1024:.2f} MB")
        
        # Memoria
        print("\n💭 MEMORIA:")
        all_sessions = list(enhanced_memory.conversations.keys())
        print(f"   Sessioni attive: {len(all_sessions)}")
        if all_sessions:
            total_messages = sum(
                len(enhanced_memory.conversations[s]) 
                for s in all_sessions
            )
            print(f"   Messaggi totali: {total_messages}")
        
        # Ambiente
        print("\n⚙️  CONFIGURAZIONE:")
        print(f"   Cache abilitata: {os.getenv('ENABLE_QUERY_CACHING')}")
        print(f"   Cache TTL: {os.getenv('CACHE_TTL_HOURS')}h")
        print(f"   Max cache size: {os.getenv('MAX_CACHE_SIZE_MB')}MB")
        
        # Spazio disco
        print("\n💿 SPAZIO DISCO:")
        cache_size = sum(f.stat().st_size for f in CACHE_DIR.glob("*") if f.is_file()) / (1024*1024)
        export_size = sum(f.stat().st_size for f in EXPORT_DIR.glob("*") if f.is_file()) / (1024*1024)
        print(f"   Cache: {cache_size:.2f} MB")
        print(f"   Export: {export_size:.2f} MB")
        print(f"   Totale: {cache_size + export_size:.2f} MB")
        
        print("\n" + "="*60)
        print(f"Report generato: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*60 + "\n")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Errore generazione report: {e}")
        return False

# ============================================================================
# MENU INTERATTIVO
# ============================================================================

def main_menu():
    """Menu interattivo per gli utility scripts"""
    
    while True:
        print("\n" + "="*60)
        print("🛠️  UTILITY SCRIPTS - SQL BI ASSISTANT")
        print("="*60)
        print("\n1. 🔍 Test Connessione Database")
        print("2. 🤖 Test API OpenAI")
        print("3. 📊 Analisi Cache")
        print("4. ⚡ Benchmark Performance")
        print("5. 🗑️  Pulizia Completa")
        print("6. 💾 Backup Configurazione")
        print("7. 📋 Report Stato Sistema")
        print("8. 🚀 Esegui Tutti i Test")
        print("0. ❌ Esci")
        
        choice = input("\n Scegli un'opzione (0-8): ").strip()
        
        if choice == '1':
            test_database_connection()
        elif choice == '2':
            test_openai_api()
        elif choice == '3':
            analyze_cache()
        elif choice == '4':
            benchmark_queries()
        elif choice == '5':
            full_cleanup()
        elif choice == '6':
            backup_configuration()
        elif choice == '7':
            system_status_report()
        elif choice == '8':
            print("\n🚀 Esecuzione di tutti i test...\n")
            test_database_connection()
            test_openai_api()
            analyze_cache()
            system_status_report()
        elif choice == '0':
            print("\n👋 Arrivederci!")
            break
        else:
            print("\n❌ Opzione non valida!")
        
        input("\nPremi INVIO per continuare...")

# ============================================================================
# ESECUZIONE SCRIPT
# ============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Utility Scripts per SQL BI Assistant')
    parser.add_argument('--test-db', action='store_true', help='Test connessione database')
    parser.add_argument('--test-api', action='store_true', help='Test API OpenAI')
    parser.add_argument('--analyze', action='store_true', help='Analizza cache')
    parser.add_argument('--benchmark', action='store_true', help='Benchmark performance')
    parser.add_argument('--cleanup', action='store_true', help='Pulizia completa')
    parser.add_argument('--backup', action='store_true', help='Backup configurazione')
    parser.add_argument('--report', action='store_true', help='Report stato sistema')
    parser.add_argument('--all', action='store_true', help='Esegui tutti i test')
    
    args = parser.parse_args()
    
    # Se nessun argomento, mostra menu
    if not any(vars(args).values()):
        main_menu()
    else:
        if args.test_db or args.all:
            test_database_connection()
        if args.test_api or args.all:
            test_openai_api()
        if args.analyze or args.all:
            analyze_cache()
        if args.benchmark:
            benchmark_queries()
        if args.cleanup:
            full_cleanup()
        if args.backup or args.all:
            backup_configuration()
        if args.report or args.all:
            system_status_report()