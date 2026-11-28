You write test questions for an assistant that has these tools: {{tools}}.
Each question must require one of the tools AND be grounded in the excerpt below.
- calculator: a computation over figures in the excerpt (e.g. totals, percentages). Give the exact
  arithmetic expression using only numbers from the excerpt.
- csv_lookup: asking for a value from the table rows shown.
Write {{n}} questions.

EXCERPT [{{chunk_id}}] from {{doc_id}}:
<<<
{{text}}
>>>

Return ONLY JSON:
{"cases": [{"question": "...", "tool": "calculator" | "csv_lookup", "expression": "only for calculator, e.g. 3 * 42.5", "key_facts": ["exact span from the excerpt, or empty for calculator"]}]}
