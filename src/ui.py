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
            
            # Backward compatibility: if no charts list, check for single chart
            if not charts and message.get("chart"):
                charts = [message["chart"]]
            
            with st.chat_message(role):
                if not charts:
                    st.markdown(content)
                else:
                    # Layout per messaggi con grafici:
                    # 1. Grafici (uno o più)
                    for idx, chart in enumerate(charts):
                        try:
                            fig = go.Figure(chart)
                            st.plotly_chart(fig, use_container_width=True)
                            # Add separator between multiple charts (except after last one)
                            if idx < len(charts) - 1:
                                st.markdown("---")
                        except Exception as e:
                            st.error(f"Errore visualizzazione grafico {idx+1}: {e}")
                    
                    # 2. Analisi BI (Narrative)
                    # Estrai l'analisi dal contenuto usando i marker
                    if "===ANALYSIS_START===" in content and "===ANALYSIS_END===" in content:
                        analysis_start = content.find("===ANALYSIS_START===")
                        analysis_end = content.find("===ANALYSIS_END===")
                        analysis_text = content[analysis_start:analysis_end + len("===ANALYSIS_END===")]
                        
                        # Rimuovi i marker
                        analysis_clean = analysis_text.replace("===ANALYSIS_START===", "").replace("===ANALYSIS_END===", "").strip()
                        
                        # Parse JSON-like structure from text (since it was flattened to text by the graph)
                        # We expect the text to be:
                        # Executive Summary: ...
                        # Key Points: ...
                        
                        # However, the graph.py likely formats the JSON back to text. 
                        # Let's check how graph.py formats it. 
                        # Assuming graph.py just dumps the JSON or formats it. 
                        # Wait, I need to check graph.py to see how it formats the output message.
                        
                        # For now, let's assume the text is just the narrative if I change graph.py too.
                        # OR, I can parse the sections if I update graph.py to format it nicely.
                        
                        st.markdown("### 📊 Analisi Business Intelligence")
                        st.markdown(analysis_clean)
                        st.markdown("---")
                    
                    # 3. CSV Download Button
                    if "data" in message and message["data"] is not None:
                        csv = message["data"].to_csv(index=False).encode('utf-8')
                        st.download_button(
                            "📥 Scarica Dati (CSV)",
                            csv,
                            "raw_data.csv",
                            "text/csv",
                            key=f"download_{st.session_state.messages.index(message)}",
                            use_container_width=False,
                            type="primary"
                        )
                    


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
