"""
Utility Scripts per SQL BI Assistant
Contiene script di manutenzione, testing e amministrazione
"""

import sys
import logging
from src.config import get_settings
from src.database import DatabaseManager
from langchain_openai import ChatOpenAI

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_database_connection():
    """Testa la connessione al database SQL Server"""
    print("\n🔍 Test Connessione Database...")
    
    try:
        db_manager = DatabaseManager()
        # This will test connection and load tables
        db, table_list, engine = db_manager.init_database()
        
        print(f"✅ Connessione riuscita!")
        print(f"   Tabelle caricate: {len(table_list)}")
        for table in table_list[:5]:
            print(f"   - {table}")
        if len(table_list) > 5:
            print(f"   ... e altre {len(table_list) - 5} tabelle")
            
        return True
        
    except Exception as e:
        print(f"❌ Errore connessione: {e}")
        return False

def test_openai_api():
    """Testa la connessione all'API OpenAI"""
    print("\n🔍 Test API OpenAI...")
    
    try:
        settings = get_settings()
        
        llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            temperature=0,
            openai_api_key=settings.OPENAI_API_KEY,
            timeout=10
        )
        
        print(f"   Testando modello: {settings.OPENAI_MODEL}")
        response = llm.invoke("Dimmi solo 'OK' se funzioni")
        
        print(f"✅ API OpenAI funzionante!")
        print(f"   Risposta: {response.content}")
        
        return True
        
    except Exception as e:
        print(f"❌ Errore API: {e}")
        return False

def system_status_report():
    """Genera report base dello stato del sistema"""
    print("\n" + "="*60)
    print("📋 REPORT STATO SISTEMA")
    print("="*60)
    
    try:
        settings = get_settings()
        
        # Configurazione
        print("\n⚙️  CONFIGURAZIONE:")
        print(f"   Host DB: {settings.MSSQL_HOST}")
        print(f"   Database: {settings.MSSQL_DATABASE}")
        print(f"   Modello OpenAI: {settings.OPENAI_MODEL}")
        print(f"   Debug Mode: {settings.DEBUG}")
        
        print("\n" + "="*60)
        return True
        
    except Exception as e:
        print(f"\n❌ Errore generazione report: {e}")
        return False

def main_menu():
    """Menu interattivo per gli utility scripts"""
    
    while True:
        print("\n" + "="*60)
        print("🛠️  UTILITY SCRIPTS - SQL BI ASSISTANT")
        print("="*60)
        print("\n1. 🔍 Test Connessione Database")
        print("2. 🤖 Test API OpenAI")
        print("3. 📋 Report Stato Sistema")
        print("4. 🚀 Esegui Tutti i Test")
        print("0. ❌ Esci")
        
        choice = input("\n Scegli un'opzione (0-4): ").strip()
        
        if choice == '1':
            test_database_connection()
        elif choice == '2':
            test_openai_api()
        elif choice == '3':
            system_status_report()
        elif choice == '4':
            print("\n🚀 Esecuzione di tutti i test...\n")
            test_database_connection()
            test_openai_api()
            system_status_report()
        elif choice == '0':
            print("\n👋 Arrivederci!")
            break
        else:
            print("\n❌ Opzione non valida!")
        
        input("\nPremi INVIO per continuare...")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Utility Scripts per SQL BI Assistant')
    parser.add_argument('--test-db', action='store_true', help='Test connessione database')
    parser.add_argument('--test-api', action='store_true', help='Test API OpenAI')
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
        if args.report or args.all:
            system_status_report()