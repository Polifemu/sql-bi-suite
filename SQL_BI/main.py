import streamlit as st
from langchain_core.messages import HumanMessage
from src.database import DatabaseManager
from src.agents.graph import create_graph
from src.ui import UIManager

# Configurazione Pagina (Deve essere la prima chiamata)
UIManager.setup_page()

# Funzione di inizializzazione cachata
@st.cache_resource
def initialize_resources():
    db_manager = DatabaseManager()
    db, table_list, engine = db_manager.init_database()
    
    # Initialize Graph instead of single agent
    graph = create_graph(db)
    
    return db, graph, table_list, engine

# Inizializzazione Session State
if 'initialized' not in st.session_state:
    with st.spinner("🔄 Connessione al database in corso..."):
        try:
            db, graph, table_list, engine = initialize_resources()
            
            st.session_state.db = db
            st.session_state.graph = graph
            st.session_state.tables = table_list
            st.session_state.engine = engine
            st.session_state.initialized = True
            st.session_state.messages = []
            st.session_state.session_id = "streamlit_session_1"
            
            st.success("✅ Connesso al database!")
        except Exception as e:
            st.error(f"❌ Errore di connessione: {e}")
            st.stop()

# Callback per reset sessione
def reset_session():
    st.session_state.messages = []
    session_num = int(st.session_state.session_id.split("_")[-1]) + 1
    st.session_state.session_id = f"streamlit_session_{session_num}"

# Sidebar
UIManager.render_sidebar(st.session_state.tables, reset_session)

# Main Area
st.title("💬 Chat con il Database SQL Server")
st.markdown("Fai domande sui tuoi dati in linguaggio naturale!")

# Cronologia
UIManager.display_chat_history()

# Input Utente
if prompt := st.chat_input("Scrivi la tua domanda..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    with st.chat_message("assistant"):
        with st.spinner("🔍 Elaborazione (SQL + Grafici)..."):
            try:
                # Prepare initial state
                initial_state = {
                    "messages": [HumanMessage(content=prompt)],
                    "data_context": "",
                    "charts": []
                }
                
                # Invoke Graph
                final_state = st.session_state.graph.invoke(initial_state)
                
                # Process response
                text_output, charts = UIManager.process_response(final_state)
                
                # Display Text
                st.markdown(text_output)
                
                # Display Charts
                if charts:
                    for chart in charts:
                        import plotly.graph_objects as go
                        fig = go.Figure(chart)
                        st.plotly_chart(fig, use_container_width=True)
                
                # Save to history
                st.session_state.messages.append({
                    "role": "assistant", 
                    "content": text_output,
                    "charts": charts
                })
                
            except Exception as e:
                error_msg = f"❌ **Errore:** {str(e)}\n\nProva a riformulare la domanda."
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
                st.error(error_msg)

st.markdown("---")
st.caption("🤖 Powered by LangGraph + OpenAI + Streamlit")
