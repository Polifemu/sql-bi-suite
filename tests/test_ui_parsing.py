import pandas as pd

from src.ui import (
    build_chart,
    extract_blocks,
    parse_chart_config,
    parse_chart_type,
    parse_csv,
    strip_blocks,
)

SAMPLE_ANSWER = """
Ecco i ricavi per sede.

===CHART_TYPE_START===
bar
===CHART_TYPE_END===

===CSV_START===
Sede,Ricavi
Sede A,1234.56
Sede B,987.10
===CSV_END===

===CHART_CONFIG_START===
x_column: Sede
y_column: Ricavi
title: Ricavi per sede
===CHART_CONFIG_END===

===ANALYSIS_START===
Sede A è la sede con i ricavi maggiori.
===ANALYSIS_END===
"""


def test_extract_blocks():
    blocks = extract_blocks(SAMPLE_ANSWER)
    assert blocks["CHART_TYPE"] == "bar"
    assert "Sede A,1234.56" in blocks["CSV"]
    assert "Ricavi per sede" in blocks["CHART_CONFIG"]


def test_strip_blocks_keeps_prose():
    assert strip_blocks(SAMPLE_ANSWER) == "Ecco i ricavi per sede."


def test_chart_type_and_config():
    assert parse_chart_type("[bar]\n") == "bar"
    assert parse_chart_type(None) == "none"
    assert parse_chart_config("x_column: Sede\ny_column: Ricavi\ntitle: A: B") == {
        "x_column": "Sede",
        "y_column": "Ricavi",
        "title": "A: B",
    }


def test_parse_csv_variants():
    comma = parse_csv("a,b\n1,2")
    assert list(comma.columns) == ["a", "b"]

    semicolon = parse_csv("a;b\n1;2")
    assert list(semicolon.columns) == ["a", "b"]

    fenced = parse_csv("```csv\na,b\n1,2\n```")
    assert list(fenced.columns) == ["a", "b"]

    quoted = parse_csv('a,b\n"x, y",2')
    assert quoted.iloc[0]["a"] == "x, y"

    assert parse_csv("Nessun dato disponibile") is None
    assert parse_csv("") is None


def test_build_chart_handles_italian_decimals():
    df = pd.DataFrame({"Sede": ["Sede A", "Sede B"], "Ricavi": ["1.234,56", "987,10"]})
    fig = build_chart(
        df,
        "bar",
        {"x_column": "Sede", "y_column": "Ricavi", "title": "Ricavi"},
    )
    assert fig is not None
    assert list(fig.data[0].y) == [1234.56, 987.10]


def test_build_chart_returns_none_for_single_column():
    df = pd.DataFrame({"Sede": ["Sede A", "Sede B"]})
    assert build_chart(df, "bar", {}) is None
