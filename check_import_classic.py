try:
    from langchain_classic.chains import create_sql_query_chain
    print("Import successful: from langchain_classic.chains import create_sql_query_chain")
except ImportError as e:
    print(f"Import failed: {e}")
    try:
        from langchain_classic.chains.sql_database.query import create_sql_query_chain
        print("Import successful: from langchain_classic.chains.sql_database.query import create_sql_query_chain")
    except ImportError as e:
        print(f"Deep import failed: {e}")
