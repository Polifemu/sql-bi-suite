"""
Value Retriever for RAG
=======================
Sistema RAG per indicizzare e recuperare valori specifici dal database.
Utile per gestire query con alta cardinalità (es. nomi clienti specifici).
"""

import logging
from typing import List, Dict, Optional, Any
from pathlib import Path
import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_openai import OpenAIEmbeddings
from sqlalchemy import text, inspect
from src.config import get_settings

logger = logging.getLogger(__name__)

class ValueRetriever:
    def __init__(self, engine):
        self.engine = engine
        self.settings = get_settings()
        self.embeddings = None
        self.chroma_client = None
        self.collection = None
        
        if self.settings.RAG_ENABLED:
            self._initialize_rag()
            
    def _initialize_rag(self):
        try:
            rag_dir = Path(self.settings.RAG_CACHE_DIR) / "values"
            rag_dir.mkdir(parents=True, exist_ok=True)
            
            self.embeddings = OpenAIEmbeddings(
                model=self.settings.OPENAI_EMBEDDING_MODEL,
                openai_api_key=self.settings.OPENAI_API_KEY
            )
            
            self.chroma_client = chromadb.PersistentClient(
                path=str(rag_dir),
                settings=ChromaSettings(anonymized_telemetry=False, allow_reset=True)
            )
            
            self.collection = self.chroma_client.get_or_create_collection(
                name="db_values",
                metadata={"description": "Database distinct values for RAG"}
            )
            
            logger.info("Value RAG initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize Value RAG: {e}")
            
    def index_values(self, max_cardinality: int = 1000):
        """
        Scansiona il DB e indicizza i valori delle colonne stringa
        con cardinalità bassa/media.
        """
        if not self.collection:
            return
            
        logger.info("Starting value indexing...")
        
        inspector = inspect(self.engine)
        schemas = inspector.get_schema_names()
        
        # Filter schemas
        schemas = [s for s in schemas if s not in ['sys', 'INFORMATION_SCHEMA', 'guest']]
        
        total_indexed = 0
        
        for schema in schemas:
            for table_name in inspector.get_table_names(schema=schema):
                full_table_name = f"{schema}.{table_name}"
                
                # Get columns
                columns = inspector.get_columns(table_name, schema=schema)
                
                for col in columns:
                    # Only index string columns
                    if not str(col['type']).lower().startswith(('varchar', 'nvarchar', 'char', 'text')):
                        continue
                        
                    col_name = col['name']
                    
                    # Check cardinality
                    try:
                        with self.engine.connect() as conn:
                            # Count distinct
                            count_query = text(f"SELECT COUNT(DISTINCT [{col_name}]) FROM [{schema}].[{table_name}]")
                            count = conn.execute(count_query).scalar()
                            
                            if count > max_cardinality or count == 0:
                                continue
                                
                            # Get values
                            values_query = text(f"SELECT DISTINCT [{col_name}] FROM [{schema}].[{table_name}] WHERE [{col_name}] IS NOT NULL")
                            result = conn.execute(values_query)
                            values = [str(row[0]) for row in result if row[0]]
                            
                            if not values:
                                continue
                                
                            # Add to Chroma
                            documents = values
                            metadatas = [{
                                "table": full_table_name,
                                "column": col_name,
                                "original_value": v
                            } for v in values]
                            ids = [f"{full_table_name}.{col_name}.{i}" for i, v in enumerate(values)]
                            
                            # Batch add
                            batch_size = 100
                            for i in range(0, len(documents), batch_size):
                                batch_docs = documents[i:i+batch_size]
                                batch_metas = metadatas[i:i+batch_size]
                                batch_ids = ids[i:i+batch_size]
                                
                                # Generate embeddings
                                embeddings = self.embeddings.embed_documents(batch_docs)
                                
                                self.collection.add(
                                    documents=batch_docs,
                                    embeddings=embeddings,
                                    metadatas=batch_metas,
                                    ids=batch_ids
                                )
                            
                            total_indexed += len(values)
                            logger.info(f"Indexed {len(values)} values from {full_table_name}.{col_name}")
                            
                    except Exception as e:
                        logger.warning(f"Error indexing {full_table_name}.{col_name}: {e}")
                        
        logger.info(f"Value indexing complete. Total values: {total_indexed}")
        return total_indexed

    def retrieve_values(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Trova valori nel DB simili ai termini nella query.
        """
        if not self.collection:
            return []
            
        try:
            query_embedding = self.embeddings.embed_query(query)
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k
            )
            
            matches = []
            if results['ids']:
                for i in range(len(results['ids'][0])):
                    matches.append({
                        "value": results['documents'][0][i],
                        "table": results['metadatas'][0][i]['table'],
                        "column": results['metadatas'][0][i]['column'],
                        "score": results['distances'][0][i] if 'distances' in results else 0
                    })
            
            return matches
            
        except Exception as e:
            logger.error(f"Error retrieving values: {e}")
            return []
