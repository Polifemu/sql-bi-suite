import streamlit as st
from src.database import DatabaseManager
from src.agents.graph import create_graph
from src.ui import UIManager
from src.ui_optimization import render_optimization_page
from src.utils.conversation_memory import ConversationMemoryManager
import uuid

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
            
            # Initialize Conversation Memory
            st.session_state.conversation_memory = {
                'history': [],
                'clarifications': {},
                'metrics': {},
                'context': ''
            }
            
            st.success("✅ Connesso al database!")
                
        except Exception as e:
            st.error(f"❌ Errore di connessione: {e}")
            st.stop()

# Callback per reset sessione
def reset_session():
    st.session_state.messages = []
    st.session_state.session_id = str(uuid.uuid4())
    # Reset memory
    st.session_state.conversation_memory = {
        'history': [],
        'clarifications': {},
        'metrics': {},
        'context': ''
    }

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
        for msg_index, msg in enumerate(st.session_state.messages):
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

                history_charts = msg.get("charts") or []
                if not history_charts and msg.get("chart"):
                    history_charts = [msg["chart"]]
                for chart_index, chart in enumerate(history_charts):
                    if chart:
                        st.plotly_chart(
                            chart,
                            use_container_width=True,
                            key=f"history_chart_{msg_index}_{chart_index}",
                        )

                # Display CSV button if data available
                if "data" in msg and msg["data"] is not None:
                    csv = msg["data"].to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="📄 Scarica CSV",
                        data=csv,
                        file_name="query_results.csv",
                        mime="text/csv",
                        key=f"download_history_{msg_index}",
                        type="secondary"
                    )
                
                # Display BI Comments if available
                if "bi_comments" in msg and msg["bi_comments"]:
                    bi_comments = msg["bi_comments"]
                    st.markdown("**📊 Analisi BI:**")
                    if bi_comments.get('key_findings'):
                        st.markdown("*Key Findings:*")
                        for item in bi_comments['key_findings']:
                            st.markdown(f"- {item}")
                    if bi_comments.get('trends'):
                        st.markdown("*Trends:*")
                        for item in bi_comments['trends']:
                            st.markdown(f"- {item}")
                    if bi_comments.get('recommendations'):
                        st.markdown("*Recommendations:*")
                        for item in bi_comments['recommendations']:
                            st.markdown(f"- {item}")
                
                if "query" in msg and msg["query"]:
                    st.code(msg["query"], language="sql")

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
                        "viz_plans": [],
                        "viz_plan": {},
                        "charts": [],
                        "chart": None,
                        "metadata": {},
                        "clarification_needed": False,
                        "clarification_questions": [],
                        "clarification_answers": {},
                        "interactive_mode_enabled": st.session_state.get('interactive_mode', False),
                        "manual_sql_override": None,
                        
                        # NEW: Inject memory from session
                        "conversation_history": st.session_state.conversation_memory.get('history', []),
                        "persistent_clarifications": st.session_state.conversation_memory.get('clarifications', {}),
                        "known_metrics": st.session_state.conversation_memory.get('metrics', {}),
                        "conversation_context": st.session_state.conversation_memory.get('context', '')
                    }
                    
                    final_state = initial_state.copy()
                    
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
                            elif key == "bi_analyst":
                                status_container.write("📊 Generazione insights BI...")
                            elif key == "viz_specialist":
                                status_container.write("🎨 Pianificazione grafico...")
                            elif key == "chart_builder":
                                status_container.write("📊 Costruzione grafico...")
                                
                            # Update final state incrementally
                            final_state.update(value)
                    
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
                                    final_state_clarified = clarification_state.copy()
                                    for event in st.session_state.graph.stream(clarification_state):
                                        for key, value in event.items():
                                            if key == "sql_analyst":
                                                status_container.write("📝 Generazione SQL (con chiarimenti)...")
                                                if value.get("sql_query"):
                                                    status_container.write(f"```sql\n{value['sql_query']}\n```")
                                            elif key == "data_processor":
                                                status_container.write("🧹 Elaborazione dati...")
                                            elif key == "bi_analyst":
                                                status_container.write("📊 Generazione insights BI...")
                                            elif key == "viz_specialist":
                                                status_container.write("🎨 Pianificazione grafico...")
                                            elif key == "chart_builder":
                                                status_container.write("📊 Costruzione grafico...")
                                            final_state_clarified.update(value)
                                    
                                    status_container.update(label="✅ Elaborazione completata!", state="complete", expanded=False)
                                    
                                    # Update final_state to show results
                                    final_state = final_state_clarified
                            
                            if not submitted:
                                st.stop()

                    # Extract Results
                    if final_state:
                        # Get charts (new) or fallback to chart (old)
                        charts = final_state.get('charts', [])
                        if not charts:
                            chart = final_state.get('chart')
                            if chart:
                                charts = [chart]
                        
                        processed_data = final_state.get('processed_data')
                        sql_query = final_state.get('sql_query')
                        raw_data = final_state.get('raw_data')
                        bi_comments = final_state.get('bi_comments', {})
                        viz_plan = final_state.get('viz_plan', {})
                        
                        # === NEW UI ORDER: Plot(s) → CSV → BI Comments ===
                        
                        # 1. Display All Charts (if exist)
                        if charts:
                            for idx, chart in enumerate(charts):
                                if chart:
                                    st.plotly_chart(chart, use_container_width=True)
                                    if idx < len(charts) - 1:  # Add separator between charts
                                        st.markdown("---")
                        
                        # 2. CSV Download Button (ALWAYS VISIBLE if data exists, UNDER the plot)
                        data_for_csv = None
                        if raw_data is not None and not raw_data.empty:
                            data_for_csv = raw_data
                        elif processed_data is not None and not processed_data.empty:
                            data_for_csv = processed_data
                        
                        if data_for_csv is not None:
                            st.markdown("---")  # Separator
                            st.markdown("### 📥 Download Dati")
                            
                            # Convert to CSV
                            csv_data = data_for_csv.to_csv(index=False).encode('utf-8')
                            
                            # Create columns to center or align
                            col_dl1, col_dl2 = st.columns([1, 3])
                            with col_dl1:
                                st.download_button(
                                    label="📄 Scarica CSV",
                                    data=csv_data,
                                    file_name="query_results.csv",
                                    mime="text/csv",
                                    key="download_main_forced",
                                    use_container_width=True,
                                    type="primary"
                                )
                        else:
                            st.warning("⚠️ Nessun dato disponibile per il download.")
                        
                        # 3. BI Comments (AT THE BOTTOM)
                        st.markdown("---")  # Separator
                        st.markdown("### 📊 Analisi Business Intelligence")
                        
                        # Use bi_comments from state (new) or fallback to viz_plan.analysis (old)
                        if bi_comments and 'executive_summary' in bi_comments:
                            st.markdown(bi_comments['executive_summary'])
                            
                            if bi_comments.get('key_points'):
                                st.markdown("**Punti Chiave:**")
                                for item in bi_comments['key_points']:
                                    st.markdown(f"• {item}")
                        elif bi_comments and any(bi_comments.get(k) for k in ['key_findings', 'trends', 'recommendations']):
                            # Fallback for old format (just in case)
                            if bi_comments.get('key_findings'):
                                st.markdown("**🔍 Key Findings:**")
                                for item in bi_comments['key_findings']:
                                    st.markdown(f"- {item}")
                            if bi_comments.get('trends'):
                                st.markdown("**📈 Trends:**")
                                for item in bi_comments['trends']:
                                    st.markdown(f"- {item}")
                            if bi_comments.get('recommendations'):
                                st.markdown("**💡 Recommendations:**")
                                for item in bi_comments['recommendations']:
                                    st.markdown(f"- {item}")
                        else:
                            st.caption("_Nessuna analisi disponibile_")

                        # Build text for history (simplified)
                        history_text = "Risultati visualizzati: grafico + analisi BI"
                        if bi_comments:
                            # Create compact summary for history
                            if 'executive_summary' in bi_comments:
                                # Use the narrative as the history text, but wrap it with markers for UI parsing
                                history_text = f"===ANALYSIS_START===\n{bi_comments['executive_summary']}\n===ANALYSIS_END==="
                            else:
                                findings_count = len(bi_comments.get('key_findings', []))
                                history_text = f"Analisi completata: {findings_count} insights generati"
                        
                        # Save to history
                        st.session_state.messages.append({
                            "role": "assistant", 
                            "content": history_text,
                            "charts": charts,  # Store all charts
                            "chart": charts[0] if charts else None,  # Backward compatibility
                            "query": sql_query,
                            "data": raw_data if raw_data is not None and not raw_data.empty else processed_data,
                            "bi_comments": bi_comments  # Store for history replay
                        })
                        
                        # === UPDATE CONVERSATION MEMORY ===
                        try:
                            mem_manager = ConversationMemoryManager()
                            current_memory = st.session_state.conversation_memory
                            
                            # 1. Update History
                            updated_history = mem_manager.add_query_to_history(
                                current_memory.get('history', []),
                                prompt,
                                sql_query,
                                history_text, # Use the summary text
                                final_state.get('clarification_answers', {})
                            )
                            
                            # 2. Update Clarifications
                            updated_clarifications = mem_manager.merge_clarifications(
                                current_memory.get('clarifications', {}),
                                final_state.get('clarification_answers', {})
                            )
                            
                            # 3. Extract Metrics
                            updated_metrics = mem_manager.extract_metrics_from_clarifications(
                                updated_clarifications
                            )
                            
                            # 4. Build Context
                            updated_context = mem_manager.build_context_summary(
                                updated_history,
                                updated_metrics
                            )
                            
                            # Save back to session
                            st.session_state.conversation_memory = {
                                'history': updated_history,
                                'clarifications': updated_clarifications,
                                'metrics': updated_metrics,
                                'context': updated_context
                            }
                            # print(f"🧠 Memory Updated: {len(updated_history)} queries, {len(updated_clarifications)} clarifications")
                            
                        except Exception as e:
                            print(f"⚠️ Memory Update Failed: {e}")
                        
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
