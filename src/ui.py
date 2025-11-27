import streamlit as st
import plotly.graph_objects as go
import json
import pandas as pd
from io import StringIO

class UIManager:
    @staticmethod
    def setup_page():
        st.set_page_config(
            page_title="SQL BI Assistant",
            page_icon="🤖",
            layout="wide"
        )
        
        # Custom CSS
        st.markdown("""
            <style>
            .stChatMessage {
                background-color: #000000;
                border-radius: 10px;
                padding: 10px;
                margin: 5px 0;
            }
            .user-message {
                background-color: #000000;
            }
            .assistant-message {
                background-color: #000000;
            }
            </style>
        """, unsafe_allow_html=True)

    @staticmethod
    def render_sidebar(table_list, reset_callback):
        with st.sidebar:
            st.header("🗄️ Database Info")
            st.success("Connesso")
            
            # Organize tables
            facts = []
            dims = []
            others = []
            
            for table in table_list:
                upper_table = table.upper()
                if "FATTI" in upper_table or "FACT" in upper_table:
                    facts.append(table)
                elif "DIM" in upper_table:
                    dims.append(table)
                else:
                    others.append(table)
            
            with st.expander("📊 Fatti (Facts)", expanded=True):
                for t in sorted(facts):
                    st.code(t)
                    
            with st.expander("📏 Dimensioni (Dimensions)", expanded=True):
                for t in sorted(dims):
                    st.code(t)
            
            if others:
                with st.expander("📎 Altre Tabelle"):
                    for t in sorted(others):
                        st.code(t)
            
            # Mostra query di ottimizzazione se disponibili
            if 'optimization_queries' in st.session_state:
                st.markdown("---")
                with st.expander("✨ Query Ottimizzazione Metadati (AI)", expanded=False):
                    st.markdown("""
                    **🤖 Query Generate con AI**
                    
                    Queste query sono state generate automaticamente dall'AI Agent usando OpenAI per analizzare il database:
                    - Analisi intelligente della struttura
                    - Campionamento dati reali
                    - Interpretazione automatica di codici e valori
                    - Identificazione relazioni e pattern
                    
                    **Come usarle:**
                    1. Scarica o copia le query qui sotto
                    2. Apri SQL Server Management Studio
                    3. (Opzionale) Rivedi le descrizioni generate
                    4. Esegui lo script per ottimizzare i metadati
                    
                    ⚠️ **Nota:** Le query non vengono eseguite automaticamente perché richiedono permessi speciali.
                    """)
                    
                    # Mostra percorso file se salvato
                    if 'sql_file_path' in st.session_state:
                        st.success(f"📁 File salvato: `{st.session_state.sql_file_path}`")
                    
                    st.code(st.session_state.optimization_queries, language="sql")
                    
                    st.download_button(
                        label="📥 Scarica Query SQL",
                        data=st.session_state.optimization_queries,
                        file_name="extended_properties_optimization.sql",
                        mime="text/plain",
                        use_container_width=True
                    )
            
            st.markdown("---")
            if st.button("🗑️ Nuova Chat"):
                reset_callback()
                st.rerun()

    @staticmethod
    def display_chat_history():
        for message in st.session_state.messages:
            role = message["role"]
            content = message["content"]
            charts = message.get("charts", [])
            
            with st.chat_message(role):
                if not charts:
                    st.markdown(content)
                else:
                    # Layout per messaggi con grafici:
                    # 1. Grafico
                    for chart in charts:
                        try:
                            fig = go.Figure(chart)
                            st.plotly_chart(fig, width="stretch")
                        except Exception as e:
                            st.error(f"Errore visualizzazione grafico: {e}")
                    
                    # 2. Didascalia (Summary)
                    # Parsa il contenuto per estrarre il commento iniziale
                    parts = content.split("**Dati Trovati:**")
                    summary = parts[0].strip()
                    
                    if summary:
                        st.info(summary, icon="ℹ️")
                    
                    # 3. Dettagli (Tabella e Query)
                    if "data" in message and message["data"] is not None:
                        with st.expander("📊 Vedi Dati e Query"):
                            st.dataframe(message["data"])
                            
                            # CSV Download
                            csv = message["data"].to_csv(index=False).encode('utf-8')
                            st.download_button(
                                "📥 Scarica CSV",
                                csv,
                                "data.csv",
                                "text/csv",
                                key=f"download_{st.session_state.messages.index(message)}"
                            )
                            
                            if "query" in message:
                                st.code(message["query"], language="sql")
                    elif len(parts) > 1:
                        # Fallback per vecchi messaggi
                        details = "**Dati Trovati:**" + parts[1]
                        with st.expander("📊 Dati e Query SQL"):
                            st.markdown(details)
                    else:
                        st.markdown(content)

    @staticmethod
    def process_response(response_state):
        """Process the final state from the graph"""
        # Extract text response
        messages = response_state.get("messages", [])
        last_msg = messages[-1].content if messages else ""
        
        # Extract charts
        charts = response_state.get("charts", [])
        
        return last_msg, charts

    @staticmethod
    def extract_data_for_csv(markdown_text):
        """Extracts data from markdown table in text to CSV"""
        try:
            # Find table in text
            lines = markdown_text.split('\n')
            table_lines = []
            inside_table = False
            
            for line in lines:
                if "|" in line:
                    inside_table = True
                    table_lines.append(line)
                elif inside_table:
                    break
            
            if not table_lines:
                return None
                
            # Parse markdown table
            # Remove separator line (---|---|...)
            table_lines = [line for line in table_lines if "---" not in line]
            
            # Convert to list of lists
            data = []
            for line in table_lines:
                row = [cell.strip() for cell in line.split('|') if cell.strip()]
                if row:
                    data.append(row)
            
            if not data:
                return None
                
            df = pd.DataFrame(data[1:], columns=data[0])
            return df.to_csv(index=False).encode('utf-8')
            
        except Exception as e:
            print(f"CSV extraction failed: {e}")
            return None
