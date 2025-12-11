"""
Web Search Tool
===============
Tool per ricercare termini online per disambiguare query utente.
Supporta Tavily (paid, high quality) e DuckDuckGo (free, basic).

Features:
- Ricerca definizioni di termini business/tecnici
- Cache dei risultati per evitare ricerche duplicate
- Fallback automatico tra providers
"""

import logging
from typing import Optional, Dict
from functools import lru_cache
from src.config import get_settings

logger = logging.getLogger(__name__)


class WebSearchTool:
    """
    Wrapper per ricerca web con supporto multi-provider.
    """
    
    def __init__(self):
        """Inizializza il tool di ricerca web."""
        self.settings = get_settings()
        self._tavily_client = None
        self._duckduckgo_available = False
        
        # Inizializza provider disponibili
        if self.settings.USE_TAVILY and self.settings.TAVILY_API_KEY:
            try:
                from tavily import TavilyClient
                self._tavily_client = TavilyClient(api_key=self.settings.TAVILY_API_KEY)
                logger.info("Tavily search initialized")
            except Exception as e:
                logger.warning(f"Could not initialize Tavily: {e}")
        
        # Check DuckDuckGo availability
        try:
            from duckduckgo_search import DDGS
            self._duckduckgo_available = True
            logger.info("DuckDuckGo search available")
        except Exception as e:
            logger.warning(f"DuckDuckGo not available: {e}")
    
    @lru_cache(maxsize=100)
    def search_term_meaning(self, term: str, context: str = "business intelligence") -> Optional[str]:
        """
        Cerca il significato di un termine online.
        
        Args:
            term: Termine da cercare
            context: Contesto della ricerca (es. "business intelligence", "database")
            
        Returns:
            Definizione/spiegazione del termine o None se non trovato
        """
        if not self.settings.WEB_SEARCH_ENABLED:
            logger.debug("Web search disabled in config")
            return None
        
        # Costruisci query di ricerca
        search_query = f"{term} meaning {context}"
        
        # Prova Tavily se disponibile
        if self._tavily_client:
            try:
                result = self._search_with_tavily(search_query)
                if result:
                    logger.info(f"Found definition for '{term}' via Tavily")
                    return result
            except Exception as e:
                logger.warning(f"Tavily search failed: {e}")
        
        # Fallback a DuckDuckGo
        if self._duckduckgo_available:
            try:
                result = self._search_with_duckduckgo(search_query)
                if result:
                    logger.info(f"Found definition for '{term}' via DuckDuckGo")
                    return result
            except Exception as e:
                logger.warning(f"DuckDuckGo search failed: {e}")
        
        logger.warning(f"Could not find definition for '{term}'")
        return None

    def search_web(self, query: str, max_results: int = 3) -> Optional[str]:
        """
        Esegue una ricerca web generica.
        
        Args:
            query: Query di ricerca
            max_results: Numero massimo di risultati
            
        Returns:
            Stringa con i risultati concatenati o None
        """
        if not self.settings.WEB_SEARCH_ENABLED:
            logger.debug("Web search disabled in config")
            return None
            
        # Prova Tavily se disponibile
        if self._tavily_client:
            try:
                response = self._tavily_client.search(
                    query=query,
                    search_depth="basic",
                    max_results=max_results
                )
                if response and 'results' in response:
                    summaries = []
                    for result in response['results']:
                        content = result.get('content', '')
                        url = result.get('url', '')
                        if content:
                            summaries.append(f"Source ({url}):\n{content}")
                    
                    if summaries:
                        return "\n\n".join(summaries)
            except Exception as e:
                logger.warning(f"Tavily generic search failed: {e}")
        
        # Fallback a DuckDuckGo
        if self._duckduckgo_available:
            try:
                from duckduckgo_search import DDGS
                with DDGS() as ddgs:
                    results = list(ddgs.text(query, max_results=max_results))
                    if results:
                        summaries = []
                        for result in results:
                            body = result.get('body', '')
                            href = result.get('href', '')
                            if body:
                                summaries.append(f"Source ({href}):\n{body}")
                        
                        if summaries:
                            return "\n\n".join(summaries)
            except Exception as e:
                logger.warning(f"DuckDuckGo generic search failed: {e}")
                
        return None
    
    def _search_with_tavily(self, query: str) -> Optional[str]:
        """
        Effettua ricerca con Tavily API.
        
        Args:
            query: Query di ricerca
            
        Returns:
            Risultato formattato o None
        """
        try:
            response = self._tavily_client.search(
                query=query,
                search_depth="basic",
                max_results=3
            )
            
            # Estrai i risultati più rilevanti
            if response and 'results' in response and response['results']:
                # Prendi i primi 2 risultati
                summaries = []
                for result in response['results'][:2]:
                    content = result.get('content', '')
                    if content:
                        # Tronca a max 200 caratteri
                        summaries.append(content[:200] + "..." if len(content) > 200 else content)
                
                if summaries:
                    return "\n".join(summaries)
            
            return None
        except Exception as e:
            logger.error(f"Tavily search error: {e}")
            return None
    
    def _search_with_duckduckgo(self, query: str) -> Optional[str]:
        """
        Effettua ricerca con DuckDuckGo.
        
        Args:
            query: Query di ricerca
            
        Returns:
            Risultato formattato o None
        """
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=3))
                
                if results:
                    # Prendi i primi 2 risultati
                    summaries = []
                    for result in results[:2]:
                        body = result.get('body', '')
                        if body:
                            # Tronca a max 150 caratteri
                            summaries.append(body[:150] + "..." if len(body) > 150 else body)
                    
                    if summaries:
                        return "\n".join(summaries)
            
            return None
        except Exception as e:
            logger.error(f"DuckDuckGo search error: {e}")
            return None
    
    def is_available(self) -> bool:
        """
        Verifica se almeno un provider è disponibile.
        
        Returns:
            True se può effettuare ricerche
        """
        return (self._tavily_client is not None) or self._duckduckgo_available


# Singleton instance
_web_search_tool: Optional[WebSearchTool] = None


def get_web_search_tool() -> WebSearchTool:
    """
    Ottiene l'istanza singleton del web search tool.
    
    Returns:
        Istanza di WebSearchTool
    """
    global _web_search_tool
    if _web_search_tool is None:
        _web_search_tool = WebSearchTool()
    return _web_search_tool
