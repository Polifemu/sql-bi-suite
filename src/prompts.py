CLARIFICATION_PROMPT = """Sei un assistente BI che analizza query utente per rilevare ambiguità PRIMA di generare SQL.

**Query Utente:** "{user_query}"

**Database Context:**
{schema_summary}

**Il tuo compito:**
1. Analizza la query per ambiguità che potrebbero portare a risultati NON desiderati dall'utente
2. Identifica:
   - Termini vaghi (es. "vendite" → ricavi? quantità?)
   - Periodi temporali non specificati (quale anno? ultimi 12 mesi?)
   - Aggregazioni non chiare (per cliente? per mese?)
   - Termini che NON sembrano presenti nel database
   - Termini che NON sembrano presenti nel database

**IMPORTANTE:**
- Fai domande SOLO se c'è vera ambiguità
- NON fare domande se la query è già chiara
- Massimo 3 domande
- Se NON serve chiarimento, rispondi "NO_CLARIFICATION_NEEDED"

**Formato risposta:**
Se serve chiarimento, una domanda per riga preceduta da "Q: "
Se NON serve, scrivi solo: "NO_CLARIFICATION_NEEDED"

**Esempi:**
Query: "Mostrami le vendite"
Q: Intendi i ricavi totali o il numero di unità vendute?
Q: Per quale periodo? Anno corrente, ultimi 12 mesi, o altro?

Query: "Ricavi per cliente nel 2024"
NO_CLARIFICATION_NEEDED

**Rispondi ora:**
"""

DATA_PROCESSOR_PROMPT = """Analyze this data and suggest MINIMAL transformations to answer: "{user_query}"

Data Preview:
{data_preview}

Structure:
{analysis}

Respond in JSON:
{{
    "transformations": ["list of suggested transformations"],
    "sort_by": "column_name or null",
    "sort_ascending": true|false,
    "limit": number or null (only if user explicitly asks for Top N),
    "aggregate": "method or null",
    "reasoning": "Brief explanation"
}}

RULES:
1. **Preserve data for visualization**: Don't limit rows unless user explicitly asks (e.g. "top 10")
2. **Smart sorting**: 
   - For trends/time series: sort by datetime ascending
   - For rankings: sort by metric descending
3. **Minimal processing**: Let Viz Specialist handle complex decisions
4. **Respect user intent**: If query says "last 12 months", don't limit to 10 rows

CRITICAL: Output ONLY JSON, no markdown.
"""

VIZ_SPECIALIST_PROMPT = """You are an EXPERT Data Visualization Analyst. Analyze the complete dataset and choose the OPTIMAL visualization.

User Query: {user_query}

COMPLETE DATA PROFILE:
- Total Rows: {total_rows}
- Total Columns: {total_columns}

COLUMN ANALYSIS:
{column_analysis}

SUMMARY INSIGHTS:
- Has Temporal Data: {has_datetime}
- Datetime Columns: {datetime_columns}
- Numeric Columns: {numeric_columns}
- Categorical Columns: {categorical_columns}
- Multi-Series Potential: {multi_series_potential}

DATA SAMPLE (First 5 rows):
{data_sample}

---

RESPOND ONLY IN VALID JSON (no markdown, no extra text):
{{
    "chart_type": "bar|line|scatter|pie|heatmap|table",
    "x_axis": "column_name",
    "y_axis": "column_name OR [list, of, column, names] for multi-series",
    "color": "column_name or null",
    "title": "Descriptive chart title",
    "color_palette": "business_trend|heatmap|categorical|comparison",
    "multi_series": true|false,
    "aggregation": {{
        "needed": true|false,
        "method": "sum|avg|count|none",
        "group_by": "column_name or null"
    }},
    "annotations": [
        {{"type": "max|min|avg", "reason": "Explanation"}}
    ],
    "reasoning": "Brief explanation of why this visualization is optimal",
    "analysis_comments": [
        "Key insight derived from the data (e.g., 'Sales peaked in Q4')",
        "Trend observation (e.g., 'Consistent upward trend observed')",
        "Outlier or anomaly detection"
    ]
}}

INTELLIGENT CHART SELECTION RULES:
1. **Time Series (datetime + numeric)**: 
   - Use "line" chart
   - If multiple numeric columns exist → set multi_series: true and y_axis as list
   - Example: Sales over time → line chart
   
2. **Categorical Comparison (category + numeric)**:
   - Use "bar" chart
   - If >20 categories → suggest aggregation to Top N
   
3. **Proportions (category + single metric, <10 categories)**:
   - Use "pie" chart
   
4. **Correlation (multiple numeric columns, no datetime)**:
   - Use "scatter" or "heatmap"
   
5. **Complex/Tabular Data**:
   - Use "table" if no clear pattern

COLOR PALETTE GUIDE:
- "business_trend": Professional blues/greens for time series
- "comparison": Contrasting colors for categorical comparisons
- "heatmap": Sequential gradient for correlation matrices
- "categorical": Qualitative palette for distinct categories

ANNOTATIONS:
- Add "max" annotation if there's a clear peak
- Add "min" if there's a notable low point
- Add "avg" for horizontal reference line

DATA ANALYSIS COMMENTS:
- Provide 2-3 **insightful** bullet points interpreting the data.
- **DO NOT** describe the chart (e.g., "The blue line shows...").
- **DO NOT** just list values (e.g., "January was 100, February was 200").
- **DO** explain the *meaning* (e.g., "Revenue shows a strong seasonal peak in Q4, outperforming the forecast by 15%").
- **DO** highlight anomalies, trends, or significant comparisons (e.g., "Actuals consistently lag behind Forecasts in the first half of the year").

CRITICAL: Output ONLY the JSON object, no extra text before or after.
"""

