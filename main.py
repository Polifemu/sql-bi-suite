import streamlit as st
from langchain_core.messages import HumanMessage
from src.database import DatabaseManager
from src.agents.graph import create_graph
from src.ui import UIManager
from src.ui_optimization import render_optimization_page
import pandas as pd
import plotly.graph_objects as go
import ast
import uuid
import time

# Configurazione Pagina (Deve essere la prima chiamata)
UIManager.setup_page()

# Funzione di inizializzazione cachata
@st.cache_resource
def initialize_resources():
    db_manager = DatabaseManager()
    db, table_list, engine = db_manager.init_database()
    
    # Initialize Graph with db_manager (needed for clarification + validation)
    graph = create_graph(db, db_manager)
    
    return db, graph, table_list, engine, db_manager

if 'initialized' not in st.session_state:
    with st.spinner("🔄 Connessione al database in corso..."):
        try:
            db, graph, table_list, engine, db_manager = initialize_resources()
            
            st.session_state.db = db
            st.session_state.graph = graph
            st.session_state.tables = table_list
            st.session_state.engine = engine
            st.session_state.db_manager = db_manager
            st.session_state.initialized = True
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.interactive_mode = False  # Default OFF
            
            st.success("✅ Connesso al database!")
                
        except Exception as e:
            st.error(f"❌ Errore di connessione: {e}")
            st.stop()

# Callback per reset sessione
def reset_session():
    st.session_state.messages = []
    st.session_state.session_id = str(uuid.uuid4())

