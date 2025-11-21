import streamlit as st
import plotly.graph_objects as go
import json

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
            
            with st.expander("📋 Tabelle Disponibili"):
                for table in table_list:
                    st.code(table)
            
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
                st.markdown(content)
                if charts:
                    for chart in charts:
                        try:
                            fig = go.Figure(chart)
                            st.plotly_chart(fig, use_container_width=True)
                        except Exception as e:
                            st.error(f"Errore visualizzazione grafico: {e}")

    @staticmethod
    def process_response(response_state):
        """Process the final state from the graph"""
        # Extract text response
        messages = response_state.get("messages", [])
        last_msg = messages[-1].content if messages else ""
        
        # Extract charts
        charts = response_state.get("charts", [])
        
        return last_msg, charts