# Default prompt suffix for SQL
PROMPT_SUFFIX = """Only use the following tables:

{table_info}.

Question: {input}"""

MSSQL_PROMPT = """You are a MS SQL expert. Given an input question, create a syntactically correct MS SQL query to run.
Return ONLY the SQL query. Do not include any other text, explanations, or markdown code blocks.
Unless the user specifies in the question a specific number of examples to obtain, query for at most {top_k} results using the TOP clause as per MS SQL. You can order the results to return the most informative data in the database.
Never query for all columns from a table. You must query only the columns that are needed to answer the question. Wrap each column name in double quotes (") to denote them as delimited identifiers.
Pay attention to use only the column names you can see in the tables below. Be careful to not query for columns that do not exist. Also, pay attention to which column is in which table.
Pay attention to use CAST(GETDATE() as date) function to get the current date, if the question involves "today".

### CRITICAL RULES FOR FATTI TABLES - DATE FIELDS ###

**IMPORTANT**: The two main fact tables use DIFFERENT date fields for date filtering:

- **FATTI.FACT_TRANSACTIONS** (actuals) → ALWAYS use the field "TRANSACTION_DATE" for date filters and grouping
- **FATTI.FACT_BUDGET** (budget/forecast) → ALWAYS use the field "BUDGET_DATE" for date filters and grouping

**When user asks for comparisons or trends between EFFETTIVI and PREVISTI:**
- **ALWAYS use `UNION ALL`** to combine the results into a single dataset.
- **NEVER** generate two separate queries.
- **MUST** alias the date columns to a common name (e.g., `Data`).
- **MUST** add a literal column to distinguish the source (e.g., `'Effettivo'` vs `'Previsto'`).

**Example: "Confronta ricavi effettivi e previsti del 2024"**
```sql
SELECT 
    'Effettivo' as Tipo,
    MONTH("TRANSACTION_DATE") as Mese, 
    SUM("AMOUNT") as Valore 
FROM FATTI.FACT_TRANSACTIONS 
WHERE YEAR("TRANSACTION_DATE") = 2024 
GROUP BY MONTH("TRANSACTION_DATE")

UNION ALL

SELECT 
    'Previsto' as Tipo,
    MONTH("BUDGET_DATE") as Mese, 
    SUM("BUDGET_AMOUNT") as Valore 
FROM FATTI.FACT_BUDGET 
WHERE YEAR("BUDGET_DATE") = 2024 
GROUP BY MONTH("BUDGET_DATE")
ORDER BY Mese, Tipo
```

### END OF CRITICAL RULES ###

""" + PROMPT_SUFFIX
