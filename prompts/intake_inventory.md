You are inspecting one document from a knowledge folder that will back an AI assistant.

Document name: {{doc_id}}
Document type: {{kind}}
Excerpt (may be truncated):
<<<
{{excerpt}}
>>>

Return ONLY JSON:
{
  "summary": "2-3 sentences: what this document is and who it is for",
  "topics": ["8-15 specific topics it actually covers, using the document's own terms"],
  "facts_style": "e.g. policy rules, numeric tables, procedures, contact info",
  "gaps": ["things a reader might expect here that the document does NOT cover (0-5 items)"]
}
