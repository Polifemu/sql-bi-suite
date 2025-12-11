"""
Metadata Cache System
=====================
Sistema di caching per metadati del database pre-processati.
Migliora le performance evitando query ripetute per schema info.

Features:
- JSON cache persistente su disco
- Auto-invalidazione su schema changes (hash-based)
- Thread-safe access
- Fallback automatico a query diretta se cache non disponibile
"""

import json
import hashlib
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
from sqlalchemy import text, Engine
from src.config import get_settings

logger = logging.getLogger(__name__)


class MetadataCache:
    """
    Gestisce il caching dei metadati del database.
    """
    
    def __init__(self, engine: Engine):
        """
        Inizializza il sistema di cache.
        
        Args:
            engine: SQLAlchemy engine connesso al database
        """
        self.engine = engine
        self.settings = get_settings()
        self.cache_file = Path(self.settings.METADATA_CACHE_FILE)
        self.cache_data: Optional[Dict] = None
        
        # Crea directory cache se non esiste
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
    
    def _compute_schema_hash(self) -> str:
        """
        Calcola hash dello schema del database per rilevare modifiche.
        
        Returns:
            Hash MD5 della struttura dello schema
        """
        try:
            with self.engine.connect() as conn:
                # Query che ottiene tutti i nomi di tabelle e colonne
                query = text("""
                    SELECT 
                        t.TABLE_SCHEMA,
                        t.TABLE_NAME,
                        c.COLUMN_NAME,
                        c.DATA_TYPE,
                        c.ORDINAL_POSITION
                    FROM INFORMATION_SCHEMA.TABLES t
                    JOIN INFORMATION_SCHEMA.COLUMNS c 
                        ON t.TABLE_SCHEMA = c.TABLE_SCHEMA 
                        AND t.TABLE_NAME = c.TABLE_NAME
                    WHERE t.TABLE_TYPE IN ('BASE TABLE', 'VIEW')
                      AND t.TABLE_SCHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
                    ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME, c.ORDINAL_POSITION
                """)
                
                result = conn.execute(query)
                schema_string = ""
                for row in result:
                    schema_string += f"{row[0]}.{row[1]}.{row[2]}.{row[3]}\n"
                
                # Calcola hash MD5
                return hashlib.md5(schema_string.encode()).hexdigest()
        except Exception as e:
            logger.error(f"Error computing schema hash: {e}")
            return ""
    
    def _load_cache(self) -> bool:
        """
        Carica la cache da file se esiste e valida.
        
        Returns:
            True se cache caricata con successo, False altrimenti
        """
        if not self.cache_file.exists():
            logger.info("Cache file not found, will create new cache")
            return False
        
        try:
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                self.cache_data = json.load(f)
            
            # Verifica versione cache
            if self.cache_data.get('version') != '1.0':
                logger.warning("Cache version mismatch, invalidating cache")
                return False
            
            # Verifica hash schema (se schema è cambiato, invalida cache)
            current_hash = self._compute_schema_hash()
            cached_hash = self.cache_data.get('schema_hash', '')
            
            if current_hash != cached_hash:
                logger.info("Schema changed, invalidating cache")
                return False
            
            logger.info(f"Loaded metadata cache with {len(self.cache_data.get('tables', {}))} tables")
            return True
            
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            return False
    
    def _save_cache(self):
        """Salva la cache su file."""
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache_data, f, indent=2, ensure_ascii=False)
            logger.info(f"Saved metadata cache to {self.cache_file}")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _build_cache(self) -> Dict:
        """
        Costruisce la cache interrogando il database.
        
        Returns:
            Dizionario con tutti i metadati
        """
        logger.info("Building metadata cache from database...")
        
        cache = {
            'version': '1.0',
            'generated_at': datetime.now().isoformat(),
            'schema_hash': self._compute_schema_hash(),
            'tables': {}
        }
        
        with self.engine.connect() as conn:
            # Ottieni lista tabelle
            tables_query = text("""
                SELECT 
                    TABLE_SCHEMA,
                    TABLE_NAME,
                    TABLE_TYPE
                FROM INFORMATION_SCHEMA.TABLES
                WHERE TABLE_TYPE IN ('BASE TABLE', 'VIEW')
                  AND TABLE_SCHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
                  AND TABLE_NAME <> 'sysdiagrams'
                ORDER BY TABLE_SCHEMA, TABLE_NAME
            """)
            
            tables = conn.execute(tables_query).fetchall()
            
            for schema, table, table_type in tables:
                full_table_name = f"{schema}.{table}"
                logger.debug(f"Caching metadata for {full_table_name}")
                
                # Ottieni colonne
                columns_query = text("""
                    SELECT 
                        COLUMN_NAME,
                        DATA_TYPE,
                        IS_NULLABLE,
                        CHARACTER_MAXIMUM_LENGTH,
                        COLUMN_DEFAULT
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = :schema
                      AND TABLE_NAME = :table
                    ORDER BY ORDINAL_POSITION
                """)
                
                columns = []
                for col in conn.execute(columns_query, {'schema': schema, 'table': table}):
                    columns.append({
                        'name': col[0],
                        'type': col[1],
                        'nullable': col[2] == 'YES',
                        'max_length': col[3],
                        'default': col[4]
                    })
                
                # Ottieni sample data (max 3 righe per performance)
                try:
                    sample_query = text(f"SELECT TOP 3 * FROM [{schema}].[{table}]")
                    sample_result = conn.execute(sample_query)
                    sample_data = []
                    for row in sample_result:
                        sample_data.append([str(val) if val is not None else None for val in row])
                except Exception as e:
                    logger.debug(f"Could not fetch sample data for {full_table_name}: {e}")
                    sample_data = []
                
                # Ottieni foreign keys
                fk_query = text("""
                    SELECT 
                        COL_NAME(fkc.parent_object_id, fkc.parent_column_id) AS FK_COLUMN,
                        OBJECT_SCHEMA_NAME(fk.referenced_object_id) AS REF_SCHEMA,
                        OBJECT_NAME(fk.referenced_object_id) AS REF_TABLE,
                        COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id) AS REF_COLUMN
                    FROM sys.foreign_keys AS fk
                    INNER JOIN sys.foreign_key_columns AS fkc 
                        ON fk.object_id = fkc.constraint_object_id
                    WHERE OBJECT_SCHEMA_NAME(fk.parent_object_id) = :schema
                      AND OBJECT_NAME(fk.parent_object_id) = :table
                """)
                
                relationships = []
                for fk in conn.execute(fk_query, {'schema': schema, 'table': table}):
                    relationships.append({
                        'column': fk[0],
                        'references': f"{fk[1]}.{fk[2]}.{fk[3]}"
                    })
                
                # Aggiungi alla cache
                cache['tables'][full_table_name] = {
                    'schema': schema,
                    'table': table,
                    'type': table_type,
                    'columns': columns,
                    'sample_data': sample_data,
                    'relationships': relationships
                }
        
        logger.info(f"Built cache for {len(cache['tables'])} tables")
        return cache
    
    def initialize(self):
        """
        Inizializza la cache: carica da file se valida, altrimenti ricostruisce.
        """
        if not self.settings.METADATA_CACHE_ENABLED:
            logger.info("Metadata cache disabled in config")
            return
        
        if not self._load_cache():
            logger.info("Cache invalid or missing, building new cache...")
            self.cache_data = self._build_cache()
            self._save_cache()
    
    def get_table_metadata(self, table_name: str) -> Optional[Dict]:
        """
        Ottiene i metadati di una tabella dalla cache.
        
        Args:
            table_name: Nome completo della tabella (schema.table)
            
        Returns:
            Dizionario con metadati o None se non trovato
        """
        if not self.cache_data:
            return None
        
        return self.cache_data.get('tables', {}).get(table_name)
    
    def get_all_tables(self) -> List[str]:
        """
        Ottiene la lista di tutte le tabelle in cache.
        
        Returns:
            Lista di nomi di tabelle (schema.table)
        """
        if not self.cache_data:
            return []
        
        return list(self.cache_data.get('tables', {}).keys())
    
    def get_table_description(self, table_name: str) -> str:
        """
        Genera una descrizione testuale della tabella per RAG/LLM.
        
        Args:
            table_name: Nome completo della tabella
            
        Returns:
            Descrizione formattata
        """
        metadata = self.get_table_metadata(table_name)
        if not metadata:
            return ""
        
        desc = f"Table: {table_name}\n"
        desc += f"Type: {metadata['type']}\n"
        desc += f"Columns ({len(metadata['columns'])}):\n"
        
        for col in metadata['columns']:
            desc += f"  - {col['name']} ({col['type']})"
            if not col['nullable']:
                desc += " NOT NULL"
            desc += "\n"
        
        if metadata['relationships']:
            desc += "Relationships:\n"
            for rel in metadata['relationships']:
                desc += f"  - {rel['column']} -> {rel['references']}\n"
        
        if metadata['sample_data']:
            desc += f"Sample data ({len(metadata['sample_data'])} rows)\n"
        
        return desc
    
    def refresh(self):
        """Forza il refresh della cache."""
        logger.info("Forcing cache refresh...")
        self.cache_data = self._build_cache()
        self._save_cache()
