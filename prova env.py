import os
from dotenv import load_dotenv

load_dotenv()

# Never print secret values, even in debug scripts.
for name in (
    "MSSQL_USER",
    "MSSQL_USERNAME",
    "MSSQL_PASSWORD",
    "MSSQL_HOST",
    "MSSQL_DATABASE",
    "MSSQL_PORT",
    "MSSQL_DRIVER",
):
    print(f"{name}: {'set' if os.getenv(name) else 'missing'}")
