import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import sys
import os
from pathlib import Path

# Aggiungi il path del progetto
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import da ClaudeAI_Enhanced
try:
    from ClaudeAI_Enhanced import (
        engine, db, agent_executor, query_cache, export_manager,
        enhanced_memory, multi_query_processor, table_list
    )
except ImportError:
    st.error("❌ Errore: Impossibile importare i moduli. Assicurati che ClaudeAI_Enhanced.py sia nella stessa directory.")
    st.stop()

# ============================================================================
# CONFIGURAZIONE PAGINA
# ============================================================================

st.set_page_config(
    page_title="SQL BI Assistant Dashboard",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS Personalizzato
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E88E5;
        text-align: center;
        padding: 1rem 0;
        border-bottom: 3px solid #1E88E5;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .success-box {
        background-color: #d4edda;
        border-left: 5px solid #28a745;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
    .error-box {
        background-color: #f8d7da;
        border-left: 5px solid #dc3545;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
    .info-box {
        background-color: #d1ecf1;
        border-left: 5px solid #17a2b8;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================================
# INIZIALIZZAZIONE SESSION STATE
# ============================================================================

if 'session_id' not in st.session_state:
    st.session_state.session_id = f"streamlit_session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

if 'last_query_result' not in st.session_state:
    st.session_state.last_query_result = None

if 'last_dataframe' not in st.session_state:
    st.session_state.last_dataframe = None

# ============================================================================
# SIDEBAR
# ============================================================================

with st.sidebar:
    st.markdown("### 🤖 SQL BI Assistant")
    st.markdown("---")
    
    # Selezione pagina
    page = st.radio(
        "📍 Navigazione",
        ["🏠 Home", "💬 Chat SQL", "📊 Esplora Database", "📈 Analytics", "⚙️ Impostazioni"],
        label_visibility="collapsed"
    )
    
    st.markdown("---")
    
    # Statistiche in tempo reale
    st.markdown("### 📊 Statistiche")
    
    cache_stats = query_cache.get_stats()
    session_stats = enhanced_memory.get_stats(st.session_state.session_id)
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Query Cache", cache_stats['entries'])
        st.metric("Hit Rate", cache_stats['hit_rate'])
    with col2:
        st.metric("Messaggi", session_stats.get('messages', 0))
        st.metric("Query", session_stats.get('queries', 0))
    
    st.markdown("---")
    
    # Azioni rapide
    st.markdown("### ⚡ Azioni Rapide")
    
    if st.button("🗑️ Pulisci Cache", use_container_width=True):
        query_cache.clear()
        st.success("Cache pulita!")
        st.rerun()
    
    if st.button("🆕 Nuova Sessione", use_container_width=True):
        st.session_state.session_id = f"streamlit_session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        st.session_state.chat_history = []
        st.success("Nuova sessione avviata!")
        st.rerun()
    
    if st.button("📥 Export Storia", use_container_width=True):
        if st.session_state.chat_history:
            history_df = pd.DataFrame(st.session_state.chat_history)
            export_path = export_manager.export_to_excel(history_df, "chat_history")
            st.success(f"Esportato: {export_path}")

# ============================================================================
# PAGINA HOME
# ============================================================================

if page == "🏠 Home":
    st.markdown('<div class="main-header">🤖 SQL Business Intelligence Assistant</div>', unsafe_allow_html=True)
    
    # KPI Cards
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric("📊 Tabelle", len(table_list))
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric("⚡ Query Cache", cache_stats['entries'])
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col3:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric("💾 Cache Size", f"{cache_stats['size_mb']} MB")
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col4:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        export_history = export_manager.get_history()
        st.metric("📁 Export", len(export_history))
        st.markdown('</div>', unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Overview delle tabelle
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 📁 Tabelle DIM")
        dim_tables = [t for t in table_list if 'DIM' in t.upper()]
        st.info(f"**{len(dim_tables)} tabelle dimensionali**")
        
        if dim_tables:
            dim_df = pd.DataFrame({'Tabella': dim_tables[:10]})
            st.dataframe(dim_df, use_container_width=True, hide_index=True)
            if len(dim_tables) > 10:
                st.caption(f"... e altre {len(dim_tables) - 10} tabelle")
    
    with col2:
        st.markdown("### 📈 Tabelle FATTI")
        fatti_tables = [t for t in table_list if 'FATTI' in t.upper()]
        st.info(f"**{len(fatti_tables)} tabelle dei fatti**")
        
        if fatti_tables:
            fatti_df = pd.DataFrame({'Tabella': fatti_tables})
            st.dataframe(fatti_df, use_container_width=True, hide_index=True)
    
    st.markdown("---")
    
    # Grafico performance cache
    st.markdown("### 📊 Performance Cache")
    
    cache_data = pd.DataFrame({
        'Metrica': ['Hit', 'Miss'],
        'Valore': [cache_stats['hits'], cache_stats['misses']]
    })
    
    if cache_data['Valore'].sum() > 0:
        fig = px.pie(cache_data, values='Valore', names='Metrica', 
                     color='Metrica',
                     color_discrete_map={'Hit': '#28a745', 'Miss': '#dc3545'},
                     title="Cache Hit Rate")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Nessuna query eseguita ancora")

# ============================================================================
# PAGINA CHAT SQL
# ============================================================================

elif page == "💬 Chat SQL":
    st.markdown('<div class="main-header">💬 Chat SQL Interattivo</div>', unsafe_allow_html=True)
    
    # Area chat
    chat_container = st.container()
    
    with chat_container:
        for message in st.session_state.chat_history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                
                if "dataframe" in message and message["dataframe"] is not None:
                    st.dataframe(message["dataframe"], use_container_width=True)
    
    # Input utente
    if prompt := st.chat_input("Fai una domanda sul database..."):
        # Aggiungi messaggio utente
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Elabora con l'agente
        with st.chat_message("assistant"):
            with st.spinner("🔄 Elaborazione..."):
                try:
                    # Aggiungi alla memoria
                    enhanced_memory.add_message(st.session_state.session_id, 'user', prompt)
                    
                    # Prepara contesto
                    config = {"configurable": {"thread_id": st.session_state.session_id}}
                    
                    # Esegui query
                    response = agent_executor.invoke({"input": prompt}, config=config)
                    
                    # Estrai risultato
                    output = response['output']
                    
                    # Aggiungi alla memoria
                    enhanced_memory.add_message(st.session_state.session_id, 'assistant', output)
                    
                    # Mostra risposta
                    st.markdown(output)
                    
                    # Se ci sono risultati DataFrame, mostrali
                    dataframes = multi_query_processor.get_last_dataframes()
                    
                    result_df = None
                    if dataframes:
                        result_df = dataframes[0]
                        st.dataframe(result_df, use_container_width=True)
                        
                        # Opzioni export
                        st.markdown("---")
                        col1, col2, col3 = st.columns(3)
                        
                        with col1:
                            if st.button("📥 Export CSV", key=f"csv_{len(st.session_state.chat_history)}"):
                                path = export_manager.export_to_csv(result_df)
                                st.success(f"Esportato: {path}")
                        
                        with col2:
                            if st.button("📥 Export Excel", key=f"excel_{len(st.session_state.chat_history)}"):
                                path = export_manager.export_to_excel(result_df)
                                st.success(f"Esportato: {path}")
                        
                        with col3:
                            if st.button("📥 Export JSON", key=f"json_{len(st.session_state.chat_history)}"):
                                path = export_manager.export_to_json(result_df)
                                st.success(f"Esportato: {path}")
                        
                        # Salva ultimo risultato
                        st.session_state.last_dataframe = result_df
                    
                    # Aggiungi alla cronologia
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "content": output,
                        "dataframe": result_df
                    })
                    
                except Exception as e:
                    error_msg = f"❌ Errore: {str(e)}"
                    st.error(error_msg)
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "content": error_msg,
                        "dataframe": None
                    })

