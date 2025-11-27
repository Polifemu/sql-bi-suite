"""
Schema Retriever with RAG
=========================
Sistema RAG (Retrieval-Augmented Generation) per recuperare dinamicamente
solo le tabelle rilevanti alla query dell'utente invece di caricare tutte le 33 views.

Features:
- Vector store con ChromaDB
- OpenAI embeddings (text-embedding-3-small)
- Top-K retrieval configurabile
- Sempre include tabelle fatti principali
- Cache persistente degli embeddings
"""

import logging
from typing import List, Dict, Optional
from pathlib import Path
import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_openai import OpenAIEmbeddings
from src.config import get_settings
from src.utils.metadata_cache import MetadataCache

logger = logging.getLogger(__name__)


class SchemaRetriever:
    """
    Sistema RAG per recuperare tabelle rilevanti basandosi sulla query utente.
    """
    
    # Tabelle fatti che devono essere SEMPRE incluse
    CORE_FACT_TABLES = [
        'FATTI.FACT_TRANSACTIONS',
        'FATTI.FACT_BUDGET'
    ]
    
    def __init__(self, metadata_cache: MetadataCache):
        """
        Inizializza il retriever.
        
        Args:
            metadata_cache: Istanza di MetadataCache per accesso ai metadati
        """
        self.metadata_cache = metadata_cache
        self.settings = get_settings()
        self.embeddings = None
        self.chroma_client = None
        self.collection = None
        
        if self.settings.RAG_ENABLED:
            self._initialize_rag()
    
    def _initialize_rag(self):
        """Inizializza ChromaDB e gli embeddings."""
        try:
            # Crea directory per vector store
            rag_dir = Path(self.settings.RAG_CACHE_DIR)
            rag_dir.mkdir(parents=True, exist_ok=True)
            
            # Inizializza OpenAI Embeddings
            self.embeddings = OpenAIEmbeddings(
                model=self.settings.OPENAI_EMBEDDING_MODEL,
                openai_api_key=self.settings.OPENAI_API_KEY
            )
            
            # Inizializza ChromaDB (persistent)
            self.chroma_client = chromadb.PersistentClient(
                path=str(rag_dir),
                settings=ChromaSettings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )
            
            # Ottieni o crea collection
            try:
                self.collection = self.chroma_client.get_collection(name="schema_metadata")
                logger.info(f"Loaded existing schema collection with {self.collection.count()} items")
                
                # Verifica se la collection ha lo stesso numero di tabelle della cache
                all_tables = self.metadata_cache.get_all_tables()
                if self.collection.count() != len(all_tables):
                    logger.warning("Collection count mismatch, rebuilding index...")
                    self.chroma_client.delete_collection(name="schema_metadata")
                    self._build_index()
                
            except Exception:
                # Collection non esiste, creala
                logger.info("Creating new schema collection...")
                self._build_index()
            
            logger.info("RAG system initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize RAG system: {e}")
            self.embeddings = None
            self.chroma_client = None
            self.collection = None
    
    def _build_index(self):
        """Costruisce l'indice vettoriale da zero."""
        all_tables = self.metadata_cache.get_all_tables()
        
        if not all_tables:
            logger.warning("No tables in metadata cache, cannot build index")
            return
        
        logger.info(f"Building RAG index for {len(all_tables)} tables...")
        
        # Crea collection
        self.collection = self.chroma_client.create_collection(
            name="schema_metadata",
            metadata={"description": "Database schema metadata for RAG retrieval"}
        )
        
        # Prepara documenti per embedding
        documents = []
        metadatas = []
        ids = []
        
        for table_name in all_tables:
            # Genera descrizione testuale della tabella
            table_desc = self.metadata_cache.get_table_description(table_name)
            
            if not table_desc:
                continue
            
            # Arricchisci la descrizione con informazioni addizionali per migliorare retrieval
            metadata = self.metadata_cache.get_table_metadata(table_name)
            
            # Crea documento ricco per embedding
            doc = f"{table_name}\n{table_desc}"
            
            # Aggiungi keywords basate sul nome della tabella
            if "FATTI" in table_name:
                doc += "\nCategoria: Tabella Fatti (Fact Table) con metriche e misure numeriche"
            elif "DIM" in table_name:
                doc += "\nCategoria: Dimensione (Dimension) con attributi descrittivi"
            
            # Aggiungi keywords per colonne comuni
            if metadata:
                col_names = [col['name'].lower() for col in metadata['columns']]
                
                if any('data' in c or 'date' in c for c in col_names):
                    doc += "\nContiene: Date, periodi temporali"
                if any('importo' in c or 'ricav' in c or 'cost' in c for c in col_names):
                    doc += "\nContiene: Importi monetari, ricavi, costi"
                if any('cliente' in c or 'client' in c for c in col_names):
                    doc += "\nContiene: Informazioni clienti"
                if any('progetto' in c or 'progetto' in c for c in col_names):
                    doc += "\nContiene: Progetti, progetti"
            
            documents.append(doc)
            metadatas.append({
                "table_name": table_name,
                "schema": metadata['schema'] if metadata else "",
                "type": metadata['type'] if metadata else "",
                "num_columns": len(metadata['columns']) if metadata else 0
            })
            ids.append(table_name)
        
        # Genera embeddings e aggiungi alla collection
        logger.info("Generating embeddings...")
        embeddings_list = self.embeddings.embed_documents(documents)
        
        # Aggiungi a ChromaDB
        self.collection.add(
            documents=documents,
            embeddings=embeddings_list,
            metadatas=metadatas,
            ids=ids
        )
        
        logger.info(f"Built index with {len(documents)} tables")
    
    def retrieve_relevant_tables(self, user_query: str, top_k: Optional[int] = None) -> List[str]:
        """
        Recupera le tabelle più rilevanti per la query utente.
        
        Args:
            user_query: Query in linguaggio naturale dell'utente
            top_k: Numero di tabelle da recuperare (default: da config)
            
        Returns:
            Lista di nomi di tabelle rilevanti
        """
        if not self.settings.RAG_ENABLED or self.collection is None:
            # Se RAG disabilitato, ritorna tutte le tabelle
            logger.debug("RAG disabled, returning all tables")
            return self.metadata_cache.get_all_tables()
        
        if top_k is None:
            top_k = self.settings.RAG_TOP_K
        
        try:
            # Genera embedding della query
            query_embedding = self.embeddings.embed_query(user_query)
            
            # Query ChromaDB
            # Richiedi più risultati di top_k perché poi aggiungeremo le tabelle fatti
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, self.collection.count())
            )
            
            # Estrai nomi tabelle dai risultati
            retrieved_tables = []
            if results and results['ids'] and results['ids'][0]:
                retrieved_tables = results['ids'][0]
            
            # Aggiungi sempre le tabelle fatti principali se non già presenti
            for core_table in self.CORE_FACT_TABLES:
                all_tables = self.metadata_cache.get_all_tables()
                if core_table in all_tables and core_table not in retrieved_tables:
                    retrieved_tables.append(core_table)
            
            logger.info(f"Retrieved {len(retrieved_tables)} relevant tables for query: '{user_query[:50]}'")
            logger.debug(f"Tables: {retrieved_tables}")
            
            return retrieved_tables
            
        except Exception as e:
            logger.error(f"Error during RAG retrieval: {e}")
            # Fallback: ritorna almeno le tabelle fatti
            return self.CORE_FACT_TABLES
    
    def get_table_info_for_rag(self, table_names: List[str]) -> str:
        """
        Genera la stringa di table info per le tabelle selezionate dal RAG.
        Formato compatibile con quello usato da database._fixed_get_table_info.
        
        Args:
            table_names: Lista di nomi tabelle da includere
            
        Returns:
            Stringa formattata con info delle tabelle
        """
        info_parts = []
        
        for table_name in table_names:
            metadata = self.metadata_cache.get_table_metadata(table_name)
            
            if not metadata:
                info_parts.append(f"/* Table {table_name} not found in cache */")
                continue
            
            # Genera CREATE TABLE statement
            create_table = f"\nCREATE TABLE {table_name} (\n"
            
            columns = []
            for column in metadata['columns']:
                col_info = f"  {column['name']} {column['type']}"
                if not column['nullable']:
                    col_info += " NOT NULL"
                columns.append(col_info)
            
            create_table += ",\n".join(columns)
            create_table += "\n)"
            
            # Aggiungi sample data se disponibili
            if metadata['sample_data']:
                create_table += f"\n\n/*\n{len(metadata['sample_data'])} rows from {table_name} table:\n"
                for row in metadata['sample_data']:
                    create_table += str(tuple(row)) + "\n"
                create_table += "*/"
            
            info_parts.append(create_table)
        
        return "\n\n".join(info_parts)
    
    def refresh_index(self):
        """Ricostruisce l'indice da zero (utile se schema cambia)."""
        if self.collection:
            logger.info("Refreshing RAG index...")
            self.chroma_client.delete_collection(name="schema_metadata")
            self._build_index()
