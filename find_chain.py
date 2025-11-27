import langchain
import pkgutil
import importlib

print(f"LangChain path: {langchain.__path__}")

def find_module_with_attribute(package_name, attribute_name):
    try:
        pkg = importlib.import_module(package_name)
        if hasattr(pkg, attribute_name):
            print(f"Found {attribute_name} in {package_name}")
            return
        
        if hasattr(pkg, "__path__"):
            for _, name, is_pkg in pkgutil.iter_modules(pkg.__path__):
                full_name = package_name + "." + name
                try:
                    find_module_with_attribute(full_name, attribute_name)
                except Exception:
                    pass
    except Exception as e:
        pass

print("Searching in langchain...")
# find_module_with_attribute("langchain", "create_sql_query_chain") # This might be too recursive and slow

# Let's try specific likely candidates
candidates = [
    "langchain.chains",
    "langchain.chains.sql_database.query",
    "langchain_community.chains",
    "langchain_community.utilities.sql_database",
    "langchain_experimental.sql"
]

for c in candidates:
    try:
        module = importlib.import_module(c)
        if hasattr(module, "create_sql_query_chain"):
            print(f"FOUND in: {c}")
        else:
            print(f"Not in: {c}")
    except ImportError as e:
        print(f"ImportError for {c}: {e}")
    except Exception as e:
        print(f"Error checking {c}: {e}")
