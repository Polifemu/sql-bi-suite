"""
Conversation Memory Manager
============================
Gestisce la memoria conversazionale cross-query per mantenere contesto
tra domande successive nella stessa sessione di chat.

Features:
- Mantiene storia delle ultime N query
- Accumula chiarimenti forniti dall'utente
- Estrae e memorizza metriche definite
- Genera riassunti contestuali per gli agenti
"""

from typing import Dict, List, Any, Optional
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class ConversationMemoryManager:
    """
    Gestisce la memoria conversazionale tra query multiple.
    """
    
    def __init__(self, max_history: int = 5):
        """
        Inizializza il manager.
        
        Args:
            max_history: Numero massimo di query da mantenere in memoria
        """
        self.max_history = max_history
    
    def add_query_to_history(
        self, 
        current_history: List[Dict[str, Any]], 
        user_query: str,
        sql_query: str = "",
        result_summary: str = "",
        clarifications: Dict[str, str] = None
    ) -> List[Dict[str, Any]]:
        """
        Aggiunge la query corrente alla storia.
        
        Args:
            current_history: Storia esistente
            user_query: Query dell'utente
            sql_query: Query SQL generata
            result_summary: Riassunto dei risultati
            clarifications: Eventuali chiarimenti forniti
            
        Returns:
            Storia aggiornata (limitata a max_history)
        """
        new_entry = {
            "user_query": user_query,
            "sql_query": sql_query,
            "result_summary": result_summary,
            "clarifications": clarifications or {},
            "timestamp": datetime.now().isoformat()
        }
        
        updated_history = current_history + [new_entry]
        
        # Mantieni solo le ultime N query
        if len(updated_history) > self.max_history:
            updated_history = updated_history[-self.max_history:]
        
        logger.info(f"Added query to history. Total entries: {len(updated_history)}")
        return updated_history
    
    def get_relevant_context(
        self, 
        current_query: str, 
        history: List[Dict[str, Any]]
    ) -> str:
        """
        Estrae contesto rilevante dalla storia per la query corrente.
        
        Args:
            current_query: Query corrente
            history: Storia conversazionale
            
        Returns:
            Stringa con contesto rilevante
        """
        if not history:
            return ""
        
        # Parole chiave che indicano riferimenti a query precedenti
        reference_keywords = [
            "anche", "inoltre", "sempre", "pure", "ancora",
            "invece", "confronta", "rispetto", "come prima",
            "stesso", "stessa", "precedente", "scorso"
        ]
        
        query_lower = current_query.lower()
        has_reference = any(keyword in query_lower for keyword in reference_keywords)
        
        if not has_reference and len(history) == 1:
            # Prima query dopo una sola, includi sempre il contesto
            has_reference = True
        
        if not has_reference:
            # Mostra solo l'ultima query per contesto generale
            last_entry = history[-1]
            return f"Query precedente: '{last_entry['user_query']}'"
        
        # Costruisci contesto dettagliato
        context_parts = ["Conversazione precedente:"]
        
        for idx, entry in enumerate(history[-3:], 1):  # Ultime 3 query
            context_parts.append(
                f"{idx}. User: '{entry['user_query']}'"
            )
            if entry.get('result_summary'):
                context_parts.append(f"   Risultato: {entry['result_summary']}")
            if entry.get('clarifications'):
                clarif_str = ", ".join(
                    f"{k}={v}" for k, v in entry['clarifications'].items()
                )
                context_parts.append(f"   Chiarimenti: {clarif_str}")
        
        return "\n".join(context_parts)
    
    def merge_clarifications(
        self, 
        existing: Dict[str, str], 
        new: Dict[str, str]
    ) -> Dict[str, str]:
        """
        Unisce chiarimenti esistenti con nuovi, senza sovrascrivere.
        
        Args:
            existing: Chiarimenti già memorizzati
            new: Nuovi chiarimenti da aggiungere
            
        Returns:
            Dizionario unificato
        """
        merged = existing.copy()
        
        for key, value in new.items():
            if key not in merged and value:  # Aggiungi solo se non esiste e non è vuoto
                merged[key] = value
                logger.info(f"Added clarification: {key} = {value}")
        
        return merged
    
    def extract_metrics_from_clarifications(
        self, 
        clarifications: Dict[str, str]
    ) -> Dict[str, str]:
        """
        Estrae definizioni di metriche dai chiarimenti.
        
        Args:
            clarifications: Chiarimenti forniti dall'utente
            
        Returns:
            Dizionario di metriche estratte
        """
        metrics = {}
        
        # Parole chiave che indicano definizioni di metriche
        metric_indicators = ["ricavi", "vendite", "costi", "margine", "utile", "profitto"]
        
        for question, answer in clarifications.items():
            question_lower = question.lower()
            
            # Se la domanda contiene un indicatore di metrica
            for indicator in metric_indicators:
                if indicator in question_lower:
                    metrics[indicator] = answer
                    logger.info(f"Extracted metric: {indicator} = {answer}")
                    break
        
        return metrics
    
    def build_context_summary(
        self, 
        history: List[Dict[str, Any]],
        known_metrics: Dict[str, str]
    ) -> str:
        """
        Genera un riassunto compatto del contesto conversazionale.
        
        Args:
            history: Storia delle query
            known_metrics: Metriche già definite
            
        Returns:
            Stringa con riassunto del contesto
        """
        if not history and not known_metrics:
            return ""
        
        summary_parts = []
        
        # Aggiungi metriche conosciute
        if known_metrics:
            metrics_str = ", ".join(f"{k}={v}" for k, v in known_metrics.items())
            summary_parts.append(f"Metriche definite: {metrics_str}")
        
        # Aggiungi sommario delle ultime query
        if history:
            recent_queries = [entry['user_query'] for entry in history[-2:]]
            queries_str = " → ".join(recent_queries)
            summary_parts.append(f"Query recenti: {queries_str}")
        
        return " | ".join(summary_parts)
    
    def should_skip_clarification(
        self,
        question: str,
        persistent_clarifications: Dict[str, str],
        known_metrics: Dict[str, str]
    ) -> bool:
        """
        Determina se una domanda di chiarimento può essere saltata
        perché già risposta in precedenza.
        
        Args:
            question: Domanda da verificare
            persistent_clarifications: Chiarimenti già forniti
            known_metrics: Metriche già definite
            
        Returns:
            True se la domanda può essere saltata
        """
        question_lower = question.lower()
        
        # Check se la domanda è già stata posta
        for past_question, answer in persistent_clarifications.items():
            if self._questions_are_similar(question_lower, past_question.lower()):
                logger.info(f"Skipping duplicate clarification: {question}")
                return True
        
        # Check se riguarda una metrica già definita
        for metric in known_metrics.keys():
            if metric in question_lower:
                logger.info(f"Skipping clarification for known metric: {metric}")
                return True
        
        return False
    
    def _questions_are_similar(self, q1: str, q2: str) -> bool:
        """
        Determina se due domande sono simili (euristica semplice).
        
        Args:
            q1, q2: Domande da confrontare (lowercase)
            
        Returns:
            True se sono simili
        """
        # Estrai parole chiave (rimozione stopwords italiane comuni)
        stopwords = {"il", "la", "di", "da", "a", "in", "per", "con", "su", "è", "sono", "o", "e"}
        
        words1 = set(q1.split()) - stopwords
        words2 = set(q2.split()) - stopwords
        
        # Se oltre il 60% delle parole combaciano, sono simili
        if not words1 or not words2:
            return False
        
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        
        similarity = intersection / union if union > 0 else 0
        
        return similarity > 0.6
    
    def create_enhanced_user_query(
        self,
        current_query: str,
        conversation_context: str,
        persistent_clarifications: Dict[str, str]
    ) -> str:
        """
        Crea una versione arricchita della query utente includendo
        il contesto conversazionale per gli agenti downstream.
        
        Args:
            current_query: Query originale dell'utente
            conversation_context: Contesto dalla conversazione
            persistent_clarifications: Chiarimenti memorizzati
            
        Returns:
            Query arricchita
        """
        enhanced_parts = [f"Query utente: {current_query}"]
        
        if conversation_context:
            enhanced_parts.append(f"\nContesto: {conversation_context}")
        
        if persistent_clarifications:
            clarif_str = "; ".join(
                f"{k}: {v}" for k, v in persistent_clarifications.items()
            )
            enhanced_parts.append(f"\nChiarimenti utente: {clarif_str}")
        
        return "\n".join(enhanced_parts)
