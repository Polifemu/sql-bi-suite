from langchain_openai import ChatOpenAI
from src.utils.sql_chain import create_sql_query_chain
from langchain_community.tools import QuerySQLDataBaseTool
from src.config import get_settings
from src.state import AgentState
from src.utils.query_validator import QueryValidator
from src.utils.conversation_memory import ConversationMemoryManager
from src.utils.sql_guard import UnsafeQueryError, ensure_read_only
import pandas as pd
import ast

def create_sql_analyst_node(db, db_manager):
    """
    Creates the SQL Analyst node.
    Responsibility: Generate and execute SQL query with validation.
    
    Args:
        db: SQLDatabase instance
        db_manager: DatabaseManager instance for accessing table list
    """
    settings = get_settings()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.1,
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    # Chain to generate SQL
    generate_query = create_sql_query_chain(llm, db, k=10)
    
    # Tool to execute SQL
    execute_query = QuerySQLDataBaseTool(db=db)
    
    # Query validator
    validator = QueryValidator(db_manager.engine, db_manager.table_list)
    
    def run_sql_analyst(state: AgentState):
        print("--- SQL ANALYST ---")
        user_query = state['user_query']
        
        # NEW: Incorpora memoria conversazionale
        memory_manager = ConversationMemoryManager()
        conversation_history = state.get('conversation_history', [])
        persistent_clarifications = state.get('persistent_clarifications', {})
        
        # Costruisci contesto arricchito
        query_context = user_query
        
        # Aggiungi contesto conversazionale se presente
        if conversation_history:
            context_text = memory_manager.get_relevant_context(user_query, conversation_history)
            if context_text:
                print(f"Adding conversation context: {len(context_text)} chars")
                query_context = f"{user_query}\n\n--- Contesto conversazione ---\n{context_text}"
        
        # Aggiungi chiarimenti correnti (dalla query attuale)
        if state.get('clarification_answers'):
            print("Incorporating current clarification answers...")
            answers_text = "\nClarifications (current): " + "; ".join(
                [f"{q}: {a}" for q, a in state['clarification_answers'].items()]
            )
            query_context += answers_text
        
        # Aggiungi chiarimenti persistenti (da query precedenti)
        if persistent_clarifications:
            print(f"Incorporating {len(persistent_clarifications)} persistent clarifications...")
            persistent_text = "\nClarifications (previous): " + "; ".join(
                [f"{k}: {v}" for k, v in persistent_clarifications.items()]
            )
            query_context += persistent_text
            
        # --- DYNAMIC RAG INJECTION ---
        rag_context = ""
        
        # 1. Value RAG
        if db_manager.value_retriever:
            matches = db_manager.value_retriever.retrieve_values(user_query)
            if matches:
                rag_context += "\n\nRelevant Database Values Found:\n"
                for m in matches:
                    rag_context += f"- Term in query matches value '{m['value']}' in column {m['table']}.{m['column']}\n"
        
        # 2. Few-Shot RAG
        if db_manager.few_shot_retriever:
            examples = db_manager.few_shot_retriever.retrieve_examples(user_query)
            if examples:
                rag_context += "\n\nSimilar Past Examples:\n"
                for ex in examples:
                    rag_context += f"Question: {ex['question']}\nSQL: {ex['sql']}\n---\n"
        
        if rag_context:
            print(f"Injecting RAG context ({len(rag_context)} chars)...")
            query_context += rag_context
        # -----------------------------
        
        try:
            cleaned_query = ""
            
            # Check for manual override
            if state.get('manual_sql_override'):
                print("Using manual SQL override...")
                cleaned_query = state['manual_sql_override']
            else:
                # 1. Generate Query
                sql_query = generate_query.invoke({"question": query_context})
                
                # Clean up query (sometimes LLM wraps in markdown or includes extra text)
                cleaned_query = sql_query.replace("```sql", "").replace("```", "").strip()
                
                # Handle verbose output (Question: ... SQLQuery: ... SQLResult: ...)
                if "SQLQuery:" in cleaned_query:
                    cleaned_query = cleaned_query.split("SQLQuery:")[1]
                if "SQLResult:" in cleaned_query:
                    cleaned_query = cleaned_query.split("SQLResult:")[0]
            
            cleaned_query = cleaned_query.strip()
            
            # CRITICAL: Replace backticks with double quotes (LLM sometimes uses MySQL syntax)
            if '`' in cleaned_query:
                print("⚠️ Detected backticks in query, converting to double quotes...")
                cleaned_query = cleaned_query.replace('`', '"')
            
            # 2. Validate Query
            validation_result = validator.validate(cleaned_query)
            
            if not validation_result['is_valid']:
                print(f"Query validation failed: {validation_result['errors']}")
                
                # Log warnings
                if validation_result['warnings']:
                    print(f"Warnings: {validation_result['warnings']}")
                
                # Try to regenerate query with feedback
                print("Attempting to regenerate query with validation feedback...")
                feedback = "\n".join(validation_result['errors'] + validation_result['suggested_fixes'])
                retry_prompt = f"{query_context}\n\nPrevious query had errors:\n{feedback}\nGenerate a corrected query."
                
                sql_query = generate_query.invoke({"question": retry_prompt})
                cleaned_query = sql_query.replace("```sql", "").replace("```", "").strip()
                
                if "SQLQuery:" in cleaned_query:
                    cleaned_query = cleaned_query.split("SQLQuery:")[1]
                if "SQLResult:" in cleaned_query:
                    cleaned_query = cleaned_query.split("SQLResult:")[0]
                
                cleaned_query = cleaned_query.strip()
                
                # CRITICAL: Replace backticks with double quotes
                if '`' in cleaned_query:
                    print("⚠️ Detected backticks in retry query, converting to double quotes...")
                    cleaned_query = cleaned_query.replace('`', '"')
                
                # Revalidate
                validation_result = validator.validate(cleaned_query)
                if not validation_result['is_valid']:
                    print(f"Query still invalid after retry: {validation_result['errors']}")
                    return {
                        "sql_query": cleaned_query,
                        "raw_data": pd.DataFrame(),
                        "metadata": {"error": "Query validation failed: " + "; ".join(validation_result['errors'])}
                    }
            
            # Log warnings even if valid
            if validation_result['warnings']:
                print(f"Query warnings: {validation_result['warnings']}")
            
            # 3. Execute Query
            # Defense in depth: validate again immediately before execution.
            # `pd.read_sql` below bypasses the LangChain SQLDatabase wrapper.
            try:
                cleaned_query = ensure_read_only(cleaned_query)
            except UnsafeQueryError as exc:
                return {
                    "sql_query": cleaned_query,
                    "raw_data": pd.DataFrame(),
                    "metadata": {"error": str(exc)},
                }

            # Using pandas read_sql is the most robust way if we have the engine
            try:
                df = pd.read_sql(cleaned_query, db._engine)
            except Exception:
                # Fallback if direct engine access fails or query is complex
                result_str = execute_query.invoke(cleaned_query)
                # Try to parse string result to list of dicts/tuples
                try:
                    data_list = ast.literal_eval(result_str)
                    df = pd.DataFrame(data_list)
                except Exception:
                    # If parsing fails, create a simple DF with the string
                    df = pd.DataFrame({"Result": [result_str]})
            
            return {
                "sql_query": cleaned_query,
                "raw_data": df,
                "metadata": {
                    "rows": len(df),
                    "columns": list(df.columns)
                }
            }
            
        except Exception as e:
            print(f"SQL Analyst Error: {e}")
            return {
                "sql_query": "",
                "raw_data": pd.DataFrame(),
                "metadata": {"error": str(e)}
            }

    return run_sql_analyst
