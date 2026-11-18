"""Small maintenance/CLI helpers for the SQL BI assistant.

Run ``python utility.py`` for the interactive menu or pass one of the flags
shown by ``python utility.py --help``.
"""

from __future__ import annotations

import argparse
import logging

from langchain_openai import ChatOpenAI

from src.config import get_settings
from src.database import DatabaseManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def test_database_connection() -> bool:
    """Connect to SQL Server and reflect the DIM/FATTI schemas."""
    print("\n🔍 Test Connessione Database...")
    try:
        db_manager = DatabaseManager()
        _db, table_list, _engine = db_manager.init_database()
        db_manager.close()

        print("✅ Connessione riuscita!")
        print(f"   Tabelle caricate: {len(table_list)}")
        for table in table_list[:5]:
            print(f"   - {table}")
        if len(table_list) > 5:
            print(f"   ... e altre {len(table_list) - 5} tabelle")
        return True
    except Exception as exc:  # noqa: BLE001 - CLI diagnostic
        print(f"❌ Errore connessione: {exc}")
        return False


def test_openai_api() -> bool:
    """Send a minimal request to the configured chat model."""
    print("\n🔍 Test API OpenAI...")
    try:
        settings = get_settings()
        llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            temperature=0,
            openai_api_key=settings.OPENAI_API_KEY,
            timeout=settings.OPENAI_TIMEOUT,
        )
        print(f"   Modello: {settings.OPENAI_MODEL}")
        response = llm.invoke("Rispondi solo con la parola OK.")
        print("✅ API OpenAI funzionante!")
        print(f"   Risposta: {response.content}")
        return True
    except Exception as exc:  # noqa: BLE001 - CLI diagnostic
        print(f"❌ Errore API: {exc}")
        return False


def system_status_report() -> bool:
    """Print the non-sensitive configuration and table counts."""
    print("\n" + "=" * 60)
    print("📋 REPORT STATO SISTEMA")
    print("=" * 60)
    try:
        settings = get_settings()
        print("\n⚙️  CONFIGURAZIONE:")
        print(f"   Host DB: {settings.MSSQL_HOST}")
        print(f"   Database: {settings.MSSQL_DATABASE}")
        print(f"   Modello OpenAI: {settings.OPENAI_MODEL}")
        print(f"   Debug: {settings.DEBUG}")

        db_manager = DatabaseManager(settings)
        _db, table_list, _engine = db_manager.init_database()
        db_manager.close()
        dim_count = sum(1 for table in table_list if table.upper().startswith("DIM."))
        fatti_count = sum(1 for table in table_list if table.upper().startswith("FATTI."))
        print("\n🗄️  TABELLE:")
        print(f"   Totale: {len(table_list)}")
        print(f"   DIM: {dim_count}")
        print(f"   FATTI: {fatti_count}")

        print("\n" + "=" * 60)
        return True
    except Exception as exc:  # noqa: BLE001 - CLI diagnostic
        print(f"\n❌ Errore generazione report: {exc}")
        return False


def main_menu() -> None:
    while True:
        print("\n" + "=" * 60)
        print("🛠️  UTILITY SCRIPTS - SQL BI ASSISTANT")
        print("=" * 60)
        print("\n1. 🔍 Test Connessione Database")
        print("2. 🤖 Test API OpenAI")
        print("3. 📋 Report Stato Sistema")
        print("4. 🚀 Esegui Tutti i Test")
        print("0. ❌ Esci")

        choice = input("\n Scegli un'opzione (0-4): ").strip()

        if choice == "1":
            test_database_connection()
        elif choice == "2":
            test_openai_api()
        elif choice == "3":
            system_status_report()
        elif choice == "4":
            test_database_connection()
            test_openai_api()
            system_status_report()
        elif choice == "0":
            print("\n👋 Arrivederci!")
            break
        else:
            print("\n❌ Opzione non valida!")

        input("\nPremi INVIO per continuare...")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Utility per SQL BI Assistant")
    parser.add_argument("--test-db", action="store_true", help="Test connessione database")
    parser.add_argument("--test-api", action="store_true", help="Test API OpenAI")
    parser.add_argument("--report", action="store_true", help="Report stato sistema")
    parser.add_argument("--all", action="store_true", help="Esegui tutti i test")
    args = parser.parse_args()

    if not any(vars(args).values()):
        main_menu()
    else:
        if args.test_db or args.all:
            test_database_connection()
        if args.test_api or args.all:
            test_openai_api()
        if args.report or args.all:
            system_status_report()