# Sidebar Navigation
if 'initialized' in st.session_state and st.session_state.initialized:
    with st.sidebar:
        st.title("🧭 Navigazione")
        page = st.radio("Vai a:", ["💬 Chat", "🛠️ Ottimizzazione DB"])
        st.markdown("---")
    
    if page == "💬 Chat":
        UIManager.render_sidebar(st.session_state.tables, reset_session)
        
        # Interactive Mode Toggle
        st.sidebar.markdown("---")
        st.sidebar.subheader("⚙️ Impostazioni Avanzate")
        interactive_mode = st.sidebar.checkbox(
            "Modalità Interattiva",
            value=st.session_state.get('interactive_mode', False),
            help="Se abilitato, l'AI può chiederti chiarimenti quando rileva ambiguità nella query"
        )
        st.session_state.interactive_mode = interactive_mode
        
        # Main Chat Area
        st.title("💬 Chat con il Database SQL Server")
        st.markdown("Fai domande sui tuoi dati in linguaggio naturale!")

        # Render History
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if "chart" in msg and msg["chart"]:
                    st.plotly_chart(msg["chart"], width="stretch")
                if "query" in msg and msg["query"]:
                    st.code(msg["query"], language="sql")
                if "data" in msg and msg["data"] is not None:
                     with st.expander("📊 Vedi Dati"):
                        st.dataframe(msg["data"])

        # Input Utente
        if prompt := st.chat_input("Scrivi la tua domanda..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            
            with st.chat_message("user"):
                st.markdown(prompt)
            
            with st.chat_message("assistant"):
                # Container for status updates
                status_container = st.status("🤔 Sto pensando...", expanded=True)
                
                try:
                    # Prepare initial state
                    initial_state = {
                        "messages": [],
                        "user_query": prompt,
                        "sql_query": "",
                        "raw_data": None,
                        "processed_data": None,
                        "viz_plan": {},
                        "chart": None,
                        "metadata": {},
                        "clarification_needed": False,
                        "clarification_questions": [],
                        "clarification_answers": {},
                        "interactive_mode_enabled": st.session_state.get('interactive_mode', False),
                        "manual_sql_override": None
                    }
                    
                    final_state = None
                    
                    # Stream execution to show progress
                    for event in st.session_state.graph.stream(initial_state):
                        for key, value in event.items():
                            if key == "clarification":
                                if value.get("clarification_needed"):
                                    status_container.update(label="❓ Richiesta chiarimenti...", state="running")
                                    st.info("Ho bisogno di chiarimenti.")
                            elif key == "sql_analyst":
                                status_container.write("📝 Generazione e validazione SQL...")
                                if value.get("sql_query"):
                                    status_container.write(f"```sql\n{value['sql_query']}\n```")
                            elif key == "data_processor":
                                status_container.write("🧹 Elaborazione dati...")
                            elif key == "viz_specialist":
                                status_container.write("🎨 Pianificazione grafico...")
                            elif key == "chart_builder":
                                status_container.write("📊 Costruzione grafico...")
                                
                            # Update final state
                            final_state = value
                    
                    status_container.update(label="✅ Elaborazione completata!", state="complete", expanded=False)
                    
                    # Handle Clarification
                    if final_state and final_state.get('clarification_needed', False):
                        questions = final_state.get('clarification_questions', [])
                        if questions:
                            st.info("🤔 L'AI ha bisogno di chiarimenti per generare la query SQL corretta.")
                            with st.form(key="clarification_form"):
                                st.markdown("**Rispondi alle seguenti domande:**")
                                answers = {}
                                for i, question in enumerate(questions):
                                    answer = st.text_input(f"{i+1}. {question}", key=f"q_{i}")
                                    answers[question] = answer
                                submitted = st.form_submit_button("Invia Risposte")
                                
                                if submitted:
                                    # Update state with answers
                                    clarification_state = final_state.copy()
                                    clarification_state['clarification_answers'] = answers
                                    clarification_state['clarification_needed'] = False
                                    
                                    status_container = st.status("🔄 Riprendo con i chiarimenti...", expanded=True)
                                    
                                    # Resume graph execution
                                    final_state_clarified = None
                                    for event in st.session_state.graph.stream(clarification_state):
                                        for key, value in event.items():
                                            if key == "sql_analyst":
                                                status_container.write("📝 Generazione SQL (con chiarimenti)...")
                                                if value.get("sql_query"):
                                                    status_container.write(f"```sql\n{value['sql_query']}\n```")
                                            elif key == "data_processor":
                                                status_container.write("🧹 Elaborazione dati...")
                                            elif key == "viz_specialist":
                                                status_container.write("🎨 Pianificazione grafico...")
                                            elif key == "chart_builder":
                                                status_container.write("📊 Costruzione grafico...")
                                            final_state_clarified = value
                                    
                                    status_container.update(label="✅ Elaborazione completata!", state="complete", expanded=False)
                                    
                                    # Update final_state to show results
                                    final_state = final_state_clarified
                            
                            if not submitted:
                                st.stop()

                    # Extract Results
                    if final_state:
                        chart = final_state.get('chart')
                        processed_data = final_state.get('processed_data')
                        sql_query = final_state.get('sql_query')
                        viz_plan = final_state.get('viz_plan', {})
                        metadata = final_state.get('metadata', {})
                        
                        # Generate text response with intelligent commentary
                        final_text = ""
                        
                        # Priority 1: Use analysis_comments from viz_plan (generated by Viz Specialist)
                        if viz_plan.get('analysis_comments'):
                            final_text = "**Insights dai Dati:**\n"
                            for comment in viz_plan['analysis_comments']:
                                final_text += f"- {comment}\n"
                            
                            # Add visualization reasoning if available
                            if viz_plan.get('reasoning'):
                                final_text += f"\n**Tipo di Visualizzazione:** {viz_plan['reasoning']}"
                        
                        # Priority 2: If we have data but no comments, generate basic summary
                        elif processed_data is not None and not processed_data.empty:
                            rows = metadata.get('rows', len(processed_data))
                            cols = len(processed_data.columns) if hasattr(processed_data, 'columns') else 0
                            final_text = f"Ho trovato {rows} risultat{'o' if rows == 1 else 'i'}"
                            if cols > 0:
                                final_text += f" con {cols} colonne"
                            final_text += "."
                            
                            if viz_plan.get('reasoning'):
                                final_text += f"\n\n**Analisi Visuale:** {viz_plan['reasoning']}"
                        
                        # Priority 3: If we have a chart but no processed_data, still show positive message
                        elif chart:
                            final_text = "Ecco la visualizzazione dei dati richiesti."
                            if viz_plan.get('reasoning'):
                                final_text += f"\n\n**Tipo di Visualizzazione:** {viz_plan['reasoning']}"
                        
                        # Priority 4: No data and no chart - show error
                        else:
                            final_text = "Non ho trovato dati per la tua richiesta."
                            if metadata.get('error'):
                                final_text += f"\n\nErrore: {metadata['error']}"

                        # Display Results
                        if chart:
                            st.plotly_chart(chart, width="stretch")
                        
                        # Prominent CSV Download Button (using raw_data if available)
                        raw_data = final_state.get('raw_data')
                        data_for_csv = None
                        
                        # Prefer raw_data (original query results) over processed_data
                        if raw_data is not None and not raw_data.empty:
                            data_for_csv = raw_data
                        elif processed_data is not None and not processed_data.empty:
                            data_for_csv = processed_data
                        
                        if data_for_csv is not None:
                            st.markdown("### 📥 Download")
                            col_dl1, col_dl2 = st.columns([1, 3])
                            with col_dl1:
                                csv = data_for_csv.to_csv(index=False).encode('utf-8')
                                st.download_button(
                                    "Scarica CSV",
                                    csv,
                                    "query_results.csv",
                                    "text/csv",
                                    key="download_main",
                                    use_container_width=True,
                                    type="primary"
                                )
                        
                        if processed_data is not None and not processed_data.empty:
                            with st.expander("📊 Vedi Dati"):
                                st.dataframe(processed_data)
                        
                        st.markdown(final_text)
                        
                        # SQL Query & Edit
                        if sql_query:
                            with st.expander("🔍 Vedi/Modifica Query SQL"):
                                edited_query = st.text_area("SQL Query", value=sql_query, height=150)
                                
                                col_sql1, col_sql2 = st.columns(2)
                                with col_sql1:
                                    if st.button("▶️ Esegui Query Modificata"):
                                        # Rerun with override
                                        status_container = st.status("🔄 Riesecuzione con query modificata...", expanded=True)
                                        override_state = initial_state.copy()
                                        override_state['manual_sql_override'] = edited_query
                                        
                                        final_state_override = None
                                        for event in st.session_state.graph.stream(override_state):
                                            for key, value in event.items():
                                                if key == "sql_analyst":
                                                    status_container.write("📝 Utilizzo query manuale...")
                                                elif key == "data_processor":
                                                    status_container.write("🧹 Rielaborazione dati...")
                                                elif key == "viz_specialist":
                                                    status_container.write("🎨 Ripianificazione grafico...")
                                                elif key == "chart_builder":
                                                    status_container.write("📊 Ricostruzione grafico...")
                                                final_state_override = value
                                        
                                        status_container.update(label="✅ Riesecuzione completata!", state="complete", expanded=False)
                                        
                                        # Update variables for saving to history
                                        if final_state_override:
                                            chart = final_state_override.get('chart')
                                            processed_data = final_state_override.get('processed_data')
                                            sql_query = final_state_override.get('sql_query') # Should be the edited one
                                            
                                            # Show new results
                                            if chart:
                                                st.plotly_chart(chart, width="stretch")
                                            if processed_data is not None and not processed_data.empty:
                                                st.dataframe(processed_data)
                                            
                                            st.success("Risultati aggiornati con la query modificata!")
                                
                                with col_sql2:
                                    if st.button("💾 Salva in Memoria (Few-Shot)"):
                                        if st.session_state.db_manager.few_shot_retriever:
                                            st.session_state.db_manager.few_shot_retriever.add_example(
                                                question=prompt,
                                                sql_query=edited_query, # Save the potentially edited query
                                                description="User saved example"
                                            )
                                            st.success("Esempio salvato nella memoria dell'AI!")
                                        else:
                                            st.error("Few-Shot RAG non attivo.")

                        # Save to history
                        st.session_state.messages.append({
                            "role": "assistant", 
                            "content": final_text,
                            "chart": chart,
                            "query": sql_query,
                            "data": processed_data
                        })
                        
                except Exception as e:
                    error_msg = f"❌ **Errore:** {str(e)}\n\nProva a riformulare la domanda."
                    st.session_state.messages.append({"role": "assistant", "content": error_msg})
                    st.error(error_msg)

    elif page == "🛠️ Ottimizzazione DB":
        if 'db_manager' in st.session_state:
            render_optimization_page(st.session_state.db_manager)
        else:
            st.warning("Per favore connettiti prima al database dalla pagina Chat.")

    st.sidebar.markdown("---")
    st.sidebar.caption("🤖 Powered by LangGraph + OpenAI + Streamlit")
