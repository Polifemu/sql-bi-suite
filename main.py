import streamlit as st
from src.database import DatabaseManager
from src.agent import AgentManager
from src.ui import UIManager

# Configurazione Pagina (Deve essere la prima chiamata)
UIManager.setup_page()

# Funzione di inizializzazione cachata
@st.cache_resource
def initialize_resources():
    db_manager = DatabaseManager()
    db, table_list, engine = db_manager.init_database()
    
    agent_manager = AgentManager(db)
    agent_executor = agent_manager.initialize_agent()
    
    return db, agent_executor, table_list, engine

# Inizializzazione Session State
if 'initialized' not in st.session_state:
    with st.spinner("🔄 Connessione al database in corso..."):
        try:
            db, agent_executor, table_list, engine = initialize_resources()
            
            st.session_state.db = db
            st.session_state.agent = agent_executor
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
        with st.spinner("🔍 Elaborazione..."):
            try:
                config = {"configurable": {"thread_id": st.session_state.session_id}}
                response = st.session_state.agent.invoke(
                    {"input": prompt},
                    config=config
                )
                output = response['output']
                
                # Processa e visualizza la risposta
                UIManager.process_structured_response(output, render=True)
                
                # Salva in cronologia
                st.session_state.messages.append({"role": "assistant", "content": output})
                
            except Exception as e:
                error_msg = f"❌ **Errore:** {str(e)}\n\nProva a riformulare la domanda."
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
                st.error(error_msg)

st.markdown("---")
st.caption("🤖 Powered by LangChain + OpenAI + Streamlit")
