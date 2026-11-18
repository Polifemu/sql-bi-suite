"""Streamlit UI helpers and parsing of the agent's structured answer."""

from __future__ import annotations

import io
import re

import pandas as pd
import plotly.express as px
import streamlit as st

# Blocks emitted by the prompt, e.g. ===CSV_START=== ... ===CSV_END===
BLOCK_PATTERN = re.compile(
    r"===([A-Z0-9_]+)_START===(.*?)===\1_END===",
    re.DOTALL,
)

NO_DATA_MESSAGES = {"nessun dato disponibile", "no data", "no data available"}


def extract_blocks(content: str) -> dict[str, str]:
    """Return ``{BLOCK_NAME: content}`` for every complete marker block."""
    return {
        match.group(1): match.group(2).strip()
        for match in BLOCK_PATTERN.finditer(content or "")
    }


def strip_blocks(content: str) -> str:
    """Remove marker blocks, leaving any prose written around them."""
    return BLOCK_PATTERN.sub("", content or "").strip()


def parse_chart_type(block: str | None) -> str:
    if not block:
        return "none"
    value = block.strip().splitlines()[0].strip().lower()
    return value.strip("[] ").strip()


def parse_chart_config(block: str | None) -> dict[str, str]:
    config: dict[str, str] = {}
    for line in (block or "").splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        if key in {"x_column", "y_column", "title"}:
            config[key] = value.strip()
    return config


def _guess_separator(text: str) -> str:
    """Guess the CSV delimiter from the header, ignoring quoted fields."""
    header = text.splitlines()[0] if text.splitlines() else ""
    header = re.sub(r'"[^"]*"', "", header)
    counts = {
        ",": header.count(","),
        ";": header.count(";"),
        "\t": header.count("\t"),
    }
    best = max(counts, key=counts.get)
    return best if counts[best] else ","


def parse_csv(text: str | None) -> pd.DataFrame | None:
    """Parse the CSV block, tolerating markdown fences and common variants."""
    if not text:
        return None

    cleaned = text.strip()
    if cleaned.lower() in NO_DATA_MESSAGES:
        return None

    # Some models wrap the block in ```csv ... ```
    cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    if not cleaned or cleaned.lower() in NO_DATA_MESSAGES:
        return None

    separator = _guess_separator(cleaned)
    options = [{"sep": separator}]
    for candidate in (",", ";", "\t"):
        if candidate != separator:
            options.append({"sep": candidate})
    if separator != ",":
        options.append({"sep": separator, "decimal": ","})

    for kwargs in options:
        try:
            df = pd.read_csv(io.StringIO(cleaned), **kwargs)
        except Exception:  # noqa: BLE001 - try the next CSV dialect
            df = None
        if df is not None and (not df.empty or len(df.columns) > 0):
            return df

    return None


def _resolve_columns(df: pd.DataFrame, config: dict[str, str]) -> tuple[str, str] | None:
    if len(df.columns) < 2:
        return None

    x_column = config.get("x_column", "")
    y_column = config.get("y_column", "")

    if x_column not in df.columns:
        x_column = str(df.columns[0])
    if y_column not in df.columns or y_column == x_column:
        candidates = [str(column) for column in df.columns[1:]]
        if not candidates:
            return None
        y_column = candidates[0]

    return x_column, y_column


