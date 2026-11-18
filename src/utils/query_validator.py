"""
Query Validator
===============
Layer di validazione per query SQL prima dell'esecuzione.
Previene errori comuni e anti-patterns specifici del database.

Features:
- Syntax validation (basic)
- Table/column existence check
- Anti-pattern detection (SELECT *, JOIN FATTI-FATTI, etc.)
- Suggested fixes per errori comuni
"""

import logging
import sqlparse
from typing import Dict, List, Optional
from sqlalchemy import Engine, inspect
import re

from src.utils.sql_guard import UnsafeQueryError, ensure_read_only

logger = logging.getLogger(__name__)


class QueryValidator:
    """
    Valida query SQL prima dell'esecuzione.
    """
    
    # Anti-patterns specifici per questo database
    FORBIDDEN_TABLE_JOINS = [
        ('FATTI.FACT_TRANSACTIONS', 'FATTI.FACT_BUDGET'),
    ]
    
    def __init__(self, engine: Engine, available_tables: List[str]):
        """
        Inizializza il validator.
        
        Args:
            engine: SQLAlchemy engine per check esistenza tabelle/colonne
            available_tables: Lista di tabelle disponibili nel database
        """
        self.engine = engine
        self.available_tables = set(available_tables)
        self.inspector = inspect(engine)
    
    def validate(self, sql_query: str) -> Dict:
        """
        Valida una query SQL.
        
        Args:
            sql_query: Query SQL da validare
            
        Returns:
            Dict con:
                - is_valid: bool
                - errors: List[str] - errori critici
                - warnings: List[str] - warnings non bloccanti
                - suggested_fixes: List[str] - suggerimenti
        """
        result = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'suggested_fixes': []
        }

        # 0. Security gate: the query must be a single read-only statement.
        try:
            sql_query = ensure_read_only(sql_query)
        except UnsafeQueryError as exc:
            result['is_valid'] = False
            result['errors'].append(str(exc))
            result['suggested_fixes'].append(
                "Use a single SELECT or WITH ... SELECT statement."
            )
            return result

        # 1. Check sintassi base
        try:
            parsed = sqlparse.parse(sql_query)
            if not parsed or len(parsed) == 0:
                result['is_valid'] = False
                result['errors'].append("Query syntax is invalid or empty")
                return result
        except Exception as e:
            result['is_valid'] = False
            result['errors'].append(f"Syntax error: {str(e)}")
            return result
        
        # 2. Check SELECT *
        if self._has_select_star(sql_query):
            result['warnings'].append("Using SELECT * is discouraged, prefer explicit column names")
            result['suggested_fixes'].append("Replace SELECT * with explicit column names")
        
        # 3. Check esistenza tabelle
        referenced_tables = self._extract_table_names(sql_query)
        missing_tables = [t for t in referenced_tables if t not in self.available_tables]
        
        if missing_tables:
            result['is_valid'] = False
            result['errors'].append(f"Tables not found: {', '.join(missing_tables)}")
            result['suggested_fixes'].append(f"Check table names. Available tables: {', '.join(list(self.available_tables)[:5])}...")
        
        # 4. Check JOIN tra tabelle FATTI (VIETATO)
        if self._has_forbidden_fact_join(sql_query, referenced_tables):
            result['is_valid'] = False
            result['errors'].append(
                "FORBIDDEN: Cannot JOIN FATTI.FACT_TRANSACTIONS with FATTI.FACT_BUDGET"
            )
            result['suggested_fixes'].append(
                "Use TWO SEPARATE queries: one for EFFETTIVI, one for PREVISTI. "
                "These fact tables use different date fields and should never be joined."
            )
        
        # 5. Check query molto lunghe senza WHERE (potenziale timeout)
        if not self._has_where_clause(sql_query):
            # Check se interroga tabelle grandi
            large_tables = ['FATTI.FACT_TRANSACTIONS', 'FATTI.FACT_BUDGET']
            if any(lt in referenced_tables for lt in large_tables):
                result['warnings'].append(
                    "Query on large fact tables without WHERE clause may be slow"
                )
                result['suggested_fixes'].append(
                    "Consider adding a date filter (e.g., WHERE YEAR(TRANSACTION_DATE) = 2024)"
                )
        
        # 6. Check colonne (se possibile)
        # Questo è più complesso e potrebbe richiedere parsing avanzato
        # Per ora lo saltiamo, ma può essere aggiunto in futuro
        
        return result
    
    def _has_select_star(self, sql_query: str) -> bool:
        """Check se la query usa SELECT * (anche con TOP/DISTINCT)."""
        pattern = r'SELECT\s+(?:(?:DISTINCT|ALL)\s+|TOP\s+\d+\s+)*\*'
        return bool(re.search(pattern, sql_query, re.IGNORECASE))
    
    def _extract_table_names(self, sql_query: str) -> List[str]:
        """
        Estrae i nomi delle tabelle dalla query.
        Semplice implementazione che cerca pattern FROM/JOIN.
        
        Returns:
            Lista di nomi tabelle (schema.table format)
        """
        tables = set()
        
        # Pattern per FROM clause
        from_pattern = r'FROM\s+\[?(\w+)\]?\.\[?(\w+)\]?'
        from_matches = re.findall(from_pattern, sql_query, re.IGNORECASE)
        for schema, table in from_matches:
            tables.add(f"{schema}.{table}")
        
        # Pattern per JOIN clause  
        join_pattern = r'JOIN\s+\[?(\w+)\]?\.\[?(\w+)\]?'
        join_matches = re.findall(join_pattern, sql_query, re.IGNORECASE)
        for schema, table in join_matches:
            tables.add(f"{schema}.{table}")
        
        return list(tables)
    
    def _has_forbidden_fact_join(self, sql_query: str, referenced_tables: List[str]) -> bool:
        """
        Check se la query contiene JOIN vietati tra tabelle FATTI.
        
        Args:
            sql_query: Query SQL
            referenced_tables: Tabelle referenziate nella query
            
        Returns:
            True se contiene JOIN vietato
        """
        # Check se entrambe le tabelle fatti sono presenti
        for table1, table2 in self.FORBIDDEN_TABLE_JOINS:
            if table1 in referenced_tables and table2 in referenced_tables:
                # Verifica che ci sia effettivamente un JOIN tra le due
                # (potrebbero essere in due query separate con UNION)
                if 'UNION' not in sql_query.upper():
                    return True
        
        return False
    
    def _has_where_clause(self, sql_query: str) -> bool:
        """Check se la query ha una clausola WHERE."""
        return bool(re.search(r'\bWHERE\b', sql_query, re.IGNORECASE))
    
    def auto_fix(self, sql_query: str, validation_result: Dict) -> Optional[str]:
        """
        Tenta di fixare automaticamente alcuni errori comuni.
        
        Args:
            sql_query: Query originale
            validation_result: Risultato della validazione
            
        Returns:
            Query corretta o None se non può fixare
        """
        # Per ora implementiamo solo fix semplici
        # Fix SELECT * -> SELECT explicit columns (richiede più contesto, skip per ora)
        # Fix case sensitivity tabelle (può essere fatto)
        
        # Questo metodo può essere espanso in futuro
        # Per ora ritorniamo None per dire "non posso auto-fixare"
        return None
