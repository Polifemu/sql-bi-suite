import streamlit as st
import pandas as pd
import plotly.express as px
import io

class UIManager:
    @staticmethod
    def setup_page():
        st.set_page_config(
            page_title="SQL BI Agent",
            page_icon="🤖",
            layout="wide"
        )
        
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
    def render_sidebar(table_list, session_id_callback):
        with st.sidebar:
            st.title("🤖 SQL BI Agent")
            st.markdown("---")
            
            st.subheader("📊 Database Info")
            st.info(f"**Tabelle caricate:** {len(table_list)}")
            
            dim_tables = [t for t in table_list if 'DIM' in t.upper()]
            fatti_tables = [t for t in table_list if 'FATTI' in t.upper()]
            
            st.metric("Dimensioni (DIM)", len(dim_tables))
            st.metric("Fatti (FATTI)", len(fatti_tables))
            
            st.markdown("---")
            
            with st.expander("📁 Tabelle DIM", expanded=False):
                for table in sorted(dim_tables)[:15]:
                    st.text(f"• {table}")
                if len(dim_tables) > 15:
                    st.text(f"... e altre {len(dim_tables) - 15} tabelle")
            
            with st.expander("📁 Tabelle FATTI", expanded=False):
                for table in sorted(fatti_tables):
                    st.text(f"• {table}")
            
            st.markdown("---")
            
            if st.button("🆕 Nuova Sessione", use_container_width=True):
                session_id_callback()
                st.success("Nuova sessione avviata!")
                st.rerun()
            
            st.markdown("---")
            
            st.subheader("💡 Esempi di domande")
            examples = [
                "Quali tabelle sono disponibili?",
                "Mostrami i primi 5 clienti",
                "Quante sedi abbiamo nel database?",
                "Analisi ricavi per sede anno corrente",
                "Top 10 clienti per fatturato"
            ]
            
            for example in examples:
                if st.button(example, key=f"ex_{example}", use_container_width=True):
                    st.session_state.messages.append({"role": "user", "content": example})
                    st.rerun()

    @staticmethod
    def display_chat_history():
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                content = message["content"]
                if message["role"] == "assistant":
                    UIManager.process_structured_response(content, render=True)
                else:
                    st.markdown(content)

    @staticmethod
    def process_structured_response(content, render=True):
        # Parsing logic
        chart_type_start = content.find("===CHART_TYPE_START===")
        chart_type_end = content.find("===CHART_TYPE_END===")
        chart_config_start = content.find("===CHART_CONFIG_START===")
        chart_config_end = content.find("===CHART_CONFIG_END===")
        csv_start = content.find("===CSV_START===")
        csv_end = content.find("===CSV_END===")
        analysis_start = content.find("===ANALYSIS_START===")
        analysis_end = content.find("===ANALYSIS_END===")

        if csv_start != -1 and csv_end != -1:
            # Extract components
            chart_type = "none"
            if chart_type_start != -1 and chart_type_end != -1:
                chart_type_content = content[chart_type_start + len("===CHART_TYPE_START==="):chart_type_end].strip()
                chart_type = chart_type_content.split('\n')[0].strip().lower()
                chart_type = chart_type.replace('[', '').replace(']', '').strip()

            chart_config = {}
            if chart_config_start != -1 and chart_config_end != -1:
                config_content = content[chart_config_start + len("===CHART_CONFIG_START==="):chart_config_end].strip()
                for line in config_content.split('\n'):
                    if ':' in line:
                        key, value = line.split(':', 1)
                        chart_config[key.strip()] = value.strip()

            csv_content = content[csv_start + len("===CSV_START==="):csv_end].strip()
            
            analysis_text = None
            if analysis_start != -1 and analysis_end != -1:
                analysis_text = content[analysis_start + len("===ANALYSIS_START==="):analysis_end].strip()

            if render:
                UIManager.render_response_components(chart_type, chart_config, csv_content, analysis_text)
        else:
            if render:
                st.markdown(content)

    @staticmethod
    def render_response_components(chart_type, chart_config, csv_content, analysis_text):
        df = None
        if csv_content and csv_content != "Nessun dato disponibile":
            try:
                df = pd.read_csv(io.StringIO(csv_content))
            except Exception as e:
                st.warning(f"⚠️ Impossibile parsare CSV: {e}")

        if df is not None and not df.empty:
            if chart_type in ['bar', 'line', 'pie', 'scatter']:
                st.subheader("📊 Visualizzazione")
                
                x_col = chart_config.get('x_column', df.columns[0])
                y_col = chart_config.get('y_column', df.columns[1] if len(df.columns) > 1 else df.columns[0])
                title = chart_config.get('title', 'Analisi Dati')
                
                try:
                    fig = None
                    if chart_type == 'bar':
                        fig = px.bar(df, x=x_col, y=y_col, title=title, color=y_col, color_continuous_scale='Blues')
                        fig.update_layout(showlegend=False)
                    elif chart_type == 'line':
                        fig = px.line(df, x=x_col, y=y_col, title=title, markers=True)
                    elif chart_type == 'pie':
                        fig = px.pie(df, names=x_col, values=y_col, title=title, hole=0.3)
                        fig.update_traces(textposition='inside', textinfo='percent+label')
                    elif chart_type == 'scatter':
                        fig = px.scatter(df, x=x_col, y=y_col, title=title, color=y_col)
                    
                    if fig:
                        fig.update_layout(height=500)
                        st.plotly_chart(fig, use_container_width=True)
                    
                    with st.expander("📋 Visualizza dati in formato tabella"):
                        st.dataframe(df, use_container_width=True)
                        UIManager.download_button(df)
                except Exception as e:
                    st.error(f"⚠️ Errore grafico: {e}")
                    st.dataframe(df, use_container_width=True)
            else:
                st.subheader("📋 Dati")
                st.dataframe(df, use_container_width=True)
                UIManager.download_button(df)
        
        if df is not None:
            st.markdown("---")
            st.markdown("### 💬 Analisi")
        
        if analysis_text:
            st.markdown(analysis_text)

    @staticmethod
    def download_button(df):
        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 Scarica CSV",
            data=csv,
            file_name="query_results.csv",
            mime="text/csv"
        )
