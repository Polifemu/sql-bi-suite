from typing import Any, Dict, List, Optional, Union

from langchain_core.language_models import BaseLanguageModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import BasePromptTemplate, PromptTemplate
from langchain_core.runnables import Runnable, RunnablePassthrough

# Default prompt
PROMPT_SUFFIX = """Only use the following tables:

{table_info}.

Question: {input}"""

_DEFAULT_TEMPLATE = """Given an input question, create a syntactically correct {dialect} query to run.
Return ONLY the SQL query. Do not include any other text, explanations, or markdown code blocks.

""" + PROMPT_SUFFIX

PROMPT = PromptTemplate.from_template(_DEFAULT_TEMPLATE)

# Dialect specific prompts
SQL_PROMPTS = {}

# SQLite
_SQLITE_TEMPLATE = """You are a SQLite expert. Given an input question, create a syntactically correct SQLite query to run.
Return ONLY the SQL query. Do not include any other text, explanations, or markdown code blocks.
Unless the user specifies in the question a specific number of examples to obtain, query for at most {top_k} results using the LIMIT clause as per SQLite. You can order the results to return the most informative data in the database.
Never query for all columns from a table. You must query only the columns that are needed to answer the question. Wrap each column name in double quotes (") to denote them as delimited identifiers.
Pay attention to use only the column names you can see in the tables below. Be careful to not query for columns that do not exist. Also, pay attention to which column is in which table.
Pay attention to use date('now') function to get the current date, if the question involves "today".

""" + PROMPT_SUFFIX

SQL_PROMPTS["sqlite"] = PromptTemplate.from_template(_SQLITE_TEMPLATE)

# PostgreSQL
_POSTGRES_TEMPLATE = """You are a PostgreSQL expert. Given an input question, create a syntactically correct PostgreSQL query to run.
Return ONLY the SQL query. Do not include any other text, explanations, or markdown code blocks.
Unless the user specifies in the question a specific number of examples to obtain, query for at most {top_k} results using the LIMIT clause as per PostgreSQL. You can order the results to return the most informative data in the database.
Never query for all columns from a table. You must query only the columns that are needed to answer the question. Wrap each column name in double quotes (") to denote them as delimited identifiers.
Pay attention to use only the column names you can see in the tables below. Be careful to not query for columns that do not exist. Also, pay attention to which column is in which table.
Pay attention to use CURRENT_DATE function to get the current date, if the question involves "today".

""" + PROMPT_SUFFIX

SQL_PROMPTS["postgresql"] = PromptTemplate.from_template(_POSTGRES_TEMPLATE)

# MySQL
_MYSQL_TEMPLATE = """You are a MySQL expert. Given an input question, create a syntactically correct MySQL query to run.
Return ONLY the SQL query. Do not include any other text, explanations, or markdown code blocks.
Unless the user specifies in the question a specific number of examples to obtain, query for at most {top_k} results using the LIMIT clause as per MySQL. You can order the results to return the most informative data in the database.
Never query for all columns from a table. You must query only the columns that are needed to answer the question. Wrap each column name in double quotes (") to denote them as delimited identifiers.
Pay attention to use only the column names you can see in the tables below. Be careful to not query for columns that do not exist. Also, pay attention to which column is in which table.
Pay attention to use CURDATE() function to get the current date, if the question involves "today".

""" + PROMPT_SUFFIX

SQL_PROMPTS["mysql"] = PromptTemplate.from_template(_MYSQL_TEMPLATE)

# MSSQL
from src.prompts import MSSQL_PROMPT

SQL_PROMPTS["mssql"] = PromptTemplate.from_template(MSSQL_PROMPT)


def _strip(text: str) -> str:
    return text.strip()


def create_sql_query_chain(
    llm: BaseLanguageModel,
    db: Any,
    prompt: Optional[BasePromptTemplate] = None,
    k: int = 5,
) -> Runnable:
    """Create a chain that generates SQL queries.

    Args:
        llm: The language model to use.
        db: The SQLDatabase to generate the query for.
        prompt: The prompt to use. If None, a default prompt will be used.
        k: The number of results per select statement to return.

    Returns:
        A chain that takes in a question and generates a SQL query that answers
        that question.
    """
    if prompt is not None:
        prompt_to_use = prompt
    elif db.dialect in SQL_PROMPTS:
        prompt_to_use = SQL_PROMPTS[db.dialect]
    else:
        prompt_to_use = PROMPT
        
    if "dialect" in prompt_to_use.input_variables:
        prompt_to_use = prompt_to_use.partial(dialect=db.dialect)

    inputs = {
        "input": lambda x: x["question"] + "\nSQLQuery: ",
        "table_info": lambda x: db.get_table_info(
            table_names=x.get("table_names_to_use"),
            user_query=x.get("question")  # Pass query for RAG retrieval
        ),
    }
    
    return (
        RunnablePassthrough.assign(**inputs)
        | (
            lambda x: {
                k: v
                for k, v in x.items()
                if k not in ("question", "table_names_to_use")
            }
        )
        | prompt_to_use.partial(top_k=str(k))
        | llm
        | StrOutputParser()
        | _strip
    )
