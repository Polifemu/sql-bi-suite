import streamlit as st
import pandas as pd
from src.utils.metadata_optimizer import MetadataOptimizer

def render_optimization_page(db_manager):
    st.title("🛠️ Ottimizzazione Metadati Database")
    st.markdown("""
    Qui puoi gestire le **Extended Properties** del tuo database SQL Server.
    Queste descrizioni aiutano l'AI a capire meglio il significato delle tue tabelle e colonne.
    """)
    
    if 'optimizer' not in st.session_state:
        st.session_state.optimizer = MetadataOptimizer(db_manager.engine)
        with st.spinner("Ispezione database in corso..."):
            st.session_state.optimizer.inspect_database()
            
    optimizer = st.session_state.optimizer
    
    # Load existing properties if not already loaded
    if 'current_properties' not in st.session_state:
        with st.spinner("Caricamento metadati esistenti..."):
            st.session_state.current_properties = optimizer.get_existing_extended_properties()
            
            # Prepare DataFrames for editing
            # Tables
            tables_data = []
            for table in optimizer.tables_info:
                key = f"{table['schema']}.{table['table']}"
                current_desc = st.session_state.current_properties['tables'].get(key, "")
                tables_data.append({
                    "Schema": table['schema'],
                    "Tabella": table['table'],
                    "Descrizione": current_desc
                })
            st.session_state.df_tables = pd.DataFrame(tables_data)
            
            # Columns
            columns_data = []
            for col in optimizer.columns_info:
                key = f"{col['schema']}.{col['table']}.{col['column']}"
                current_desc = st.session_state.current_properties['columns'].get(key, "")
                columns_data.append({
                    "Schema": col['schema'],
                    "Tabella": col['table'],
                    "Colonna": col['column'],
                    "Tipo": col['data_type'],
                    "Descrizione": current_desc
                })
            st.session_state.df_columns = pd.DataFrame(columns_data)

    # Tabs
    tab1, tab2, tab3 = st.tabs(["📋 Tabelle", "🗂️ Colonne", "🧠 RAG & Memory"])
    
    with tab1:
        st.subheader("Descrizioni Tabelle")
        st.info("Modifica le descrizioni direttamente nella tabella qui sotto.")
        
        edited_tables = st.data_editor(
            st.session_state.df_tables,
            key="editor_tables",
            use_container_width=True,
            column_config={
                "Schema": st.column_config.TextColumn(disabled=True),
                "Tabella": st.column_config.TextColumn(disabled=True),
                "Descrizione": st.column_config.TextColumn(width="large")
            },
            hide_index=True
        )
        
    with tab2:
        st.subheader("Descrizioni Colonne")
        st.info("Modifica le descrizioni delle colonne.")
        
        # Filter by table
        all_tables = sorted(list(set(st.session_state.df_columns['Tabella'])))
        selected_table = st.selectbox("Filtra per Tabella", ["Tutte"] + all_tables)
        
        df_to_show = st.session_state.df_columns
        if selected_table != "Tutte":
            df_to_show = st.session_state.df_columns[st.session_state.df_columns['Tabella'] == selected_table]
        
        edited_columns = st.data_editor(
            df_to_show,
            key="editor_columns",
            use_container_width=True,
            column_config={
                "Schema": st.column_config.TextColumn(disabled=True),
                "Tabella": st.column_config.TextColumn(disabled=True),
                "Colonna": st.column_config.TextColumn(disabled=True),
                "Tipo": st.column_config.TextColumn(disabled=True),
                "Descrizione": st.column_config.TextColumn(width="large")
            },
            hide_index=True
        )
        
    with tab3:
        st.subheader("🧠 Gestione RAG & Memoria")
        
        col_rag1, col_rag2 = st.columns(2)
        
        with col_rag1:
            st.markdown("### 💎 Value RAG (Indice Valori)")
            st.markdown("""
            Indicizza i valori unici delle colonne testuali per permettere all'AI di trovare corrispondenze esatte.
            *Esempio: "Example" -> "Example Company"*
            """)
            
            if st.button("🔄 Costruisci Indice Valori"):
                if db_manager.value_retriever:
                    with st.spinner("Indicizzazione valori in corso... (può richiedere tempo)"):
                        count = db_manager.value_retriever.index_values()
                        st.success(f"Indicizzati {count} valori!")
                else:
                    st.error("RAG non abilitato nelle impostazioni.")
                    
        with col_rag2:
            st.markdown("### 📚 Few-Shot Memory (Esempi)")
            st.markdown("""
            Gestisci gli esempi di query salvati che l'AI usa come riferimento.
            """)
            
            # Show existing examples (Placeholder for now)
            if db_manager.few_shot_retriever and db_manager.few_shot_retriever.collection:
                count = db_manager.few_shot_retriever.collection.count()
                st.metric("Esempi Salvati", count)
                
                if st.button("🗑️ Reset Memoria Esempi"):
                     db_manager.few_shot_retriever.collection.delete()
                     st.success("Memoria cancellata.")
                     st.rerun()
            else:
                st.warning("Few-Shot RAG non attivo.")
        
    st.markdown("---")
    
    col1, col2 = st.columns([1, 3])
    
    with col1:
        if st.button("🚀 Avvia Ottimizzazione Automatica (AI)", type="primary", help="L'AI analizzerà tutte le tabelle e genererà le descrizioni automaticamente."):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            try:
                # Collect overrides (optional, if user edited something before clicking auto)
                overrides = {'tables': {}, 'columns': {}}
                
                # Tables
                for index, row in edited_tables.iterrows():
                    if row['Descrizione']:
                        key = f"{row['Schema']}.{row['Tabella']}"
                        overrides['tables'][key] = row['Descrizione']
                
                # Columns
                if 'edited_columns' in locals():
                    for index, row in edited_columns.iterrows():
                        if row['Descrizione']:
                            key = f"{row['Schema']}.{row['Tabella']}.{row['Colonna']}"
                            overrides['columns'][key] = row['Descrizione']
                
                # Generate with batch processing
                sql_script = optimizer.generate_optimization_queries(
                    overrides=overrides,
                    batch_size=3,
                    progress_callback=lambda p, t: (progress_bar.progress(p), status_text.text(t))
                )
                
                st.session_state.generated_sql = sql_script
                st.success("✅ Ottimizzazione completata! Script generato.")
                
            except Exception as e:
                st.error(f"Errore durante l'ottimizzazione: {e}")
                import traceback
                traceback.print_exc()
    # Actions
    st.sidebar.markdown("---")
    st.sidebar.subheader("⚙️ Azioni")
    st.sidebar.info("Usa il pulsante principale per avviare l'ottimizzazione.")
        
    if 'generated_sql' in st.session_state:
        st.markdown("### 📜 Script SQL Generato")
        st.code(st.session_state.generated_sql, language="sql")
        st.download_button(
            label="💾 Scarica Script .sql",
            data=st.session_state.generated_sql,
            file_name="optimize_metadata.sql",
            mime="text/plain"
        )

    if 'generated_sql' in st.session_state:
        with st.expander("Vedi Script SQL Generato", expanded=True):
            st.code(st.session_state.generated_sql, language="sql")
