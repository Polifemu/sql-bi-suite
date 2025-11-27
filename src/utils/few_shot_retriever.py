"""
Few-Shot Retriever for RAG
==========================
Sistema RAG per memorizzare e recuperare esempi di query passate (Few-Shot Learning).
"""

import logging
from typing import List, Dict, Optional
from pathlib import Path
import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_openai import OpenAIEmbeddings
from src.config import get_settings
import uuid

logger = logging.getLogger(__name__)

class FewShotRetriever:
    def __init__(self):
        self.settings = get_settings()
        self.embeddings = None
        self.chroma_client = None
        self.collection = None
        
        if self.settings.RAG_ENABLED:
            self._initialize_rag()
            
    def _initialize_rag(self):
        try:
            rag_dir = Path(self.settings.RAG_CACHE_DIR) / "few_shot"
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
                name="sql_examples",
                metadata={"description": "Past successful SQL queries"}
            )
            
            logger.info("Few-Shot RAG initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize Few-Shot RAG: {e}")
            
    def add_example(self, question: str, sql_query: str, description: str = ""):
        """Salva un esempio di query corretta."""
        if not self.collection:
            return
            
        try:
            doc_id = str(uuid.uuid4())
            
            # Embed question
            embedding = self.embeddings.embed_query(question)
            
            self.collection.add(
                documents=[question],
                embeddings=[embedding],
                metadatas=[{
                    "sql": sql_query,
                    "description": description
                }],
                ids=[doc_id]
            )
            logger.info(f"Added few-shot example: {question[:30]}...")
            
        except Exception as e:
            logger.error(f"Error adding example: {e}")
            
    def retrieve_examples(self, question: str, top_k: int = 3) -> List[Dict]:
        """Recupera esempi simili."""
        if not self.collection or self.collection.count() == 0:
            return []
            
        try:
            embedding = self.embeddings.embed_query(question)
            
            results = self.collection.query(
                query_embeddings=[embedding],
                n_results=min(top_k, self.collection.count())
            )
            
            examples = []
            if results['ids']:
                for i in range(len(results['ids'][0])):
                    examples.append({
                        "question": results['documents'][0][i],
                        "sql": results['metadatas'][0][i]['sql'],
                        "score": results['distances'][0][i] if 'distances' in results else 0
                    })
            
            return examples
            
        except Exception as e:
            logger.error(f"Error retrieving examples: {e}")
            return []
