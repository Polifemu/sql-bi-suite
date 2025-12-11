"""
Test script per verificare la generazione delle query di ottimizzazione metadati
"""
import sys
sys.path.insert(0, '.')

from src.database import DatabaseManager

def test_metadata_optimizer():
    print("🔍 Inizializzazione DatabaseManager...")
    db_manager = DatabaseManager()
    
    print("📡 Connessione al database...")
    db, table_list, engine = db_manager.init_database()
    print(f"✅ Database connesso! Trovate {len(table_list)} tabelle")
    
    print("\n🔧 Generazione query di ottimizzazione...")
    queries = db_manager.generate_metadata_optimization_queries()
    
    print(f"✅ Query generate! Lunghezza: {len(queries)} caratteri")
    
    # Mostra un'anteprima
    print("\n📝 Anteprima (prime 500 caratteri):")
    print("-" * 80)
    print(queries[:500])
    print("-" * 80)
    
    # Salva in un file di test
    test_file = "./test_optimization_queries.sql"
    with open(test_file, 'w', encoding='utf-8') as f:
        f.write(queries)
    
    print(f"\n✨ Query salvate in: {test_file}")
    print("🎉 Test completato con successo!")

if __name__ == "__main__":
    test_metadata_optimizer()
