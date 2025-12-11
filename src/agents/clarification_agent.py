"""
Clarification Agent
===================
Agente che analizza la query utente e rileva ambiguità,
ponendo domande chiarificatrici quando necessario.

Features:
- Rilevamento ambiguità nella query
- Ricerca web per termini sconosciuti
- Domande generate dall'AI
- Integrazione con modalità interattiva
"""

import logging
from typing import Dict, List
from langchain_openai import ChatOpenAI
from src.config import get_settings
from src.state import AgentState
from src.prompts import CLARIFICATION_PROMPT
from src.utils.web_search_tool import get_web_search_tool
from src.utils.metadata_cache import MetadataCache
from src.utils.conversation_memory import ConversationMemoryManager

logger = logging.getLogger(__name__)


def create_clarification_node(metadata_cache: MetadataCache):
    """
    Crea il nodo clarification agent.
    
    Args:
        metadata_cache: Cache dei metadati per analizzare schema
        
    Returns:
        Funzione nodo per il grafo
    """
    settings = get_settings()
    
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        temperature=0.3,  # Leggermente più creativo per generare domande
        openai_api_key=settings.OPENAI_API_KEY
    )
    
    web_search = get_web_search_tool()
    
    def run_clarification_agent(state: AgentState) -> Dict:
        """
        Analizza la query e richiede chiarimenti se necessario.
        
        Args:
            state: Stato corrente
            
        Returns:
            Aggiornamenti allo stato
        """
        print("--- CLARIFICATION AGENT ---")
        
        # Se modalità interattiva è disabilitata, skip
        if not state.get('interactive_mode_enabled', False):
            logger.debug("Interactive mode disabled, skipping clarification")
            return {
                'clarification_needed': False,
                'clarification_questions': [],
                'clarification_answers': {}
            }
        
        # Se ci sono già risposte dall'utente, skip
        if state.get('clarification_answers'):
            logger.info("User provided clarifications, proceeding")
            return {
                'clarification_needed': False
            }
        
        user_query = state['user_query']
        
        # Ottieni lista di tutte le tabelle e colonne
        all_tables = metadata_cache.get_all_tables()
        
        # Costruisci contesto per l'AI
        schema_summary = f"Database has {len(all_tables)} tables: {', '.join(all_tables[:10])}..."
        
        # Prompt per rilevare ambiguità
        prompt = CLARIFICATION_PROMPT.format(
            user_query=user_query,
            schema_summary=schema_summary
        )

        try:
            response = llm.invoke(prompt)
            response_text = response.content.strip()
            
            # Check se servono chiarimenti
            if "NO_CLARIFICATION_NEEDED" in response_text:
                logger.info("No clarifications needed for query")
                return {
                    'clarification_needed': False,
                    'clarification_questions': [],
                    'clarification_answers': {}
                }
            
            # Estrai domande
            questions = []
            for line in response_text.split('\n'):
                line = line.strip()
                if line.startswith('Q:'):
                    question = line[2:].strip()
                    if question:
                        questions.append(question)
            
            # NEW: Filtra domande già risponde usando la memoria conversazionale
            memory_manager = ConversationMemoryManager()
            persistent_clarifications = state.get('persistent_clarifications', {})
            known_metrics = state.get('known_metrics', {})
            
            filtered_questions = []
            for question in questions:
                if not memory_manager.should_skip_clarification(
                    question, 
                    persistent_clarifications, 
                    known_metrics
                ):
                    filtered_questions.append(question)
                else:
                    logger.info(f"Skipped duplicate question: {question}")
            
            questions = filtered_questions
            
            # Se ci sono termini sconosciuti, prova ricerca web
            # (implementazione semplificata - potrebbe essere più sofisticata)
            if web_search.is_available() and len(questions) < 3:
                # Cerca keywords che potrebbero non essere nel database
                # Questo è un esempio semplice - in produzione sarebbe più sofisticato
                for word in user_query.split():
                    if len(word) > 4 and word.upper() not in schema_summary.upper():
                        # Potenzialmente un termine tecnico
                        definition = web_search.search_term_meaning(word, "business intelligence")
                        if definition:
                            questions.append(
                                f"Ho trovato online che '{word}' significa: {definition[:100]}... "
                                f"È corretto nel tuo contesto?"
                            )
                            break  # Max 1 ricerca web per non sovraccaricare
            
            if questions:
                logger.info(f"Generated {len(questions)} clarification questions (after filtering)")
                return {
                    'clarification_needed': True,
                    'clarification_questions': questions[:3],  # Max 3 domande
                    'clarification_answers': {}
                }
            else:
                logger.info("No clarification needed (all questions filtered or none generated)")
                return {
                    'clarification_needed': False,
                    'clarification_questions': [],
                    'clarification_answers': {}
                }
                
        except Exception as e:
            logger.error(f"Clarification agent error: {e}")
            # In caso di errore, non bloccare il flusso
            return {
                'clarification_needed': False,
                'clarification_questions': [],
                'clarification_answers': {}
            }
    
    return run_clarification_agent