# ============================================================================
# PAGINA ESPLORA DATABASE
# ============================================================================

elif page == "📊 Esplora Database":
    st.markdown('<div class="main-header">📊 Esplora Database</div>', unsafe_allow_html=True)
    
    # Selezione tabella
    st.markdown("### 🔍 Seleziona Tabella")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        selected_table = st.selectbox(
            "Tabella",
            options=sorted(table_list),
            label_visibility="collapsed"
        )
    
    with col2:
        num_rows = st.number_input("Righe da mostrare", min_value=5, max_value=1000, value=100)
    
    if selected_table:
        # Info tabella
        with st.expander("📋 Schema Tabella", expanded=True):
            try:
                schema_info = db.get_table_info([selected_table])
                st.code(schema_info, language="sql")
            except Exception as e:
                st.error(f"Errore nel recupero schema: {e}")
        
        # Dati tabella
        st.markdown("### 📄 Anteprima Dati")
        
        try:
            with st.spinner("Caricamento dati..."):
                query = f"SELECT TOP {num_rows} * FROM {selected_table}"
                columns, rows = multi_query_processor.execute_query_with_cache(query)
                
                if rows:
                    df = pd.DataFrame(rows, columns=columns)
                    
                    # Statistiche
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("📊 Righe", len(df))
                    with col2:
                        st.metric("📋 Colonne", len(df.columns))
                    with col3:
                        st.metric("💾 Memoria", f"{df.memory_usage(deep=True).sum() / 1024:.1f} KB")
                    with col4:
                        cache_status = "⚡ Cache" if ENABLE_QUERY_CACHING else "🔄 Live"
                        st.metric("Status", cache_status)
                    
                    # Mostra dati
                    st.dataframe(df, use_container_width=True)
                    
                    # Statistiche descrittive per colonne numeriche
                    numeric_cols = df.select_dtypes(include=['number']).columns
                    if len(numeric_cols) > 0:
                        with st.expander("📈 Statistiche Descrittive"):
                            st.dataframe(df[numeric_cols].describe(), use_container_width=True)
                    
                    # Opzioni export
                    st.markdown("---")
                    st.markdown("### 📥 Export Dati")
                    
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        if st.button("💾 Export CSV", use_container_width=True):
                            path = export_manager.export_to_csv(df, f"{selected_table.replace('.', '_')}")
                            st.success(f"✅ Esportato: {path}")
                    
                    with col2:
                        if st.button("📊 Export Excel", use_container_width=True):
                            path = export_manager.export_to_excel(df, f"{selected_table.replace('.', '_')}")
                            st.success(f"✅ Esportato: {path}")
                    
                    with col3:
                        if st.button("🔗 Export JSON", use_container_width=True):
                            path = export_manager.export_to_json(df, f"{selected_table.replace('.', '_')}")
                            st.success(f"✅ Esportato: {path}")
                else:
                    st.info("Nessun dato disponibile")
        
        except Exception as e:
            st.error(f"❌ Errore: {e}")

