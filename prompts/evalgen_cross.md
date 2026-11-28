You write ONE test question for an AI assistant that can only be answered by combining BOTH
excerpts below (they come from different documents). Audience: {{audience}}.
If the excerpts cannot sensibly be combined into one realistic question, return {"possible": false}.

Key facts: SHORT spans (2-12 words) copied EXACTLY from the excerpts - at least one from each.

EXCERPT A [{{a_id}}] from {{a_doc}}:
<<<
{{a_text}}
>>>

EXCERPT B [{{b_id}}] from {{b_doc}}:
<<<
{{b_text}}
>>>

Return ONLY JSON:
{"possible": true, "question": "...", "key_facts_a": ["exact span from A"], "key_facts_b": ["exact span from B"], "reference_answer": "..."}