def _coerce_numeric(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().any():
        return numeric
    # Fallback for values such as "1.234,56" or "1234,56".
    normalized = series.astype(str).str.replace(".", "", regex=False).str.replace(
        ",", ".", regex=False
    )
    return pd.to_numeric(normalized, errors="coerce")


def build_chart(
    df: pd.DataFrame, chart_type: str, config: dict[str, str]
) -> object | None:
    columns = _resolve_columns(df, config)
    if columns is None:
        return None

    x_column, y_column = columns
    working = df.copy()
    working[y_column] = _coerce_numeric(working[y_column])
    working = working.dropna(subset=[y_column])
    if working.empty:
        return None

    title = config.get("title") or "Analisi Dati"
    try:
        if chart_type == "bar":
            fig = px.bar(working, x=x_column, y=y_column, title=title)
        elif chart_type == "line":
            fig = px.line(working, x=x_column, y=y_column, title=title, markers=True)
        elif chart_type == "pie":
            fig = px.pie(working, names=x_column, values=y_column, title=title, hole=0.3)
            fig.update_traces(textposition="inside", textinfo="percent+label")
        elif chart_type == "scatter":
            fig = px.scatter(working, x=x_column, y=y_column, title=title, color=y_column)
        else:
            return None
    except Exception:  # noqa: BLE001 - fall back to the table view
        return None

    fig.update_layout(height=500, margin={"l": 20, "r": 20, "t": 60, "b": 20})
    return fig


class UIManager:
    @staticmethod
    def setup_page():
        st.set_page_config(
            page_title="SQL BI Agent",
            page_icon="🤖",
            layout="wide",
        )

    @staticmethod
    def render_sidebar(table_list, reset_callback):
        with st.sidebar:
            st.title("🤖 SQL BI Agent")
            st.markdown("---")

            st.subheader("📊 Database Info")
            st.info(f"**Tabelle caricate:** {len(table_list)}")

            dim_tables = [t for t in table_list if t.upper().startswith("DIM.")]
            fatti_tables = [t for t in table_list if t.upper().startswith("FATTI.")]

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
                reset_callback()
                st.rerun()

            st.markdown("---")

            st.subheader("💡 Esempi di domande")
            examples = [
                "Quali tabelle sono disponibili?",
                "Mostrami i primi 5 clienti",
                "Quante sedi abbiamo nel database?",
                "Analisi ricavi per sede anno corrente",
                "Top 10 clienti per fatturato",
            ]

            for example in examples:
                if st.button(example, key=f"ex_{example}", use_container_width=True):
                    # The main page will execute this question on the next run.
                    st.session_state.pending_prompt = example
                    st.rerun()

    @staticmethod
    def display_chat_history():
        for index, message in enumerate(st.session_state.messages):
            with st.chat_message(message["role"]):
                if message["role"] == "assistant":
                    UIManager.process_structured_response(
                        message["content"],
                        render=True,
                        key_prefix=f"msg_{index}",
                    )
                else:
                    st.markdown(message["content"])

    @staticmethod
    def process_structured_response(content, render=True, key_prefix="live"):
        """Parse the marker-based answer and render chart/table/analysis."""
        blocks = extract_blocks(content)
        if not blocks:
            if render:
                st.markdown(content)
            return

        if not render:
            return

        narrative = strip_blocks(content)
        if narrative:
            st.markdown(narrative)

        UIManager.render_response_components(
            chart_type=parse_chart_type(blocks.get("CHART_TYPE")),
            chart_config=parse_chart_config(blocks.get("CHART_CONFIG")),
            csv_content=blocks.get("CSV", ""),
            analysis_text=blocks.get("ANALYSIS", "").strip(),
            key_prefix=key_prefix,
        )

    @staticmethod
    def render_response_components(
        chart_type, chart_config, csv_content, analysis_text, key_prefix="live"
    ):
        df = parse_csv(csv_content)

        if df is not None and not df.empty:
            if chart_type in {"bar", "line", "pie", "scatter"}:
                st.subheader("📊 Visualizzazione")
                fig = build_chart(df, chart_type, chart_config)
                if fig is not None:
                    st.plotly_chart(
                        fig,
                        use_container_width=True,
                        key=f"{key_prefix}_chart",
                    )
                else:
                    st.info("Dati non adatti al grafico richiesto: mostro la tabella.")

                with st.expander("📋 Visualizza dati in formato tabella"):
                    st.dataframe(df, use_container_width=True)
                    UIManager.download_button(df, key_prefix)
            else:
                st.subheader("📋 Dati")
                st.dataframe(df, use_container_width=True)
                UIManager.download_button(df, key_prefix)
        elif csv_content and csv_content.strip().lower() not in NO_DATA_MESSAGES:
            st.warning("⚠️ Impossibile interpretare i dati restituiti.")
            st.code(csv_content)

        if analysis_text:
            st.markdown("---")
            st.markdown("### 💬 Analisi")
            st.markdown(analysis_text)

    @staticmethod
    def download_button(df, key_prefix="live"):
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Scarica CSV",
            data=csv,
            file_name="query_results.csv",
            mime="text/csv",
            key=f"{key_prefix}_download",
        )