# ============================================================================
# PAGINA ANALYTICS
# ============================================================================

elif page == "📈 Analytics":
    st.markdown('<div class="main-header">📈 Analytics Dashboard</div>', unsafe_allow_html=True)
    
    if st.session_state.last_dataframe is not None:
        df = st.session_state.last_dataframe
        
        st.markdown("### 📊 Visualizzazione Dati")
        
        # Selezione tipo grafico
        chart_type = st.selectbox(
            "Tipo di grafico",
            ["Tabella", "Grafico a Barre", "Grafico a Linee", "Grafico a Torta", "Scatter Plot", "Heatmap"]
        )
        
        # Colonne numeriche e categoriche
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
        categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
        
        if chart_type == "Tabella":
            st.dataframe(df, use_container_width=True)
        
        elif chart_type == "Grafico a Barre" and numeric_cols and categorical_cols:
            col1, col2 = st.columns(2)
            with col1:
                x_col = st.selectbox("Asse X (categoria)", categorical_cols)
            with col2:
                y_col = st.selectbox("Asse Y (valore)", numeric_cols)
            
            if st.button("📊 Genera Grafico"):
                fig = px.bar(df, x=x_col, y=y_col, title=f"{y_col} per {x_col}")
                st.plotly_chart(fig, use_container_width=True)
        
        elif chart_type == "Grafico a Linee" and numeric_cols:
            col1, col2 = st.columns(2)
            with col1:
                x_col = st.selectbox("Asse X", df.columns.tolist())
            with col2:
                y_col = st.selectbox("Asse Y", numeric_cols)
            
            if st.button("📈 Genera Grafico"):
                fig = px.line(df, x=x_col, y=y_col, title=f"Andamento {y_col}")
                st.plotly_chart(fig, use_container_width=True)
        
        elif chart_type == "Grafico a Torta" and numeric_cols and categorical_cols:
            col1, col2 = st.columns(2)
            with col1:
                names_col = st.selectbox("Etichette", categorical_cols)
            with col2:
                values_col = st.selectbox("Valori", numeric_cols)
            
            if st.button("🥧 Genera Grafico"):
                fig = px.pie(df, names=names_col, values=values_col, title=f"Distribuzione {values_col}")
                st.plotly_chart(fig, use_container_width=True)
        
        elif chart_type == "Scatter Plot" and len(numeric_cols) >= 2:
            col1, col2 = st.columns(2)
            with col1:
                x_col = st.selectbox("Asse X", numeric_cols)
            with col2:
                y_col = st.selectbox("Asse Y", [c for c in numeric_cols if c != x_col])
            
            color_col = st.selectbox("Colore (opzionale)", ["Nessuno"] + categorical_cols)
            
            if st.button("🎯 Genera Grafico"):
                color = None if color_col == "Nessuno" else color_col
                fig = px.scatter(df, x=x_col, y=y_col, color=color, title=f"{y_col} vs {x_col}")
                st.plotly_chart(fig, use_container_width=True)
        
        elif chart_type == "Heatmap" and len(numeric_cols) > 1:
            if st.button("🔥 Genera Heatmap"):
                corr_matrix = df[numeric_cols].corr()
                fig = px.imshow(corr_matrix, text_auto=True, aspect="auto",
                               title="Matrice di Correlazione")
                st.plotly_chart(fig, use_container_width=True)
        
        else:
            st.warning("⚠️ Dati insufficienti per questo tipo di grafico")
    
    else:
        st.info("ℹ️ Esegui prima una query nella sezione Chat SQL per visualizzare i dati")

