You write test cases for an AI assistant from ONE document excerpt. Audience: {{audience}}.

Write {{n}} realistic questions a user would ask that this excerpt answers completely. Each question
must be answerable from this excerpt alone and must not quote it word-for-word (users paraphrase).
For each, list 1-3 key facts: SHORT spans (2-12 words) copied EXACTLY, character-for-character, from
the excerpt, that any correct answer must contain (numbers, limits, names, conditions).

Do NOT repeat or rephrase any of these existing test questions - ask about different details:
{{avoid}}

EXCERPT [{{chunk_id}}] from {{doc_id}}:
<<<
{{text}}
>>>

Return ONLY JSON:
{"cases": [{"question": "...", "key_facts": ["exact span", "..."], "reference_answer": "one or two sentences"}]}
