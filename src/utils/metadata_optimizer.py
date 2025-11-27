"""
Metadata Optimizer for SQL Server
===================================
Questo modulo ispeziona il database SQL Server e genera automaticamente
le query SQL per creare Extended Properties, ottimizzando i metadati
per la comprensione dell'AI Agent.

Utilizza OpenAI per analizzare intelligentemente i dati e generare
descrizioni complete e contestuali.

Autore: SQL AI Optimization
Data: 2025-11-25
"""

import logging
from sqlalchemy import text
from typing import List, Dict, Tuple
from openai import OpenAI
from src.config import get_settings

logger = logging.getLogger(__name__)


class MetadataOptimizer:
    """
    Classe per ispezionare il database e generare query di ottimizzazione
    dei metadati tramite Extended Properties usando AI per analisi intelligente.
    """
    
    def __init__(self, engine):
        """
        Inizializza l'ottimizzatore con un engine SQLAlchemy.
        
        Args:
            engine: SQLAlchemy engine connesso al database
        """
        self.engine = engine
        self.schemas_info = []
        self.tables_info = []
        self.columns_info = []
        self.foreign_keys_info = []
        
        # Inizializza OpenAI client
        settings = get_settings()
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL
    
    def inspect_database(self) -> Dict:
        """
        Ispeziona il database per ottenere informazioni su schema, tabelle, colonne e relazioni.
        
        Returns:
            Dict con le informazioni raccolte
        """
        logger.info("Starting database inspection for metadata optimization...")
        
        with self.engine.connect() as conn:
            # 1. Ottieni informazioni sugli schema
            self._get_schemas(conn)
            
            # 2. Ottieni informazioni sulle tabelle
            self._get_tables(conn)
            
            # 3. Ottieni informazioni sulle colonne
            self._get_columns(conn)
            
            # 4. Ottieni informazioni sulle foreign keys
            self._get_foreign_keys(conn)
        
        logger.info(f"Database inspection complete: {len(self.tables_info)} tables, {len(self.columns_info)} columns")
        
        return {
            'schemas': self.schemas_info,
            'tables': self.tables_info,
            'columns': self.columns_info,
            'foreign_keys': self.foreign_keys_info
        }
    
    def _get_schemas(self, conn):
        """Ottiene la lista degli schema nel database."""
        query = text("""
            SELECT DISTINCT 
                SCHEMA_NAME
            FROM INFORMATION_SCHEMA.SCHEMATA
            WHERE SCHEMA_NAME NOT IN ('sys', 'INFORMATION_SCHEMA', 'guest', 'db_owner', 'db_accessadmin', 
                                       'db_securityadmin', 'db_ddladmin', 'db_backupoperator', 'db_datareader', 
                                       'db_datawriter', 'db_denydatareader', 'db_denydatawriter')
            ORDER BY SCHEMA_NAME
        """)
        
        result = conn.execute(query)
        self.schemas_info = [{'schema_name': row[0]} for row in result]
    
    def _get_tables(self, conn):
        """Ottiene informazioni su tutte le tabelle."""
        query = text("""
            SELECT 
                t.TABLE_SCHEMA,
                t.TABLE_NAME,
                t.TABLE_TYPE,
                -- Conta il numero di colonne
                (SELECT COUNT(*) 
                 FROM INFORMATION_SCHEMA.COLUMNS c 
                 WHERE c.TABLE_SCHEMA = t.TABLE_SCHEMA 
                   AND c.TABLE_NAME = t.TABLE_NAME) as COLUMN_COUNT
            FROM INFORMATION_SCHEMA.TABLES t
            WHERE t.TABLE_TYPE IN ('BASE TABLE', 'VIEW')
              AND t.TABLE_NAME <> 'sysdiagrams'
              AND t.TABLE_SCHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
            ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME
        """)
        
        result = conn.execute(query)
        self.tables_info = [
            {
                'schema': row[0],
                'table': row[1],
                'type': row[2],
                'column_count': row[3]
            }
            for row in result
        ]
    
    def _get_columns(self, conn):
        """Ottiene informazioni dettagliate su tutte le colonne."""
        query = text("""
            SELECT 
                c.TABLE_SCHEMA,
                c.TABLE_NAME,
                c.COLUMN_NAME,
                c.DATA_TYPE,
                c.IS_NULLABLE,
                c.CHARACTER_MAXIMUM_LENGTH,
                c.NUMERIC_PRECISION,
                c.NUMERIC_SCALE,
                -- Check if it's a primary key
                CASE 
                    WHEN pk.COLUMN_NAME IS NOT NULL THEN 1 
                    ELSE 0 
                END as IS_PRIMARY_KEY,
                -- Check if it's a foreign key
                CASE 
                    WHEN fk.COLUMN_NAME IS NOT NULL THEN 1 
                    ELSE 0 
                END as IS_FOREIGN_KEY
            FROM INFORMATION_SCHEMA.COLUMNS c
            LEFT JOIN (
                SELECT ku.TABLE_SCHEMA, ku.TABLE_NAME, ku.COLUMN_NAME
                FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
                JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                    ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
            ) pk ON c.TABLE_SCHEMA = pk.TABLE_SCHEMA 
                AND c.TABLE_NAME = pk.TABLE_NAME 
                AND c.COLUMN_NAME = pk.COLUMN_NAME
            LEFT JOIN (
                SELECT ku.TABLE_SCHEMA, ku.TABLE_NAME, ku.COLUMN_NAME
                FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
                JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                    ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                WHERE tc.CONSTRAINT_TYPE = 'FOREIGN KEY'
            ) fk ON c.TABLE_SCHEMA = fk.TABLE_SCHEMA 
                AND c.TABLE_NAME = fk.TABLE_NAME 
                AND c.COLUMN_NAME = fk.COLUMN_NAME
            WHERE c.TABLE_SCHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
            ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION
        """)
        
        result = conn.execute(query)
        self.columns_info = [
            {
                'schema': row[0],
                'table': row[1],
                'column': row[2],
                'data_type': row[3],
                'is_nullable': row[4],
                'max_length': row[5],
                'precision': row[6],
                'scale': row[7],
                'is_pk': bool(row[8]),
                'is_fk': bool(row[9])
            }
            for row in result
        ]
    
    def _get_foreign_keys(self, conn):
        """Ottiene informazioni sulle foreign keys."""
        query = text("""
            SELECT 
                fk.name AS FK_NAME,
                OBJECT_SCHEMA_NAME(fk.parent_object_id) AS FK_SCHEMA,
                OBJECT_NAME(fk.parent_object_id) AS FK_TABLE,
                COL_NAME(fkc.parent_object_id, fkc.parent_column_id) AS FK_COLUMN,
                OBJECT_SCHEMA_NAME(fk.referenced_object_id) AS REFERENCED_SCHEMA,
                OBJECT_NAME(fk.referenced_object_id) AS REFERENCED_TABLE,
                COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id) AS REFERENCED_COLUMN
            FROM sys.foreign_keys AS fk
            INNER JOIN sys.foreign_key_columns AS fkc 
                ON fk.object_id = fkc.constraint_object_id
            WHERE OBJECT_SCHEMA_NAME(fk.parent_object_id) NOT IN ('sys', 'INFORMATION_SCHEMA')
            ORDER BY FK_SCHEMA, FK_TABLE, FK_COLUMN
        """)
        
        result = conn.execute(query)
        self.foreign_keys_info = [
            {
                'fk_name': row[0],
                'fk_schema': row[1],
                'fk_table': row[2],
                'fk_column': row[3],
                'ref_schema': row[4],
                'ref_table': row[5],
                'ref_column': row[6]
            }
            for row in result
        ]
    
    def get_existing_extended_properties(self) -> Dict:
        """
        Recupera le Extended Properties esistenti dal database.
        
        Returns:
            Dict con chiavi 'tables' e 'columns' contenenti le descrizioni attuali.
        """
        logger.info("Fetching existing extended properties...")
        
        properties = {
            'tables': {},
            'columns': {}
        }
        
        with self.engine.connect() as conn:
            # 1. Table Properties
            query_tables = text("""
                SELECT 
                    s.name as [Schema],
                    t.name as [Table],
                    ep.value as [Description]
                FROM sys.extended_properties ep
                JOIN sys.tables t ON ep.major_id = t.object_id
                JOIN sys.schemas s ON t.schema_id = s.schema_id
                WHERE ep.minor_id = 0 
                  AND ep.name = 'MS_Description'
            """)
            
            result_tables = conn.execute(query_tables)
            for row in result_tables:
                key = f"{row[0]}.{row[1]}"
                properties['tables'][key] = str(row[2])
                
            # 2. Column Properties
            query_columns = text("""
                SELECT 
                    s.name as [Schema],
                    t.name as [Table],
                    c.name as [Column],
                    ep.value as [Description]
                FROM sys.extended_properties ep
                JOIN sys.tables t ON ep.major_id = t.object_id
                JOIN sys.schemas s ON t.schema_id = s.schema_id
                JOIN sys.columns c ON ep.major_id = c.object_id AND ep.minor_id = c.column_id
                WHERE ep.name = 'MS_Description'
            """)
            
            result_columns = conn.execute(query_columns)
            for row in result_columns:
                key = f"{row[0]}.{row[1]}.{row[2]}"
                properties['columns'][key] = str(row[3])
                
        return properties

    def _get_sample_data(self, schema: str, table: str, limit: int = 10) -> List[Dict]:
        """
        Ottiene dati di esempio da una tabella per l'analisi AI.
        
        Args:
            schema: Nome dello schema
            table: Nome della tabella
            limit: Numero massimo di righe da campionare
            
        Returns:
            Lista di dizionari rappresentanti le righe
        """
        try:
            with self.engine.connect() as conn:
                query = text(f"SELECT TOP {limit} * FROM [{schema}].[{table}]")
                result = conn.execute(query)
                
                # Converti in lista di dizionari
                columns = result.keys()
                rows = []
                for row in result:
                    row_dict = {}
                    for i, col in enumerate(columns):
                        value = row[i]
                        # Converti valori non serializzabili
                        if value is not None:
                            row_dict[col] = str(value)
                        else:
                            row_dict[col] = None
                    rows.append(row_dict)
                
                return rows
        except Exception as e:
            logger.warning(f"Could not get sample data from {schema}.{table}: {e}")
            return []
    
    def _analyze_table_with_ai(self, schema: str, table: str, table_type: str, 
                                column_count: int) -> str:
        """
        Usa AI per analizzare una tabella e generare una descrizione intelligente.
        
        Args:
            schema: Nome dello schema
            table: Nome della tabella
            table_type: Tipo di tabella (BASE TABLE, VIEW)
            column_count: Numero di colonne
            
        Returns:
            Descrizione generata dall'AI
        """
        try:
            # Ottieni dati di esempio
            sample_data = self._get_sample_data(schema, table, limit=5)
            
            # Ottieni info colonne per questa tabella
            table_columns = [
                col for col in self.columns_info 
                if col['schema'] == schema and col['table'] == table
            ]
            
            # Ottieni FKs per questa tabella
            table_fks = [
                fk for fk in self.foreign_keys_info
                if fk['fk_schema'] == schema and fk['fk_table'] == table
            ]
            
            # Costruisci prompt per l'AI
            prompt = f"""Analizza questa tabella SQL Server e genera una descrizione concisa ma completa (max 2-3 frasi):

**Schema:** {schema}
**Tabella:** {table}
**Tipo:** {table_type}
**Numero Colonne:** {column_count}

**Colonne:**
{self._format_columns_for_prompt(table_columns)}

**Foreign Keys (relazioni):**
{self._format_fks_for_prompt(table_fks)}

**Dati di Esempio (prime 5 righe):**
{self._format_sample_data_for_prompt(sample_data)}

Genera una descrizione in italiano che:
1. Spieghi cosa contiene la tabella
2. Specifichi il suo scopo nel database (dimensione/fatto/supporto)
3. Menzioni le relazioni principali se presenti

Rispondi SOLO con la descrizione, senza prefissi o note."""

            # Chiama OpenAI
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "Sei un esperto di database SQL Server e data warehousing. Genera descrizioni concise e tecnicamente accurate per metadati di database."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=300
            )
            
            description = response.choices[0].message.content.strip()
            logger.info(f"AI generated description for {schema}.{table}")
            return description
            
        except Exception as e:
            logger.error(f"AI analysis failed for {schema}.{table}: {e}")
            # Fallback alla descrizione base
            type_desc = "Tabella" if table_type == "BASE TABLE" else "Vista"
            return f"{type_desc} {table} con {column_count} colonne."
    
    def _analyze_column_with_ai(self, schema: str, table: str, column: str, 
                                 data_type: str, is_pk: bool, is_fk: bool) -> str:
        """
        Usa AI per analizzare una colonna e generare una descrizione intelligente.
        
        Args:
            schema: Nome dello schema
            table: Nome della tabella
            column: Nome della colonna
            data_type: Tipo di dato
            is_pk: Se è primary key
            is_fk: Se è foreign key
            
        Returns:
            Descrizione generata dall'AI
        """
        try:
            # Ottieni valori di esempio dalla colonna
            sample_values = self._get_column_sample_values(schema, table, column, limit=10)
            
            # Ottieni info FK se applicabile
            fk_info = None
            if is_fk:
                fk_info = next(
                    (fk for fk in self.foreign_keys_info 
                     if fk['fk_schema'] == schema 
                     and fk['fk_table'] == table 
                     and fk['fk_column'] == column),
                    None
                )
            
            # Costruisci prompt
            prompt = f"""Analizza questa colonna SQL Server e genera una descrizione concisa (max 1-2 frasi):

**Tabella:** {schema}.{table}
**Colonna:** {column}
**Tipo Dato:** {data_type}
**Primary Key:** {'Sì' if is_pk else 'No'}
**Foreign Key:** {'Sì' if is_fk else 'No'}
{f"**Riferisce:** {fk_info['ref_schema']}.{fk_info['ref_table']}.{fk_info['ref_column']}" if fk_info else ""}

**Valori di Esempio:**
{', '.join([str(v) for v in sample_values[:5]]) if sample_values else 'Nessun valore disponibile'}

Genera una descrizione in italiano che spieghi:
1. Cosa rappresenta la colonna
2. Il suo scopo/utilizzo
3. Eventuali valori codificati se presenti (es: A=Attivo, S=Sospeso)

Rispondi SOLO con la descrizione, senza prefissi."""

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "Sei un esperto di database. Genera descrizioni concise per colonne di database, interpretando i valori ed eventuali codifiche."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=150
            )
            
            description = response.choices[0].message.content.strip()
            return description
            
        except Exception as e:
            logger.warning(f"AI analysis failed for {schema}.{table}.{column}: {e}")
            # Fallback
            return self._generate_smart_column_description(column, data_type, is_pk, is_fk, schema, table)
    
    def _get_column_sample_values(self, schema: str, table: str, column: str, limit: int = 10) -> List:
        """Ottiene valori di esempio da una colonna."""
        try:
            with self.engine.connect() as conn:
                # Ottieni valori distinti
                query = text(f"SELECT DISTINCT TOP {limit} [{column}] FROM [{schema}].[{table}] WHERE [{column}] IS NOT NULL")
                result = conn.execute(query)
                return [row[0] for row in result]
        except Exception as e:
            logger.warning(f"Could not get sample values for {column}: {e}")
            return []
    
    def _format_columns_for_prompt(self, columns: List[Dict]) -> str:
        """Formatta le colonne per il prompt AI."""
        lines = []
        for col in columns[:15]:  # Limita a 15 colonne per non sovraccaricare
            pk_mark = " [PK]" if col['is_pk'] else ""
            fk_mark = " [FK]" if col['is_fk'] else ""
            lines.append(f"- {col['column']}: {col['data_type']}{pk_mark}{fk_mark}")
        
        if len(columns) > 15:
            lines.append(f"... e altre {len(columns) - 15} colonne")
        
        return '\n'.join(lines) if lines else "Nessuna colonna disponibile"
    
    def _format_fks_for_prompt(self, fks: List[Dict]) -> str:
        """Formatta le foreign keys per il prompt AI."""
        if not fks:
            return "Nessuna foreign key"
        
        lines = []
        for fk in fks:
            lines.append(f"- {fk['fk_column']} → {fk['ref_schema']}.{fk['ref_table']}.{fk['ref_column']}")
        
        return '\n'.join(lines)
    
    def _format_sample_data_for_prompt(self, sample_data: List[Dict]) -> str:
        """Formatta i dati di esempio per il prompt AI."""
        if not sample_data:
            return "Nessun dato disponibile"
        
        # Prendi solo le prime colonne per non sovraccaricare
        first_row = sample_data[0]
        cols_to_show = list(first_row.keys())[:8]  # Max 8 colonne
        
        lines = []
        lines.append(", ".join(cols_to_show))
        lines.append("-" * 50)
        
        for row in sample_data[:3]:  # Max 3 righe
            values = [str(row.get(col, ''))[:30] for col in cols_to_show]  # Tronca valori lunghi
            lines.append(", ".join(values))
        
        return '\n'.join(lines)
    
    def generate_optimization_queries(self, overrides: Dict = None, batch_size: int = 5, progress_callback=None) -> str:
        """
        Genera le query SQL per aggiungere le Extended Properties.
        Supporta l'elaborazione a batch per evitare limiti di token.
        """
        from datetime import datetime
        
        queries = []
        queries.append("-- Script generato automaticamente da SQL AI Assistant")
        queries.append(f"-- Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        queries.append("\n-- Assicurati di essere nel database corretto prima di eseguire lo script\n")
        
        # 1. Usa le tabelle già ispezionate
        if not self.tables_info:
            self.inspect_database()
            
        tables = self.tables_info
        total_tables = len(tables)
        
        # 2. Processa Tabelle in Batch
        processed_count = 0
        
        # Prepare overrides structure
        table_overrides = overrides.get('tables', {}) if overrides else {}
        column_overrides = overrides.get('columns', {}) if overrides else {}
        
        for i in range(0, total_tables, batch_size):
            batch_tables = tables[i:i+batch_size]
            
            # Update progress
            if progress_callback:
                progress_callback(processed_count / total_tables, f"Analisi AI: Tabelle {i+1}-{min(i+batch_size, total_tables)} di {total_tables}...")
            
            # Generate queries for this batch
            queries.append(self._generate_table_queries_batch(batch_tables, table_overrides))
            queries.append(self._generate_column_queries_batch(batch_tables, column_overrides))
            
            processed_count += len(batch_tables)
            
        # 3. Aggiungi query di verifica
        queries.append("\n-- Verifica")
        queries.append("SELECT * FROM fn_listextendedproperty(NULL, 'schema', 'dbo', 'table', default, NULL, NULL);")
        
        if progress_callback:
            progress_callback(1.0, "Generazione completata!")
            
        return "\n".join(queries)

    def _generate_table_queries_batch(self, tables: List[Dict], overrides: Dict) -> str:
        """Genera query per un batch specifico di tabelle."""
        queries = []
        
        for table_info in tables:
            schema = table_info['schema']
            table = table_info['table']
            table_type = table_info['type']
            col_count = table_info['column_count']
            
            key = f"{schema}.{table}"
            description = ""
            
            # 1. Check Override
            if key in overrides and overrides[key]:
                description = overrides[key]
            # 2. AI Analysis
            else:
                description = self._analyze_table_with_ai(schema, table, table_type, col_count)
                
            # Clean description
            description = description.replace("'", "''")
            
            # Generate SQL
            q = f"""
IF EXISTS (SELECT * FROM sys.extended_properties WHERE major_id = OBJECT_ID('{schema}.{table}') AND name = 'MS_Description')
    EXEC sp_updateextendedproperty @name = N'MS_Description', @value = N'{description}', @level0type = N'SCHEMA', @level0name = N'{schema}', @level1type = N'TABLE', @level1name = N'{table}';
ELSE
    EXEC sp_addextendedproperty @name = N'MS_Description', @value = N'{description}', @level0type = N'SCHEMA', @level0name = N'{schema}', @level1type = N'TABLE', @level1name = N'{table}';
GO"""
            queries.append(q)
            
        return "\n".join(queries)

    def _generate_column_queries_batch(self, tables: List[Dict], overrides: Dict) -> str:
        """Genera query colonne per un batch di tabelle."""
        queries = []
        
        for table_info in tables:
            schema = table_info['schema']
            table = table_info['table']
            
            # Get columns for this table from self.columns_info
            table_columns = [
                col for col in self.columns_info 
                if col['schema'] == schema and col['table'] == table
            ]
            
            for col_data in table_columns:
                col_name = col_data['column']
                col_key = f"{schema}.{table}.{col_name}"
                
                description = ""
                
                # 1. Check Override
                if col_key in overrides and overrides[col_key]:
                    description = overrides[col_key]
                # 2. AI Analysis
                else:
                    description = self._analyze_column_with_ai(
                        schema, table, col_name, 
                        col_data['data_type'], 
                        col_data['is_pk'], 
                        col_data['is_fk']
                    )
                
                description = description.replace("'", "''")
                
                q = f"""
IF EXISTS (SELECT * FROM sys.extended_properties WHERE major_id = OBJECT_ID('{schema}.{table}') AND minor_id = (SELECT column_id FROM sys.columns WHERE name = '{col_name}' AND object_id = OBJECT_ID('{schema}.{table}')) AND name = 'MS_Description')
    EXEC sp_updateextendedproperty @name = N'MS_Description', @value = N'{description}', @level0type = N'SCHEMA', @level0name = N'{schema}', @level1type = N'TABLE', @level1name = N'{table}', @level2type = N'COLUMN', @level2name = N'{col_name}';
ELSE
    EXEC sp_addextendedproperty @name = N'MS_Description', @value = N'{description}', @level0type = N'SCHEMA', @level0name = N'{schema}', @level1type = N'TABLE', @level1name = N'{table}', @level2type = N'COLUMN', @level2name = N'{col_name}';
GO"""
                queries.append(q)
                
        return "\n".join(queries)
    
    def _generate_header(self) -> str:
        """Genera l'intestazione dello script."""
        return """/*
================================================================================
SCRIPT GENERATO AUTOMATICAMENTE CON AI: Extended Properties Optimization
================================================================================
Questo script è stato generato automaticamente dall'AI Agent usando OpenAI per
analizzare intelligentemente il database e generare descrizioni complete basate
su: struttura delle tabelle, dati di esempio, relazioni e pattern riconosciuti.

✅  DESCRIZIONI COMPLETE: 
    - Le descrizioni sono state generate automaticamente dall'AI
    - Basate sull'analisi reale dei dati e della struttura
    - Includono interpretazione di codici e valori
    - Identificazione automatica di dimensioni, fatti e relazioni

⚠️  REVISIONE RACCOMANDATA: 
    - Rivedi le descrizioni per accuratezza business-specific
    - Modifica eventuali interpretazioni non corrette
    - Aggiungi dettagli specifici del dominio se necessario

Data Generazione: 2025-11-25
Generato con: OpenAI GPT per analisi intelligente
================================================================================
*/"""
    
    def _generate_table_queries(self, overrides: Dict = None) -> str:
        """Genera le query per aggiungere descrizioni alle tabelle usando AI o override."""
        queries = ["/*\n================================================================================\nSEZIONE 1: EXTENDED PROPERTIES PER TABELLE\n================================================================================\n*/\n"]
        
        logger.info(f"Generating descriptions for {len(self.tables_info)} tables...")
        
        for i, table in enumerate(self.tables_info, 1):
            schema = table['schema']
            table_name = table['table']
            table_type = table['type']
            col_count = table['column_count']
            key = f"{schema}.{table_name}"
            
            logger.info(f"Processing table {i}/{len(self.tables_info)}: {key}")
            
            description = ""
            
            # Check override first
            if overrides and key in overrides:
                description = overrides[key]
                logger.info(f"Using manual override for {key}")
            else:
                # Usa AI per generare descrizione
                description = self._analyze_table_with_ai(schema, table_name, table_type, col_count)
            
            # Escape single quotes nella descrizione
            description = description.replace("'", "''")
            
            query = f"""-- {schema}.{table_name}
EXEC sys.sp_addextendedproperty 
    @name = N'MS_Description', 
    @value = N'{description}',
    @level0type = N'SCHEMA', @level0name = N'{schema}',
    @level1type = N'TABLE',  @level1name = N'{table_name}';
"""
            queries.append(query)
        
        return "\n".join(queries)
    
    def _generate_column_queries(self, overrides: Dict = None) -> str:
        """Genera le query per aggiungere descrizioni alle colonne usando AI o override."""
        queries = ["/*\n================================================================================\nSEZIONE 2: EXTENDED PROPERTIES PER COLONNE\n================================================================================\n*/\n"]
        
        current_table = None
        col_count = 0
        total_cols = len(self.columns_info)
        
        logger.info(f"Generating descriptions for {total_cols} columns...")
        
        for col in self.columns_info:
            schema = col['schema']
            table = col['table']
            column = col['column']
            data_type = col['data_type']
            is_pk = col['is_pk']
            is_fk = col['is_fk']
            key = f"{schema}.{table}.{column}"
            
            col_count += 1
            
            # Aggiungi header quando cambia tabella
            if current_table != f"{schema}.{table}":
                current_table = f"{schema}.{table}"
                queries.append(f"\n-- Colonne di {current_table}")
                logger.info(f"Processing columns for {current_table}")
            
            description = ""
            
            # Check override first
            if overrides and key in overrides:
                description = overrides[key]
                # logger.info(f"Using manual override for {key}")
            else:
                # Usa AI per generare descrizione (con rate limiting ogni 5 colonne)
                if col_count % 5 == 0:
                    logger.info(f"Progress: {col_count}/{total_cols} columns processed")
                
                description = self._analyze_column_with_ai(schema, table, column, data_type, is_pk, is_fk)
            
            # Escape single quotes
            description = description.replace("'", "''")
            
            query = f"""EXEC sys.sp_addextendedproperty 
    @name = N'MS_Description', 
    @value = N'{description}',
    @level0type = N'SCHEMA', @level0name = N'{schema}',
    @level1type = N'TABLE',  @level1name = N'{table}',
    @level2type = N'COLUMN', @level2name = N'{column}';
"""
            queries.append(query)
        
        logger.info(f"Completed analysis of all {total_cols} columns")
        return "\n".join(queries)
    
    def _generate_smart_column_description(self, column: str, data_type: str, 
                                           is_pk: bool, is_fk: bool,
                                           schema: str, table: str) -> str:
        """
        Genera una descrizione intelligente per la colonna basata sul nome e tipo.
        """
        col_lower = column.lower()
        
        # Primary Key
        if is_pk:
            return f"Chiave primaria di {table}. Identificatore univoco."
        
        # Foreign Key
        if is_fk:
            # Cerca la tabella referenziata
            fk_info = next(
                (fk for fk in self.foreign_keys_info 
                 if fk['fk_schema'] == schema 
                 and fk['fk_table'] == table 
                 and fk['fk_column'] == column),
                None
            )
            if fk_info:
                return f"Foreign Key verso {fk_info['ref_schema']}.{fk_info['ref_table']}. Relazione con {fk_info['ref_table']}."
            else:
                return f"Foreign Key. [SPECIFICARE LA TABELLA REFERENZIATA]"
        
        # Campi comuni
        if 'key' in col_lower and data_type in ('int', 'bigint'):
            return f"Chiave surrogata. [DESCRIVI LA RELAZIONE O L'UTILIZZO]"
        
        if any(word in col_lower for word in ['data', 'date', 'dt']):
            return f"Data/timestamp. [DESCRIVI QUANDO VIENE REGISTRATA - es. data ordine, data inserimento, ecc.]"
        
        if any(word in col_lower for word in ['importo', 'prezzo', 'costo', 'totale', 'amount']):
            return f"Valore monetario ({data_type}). [SPECIFICA COSA RAPPRESENTA - es. prezzo listino, costo unitario, ecc.]"
        
        if any(word in col_lower for word in ['quantita', 'qty', 'qta']):
            return f"Quantità. [SPECIFICA L'UNITÀ DI MISURA]"
        
        if any(word in col_lower for word in ['stato', 'status', 'flag', 'is']):
            return f"Indicatore di stato/flag. [SPECIFICA I VALORI POSSIBILI - es. A=Attivo, S=Sospeso, ecc.]"
        
        if any(word in col_lower for word in ['nome', 'name', 'descrizione', 'description']):
            return f"Campo descrittivo: {column}."
        
        if any(word in col_lower for word in ['codice', 'code', 'cod']):
            return f"Codice identificativo. [SPECIFICA IL SISTEMA/FORMATO]"
        
        # Default
        return f"Campo {column} ({data_type}). [AGGIUNGI DESCRIZIONE SPECIFICA]"
    
    def _generate_verification_queries(self) -> str:
        """Genera le query per verificare le Extended Properties create."""
        return """/*
================================================================================
SEZIONE 3: QUERY DI VERIFICA
================================================================================
Usa queste query per verificare che le Extended Properties siano state create correttamente
*/

-- Conta le tabelle con e senza descrizione
SELECT 
    'Tabelle con descrizione' as Tipo,
    COUNT(*) as Numero
FROM sys.extended_properties ep
JOIN sys.objects o ON ep.major_id = o.object_id
WHERE ep.name = 'MS_Description' AND ep.minor_id = 0 AND o.type = 'U'

UNION ALL

SELECT 
    'Tabelle senza descrizione' as Tipo,
    COUNT(*) as Numero
FROM sys.objects o
LEFT JOIN sys.extended_properties ep ON ep.major_id = o.object_id AND ep.minor_id = 0 AND ep.name = 'MS_Description'
WHERE o.type = 'U' 
  AND OBJECT_SCHEMA_NAME(o.object_id) NOT IN ('sys', 'INFORMATION_SCHEMA')
  AND ep.value IS NULL;

-- Mostra tutte le Extended Properties delle TABELLE
SELECT 
    SCHEMA_NAME(o.schema_id) AS [Schema],
    o.name AS [Tabella],
    ep.value AS [Descrizione]
FROM sys.extended_properties ep
JOIN sys.objects o ON ep.major_id = o.object_id
WHERE ep.name = 'MS_Description' 
    AND ep.minor_id = 0
    AND o.type = 'U'
ORDER BY [Schema], [Tabella];

-- Mostra tutte le Extended Properties delle COLONNE
SELECT 
    SCHEMA_NAME(o.schema_id) AS [Schema],
    o.name AS [Tabella],
    c.name AS [Colonna],
    ep.value AS [Descrizione]
FROM sys.extended_properties ep
JOIN sys.objects o ON ep.major_id = o.object_id
JOIN sys.columns c ON ep.major_id = c.object_id AND ep.minor_id = c.column_id
WHERE ep.name = 'MS_Description'
    AND ep.minor_id > 0
    AND o.type = 'U'
ORDER BY [Schema], [Tabella], c.column_id;

/*
================================================================================
FINE SCRIPT
================================================================================
*/"""
    
    def save_queries_to_file(self, filepath: str) -> str:
        """
        Salva le query generate in un file SQL.
        
        Args:
            filepath: Percorso dove salvare il file
            
        Returns:
            Percorso del file salvato
        """
        queries = self.generate_optimization_queries()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(queries)
        
        logger.info(f"Optimization queries saved to: {filepath}")
        return filepath