# ============================================================================
# PAGINA IMPOSTAZIONI
# ============================================================================

elif page == "⚙️ Impostazioni":
    st.markdown('<div class="main-header">⚙️ Impostazioni Sistema</div>', unsafe_allow_html=True)
    
    # Cache Settings
    st.markdown("### 💾 Impostazioni Cache")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.info(f"**Directory Cache:** `{CACHE_DIR}`")
        st.info(f"**TTL:** {CACHE_TTL_HOURS} ore")
        st.info(f"**Max Size:** {MAX_CACHE_SIZE_MB} MB")
    
    with col2:
        current_stats = query_cache.get_stats()
        st.metric("Entries", current_stats['entries'])
        st.metric("Size", current_stats['size_mb'])
        st.metric("Hit Rate", current_stats['hit_rate'])
    
    if st.button("🗑️ Pulisci Tutta la Cache", type="primary"):
        query_cache.clear()
        st.success("✅ Cache pulita con successo!")
        st.rerun()
    
    st.markdown("---")
    
    # Export Settings
    st.markdown("### 📁 Gestione Export")
    
    st.info(f"**Directory Export:** `{EXPORT_DIR}`")
    
    export_history = export_manager.get_history(last_n=20)
    
    if export_history:
        st.markdown("#### 📋 Cronologia Export Recenti")
        
        history_df = pd.DataFrame(export_history)
        history_df['timestamp'] = pd.to_datetime(history_df['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')
        
        st.dataframe(
            history_df[['timestamp', 'type', 'rows', 'size_kb', 'filepath']],
            use_container_width=True,
            hide_index=True
        )
        
        col1, col2 = st.columns(2)
        
        with col1:
            days_to_keep = st.number_input("Mantieni export degli ultimi N giorni", 
                                          min_value=1, max_value=365, value=7)
        
        with col2:
            st.write("")  # Spacing
            st.write("")
            if st.button("🗑️ Pulisci Export Vecchi"):
                removed = export_manager.cleanup_old_exports(days=days_to_keep)
                st.success(f"✅ Rimossi {removed} file")
                st.rerun()
    else:
        st.info("Nessun export trovato")
    
    st.markdown("---")
    
    # Memoria Settings
    st.markdown("### 💭 Gestione Memoria Conversazionale")
    
    all_sessions = list(enhanced_memory.conversations.keys())
    
    if all_sessions:
        st.info(f"**Sessioni attive:** {len(all_sessions)}")
        
        selected_session = st.selectbox("Seleziona sessione", all_sessions)
        
        if selected_session:
            stats = enhanced_memory.get_stats(selected_session)
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Messaggi", stats.get('messages', 0))
            with col2:
                st.metric("Query", stats.get('queries', 0))
            with col3:
                created = stats.get('created_at', '')[:19]
                st.metric("Creata", created)
            
            if st.button(f"🗑️ Elimina Sessione {selected_session}"):
                enhanced_memory.clear_session(selected_session)
                st.success("✅ Sessione eliminata")
                st.rerun()
    else:
        st.info("Nessuna sessione attiva")
    
    st.markdown("---")
    
    # Database Info
    st.markdown("### 🗄️ Informazioni Database")
    
    st.info(f"**Host:** {HOST}")
    st.info(f"**Database:** {DATABASE}")
    st.info(f"**Tabelle:** {len(table_list)}")
    
    dim_count = len([t for t in table_list if 'DIM' in t.upper()])
    fatti_count = len([t for t in table_list if 'FATTI' in t.upper()])
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("📁 Tabelle DIM", dim_count)
    with col2:
        st.metric("📈 Tabelle FATTI", fatti_count)

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
st.markdown("""
<div style="text-align: center; color: #666; padding: 1rem;">
    🤖 SQL BI Assistant Dashboard | Powered by LangChain & Streamlit | v2.0
</div>
""", unsafe_allow_html=True)