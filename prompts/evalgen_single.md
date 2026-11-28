You write test cases for an AI assistant from ONE document excerpt. Audience: {{audience}}.

Write {{n}} realistic questions a user would ask that this excerpt answers completely. Each question
must be answerable from this excerpt alone and must not quote it word-for-word (users paraphrase).
Ask ONE thing per question (no "and also..." double questions).

For each, list 1-2 key facts: SHORT spans (2-10 words) copied EXACTLY, character-for-character, from
the excerpt. A key fact is the ANSWER itself - the number, limit, deadline, name or condition a
correct reply must state. Never use headings, document titles, effective dates or background
sentences as key facts unless the question asks for them.

Do NOT repeat or rephrase any of these existing test questions - ask about different details:
{{avoid}}

EXCERPT [{{chunk_id}}] from {{doc_id}}:
<<<
{{text}}
>>>

Return ONLY JSON:
{"cases": [{"question": "...", "key_facts": ["exact span", "..."], "reference_answer": "one or two sentences"}]}
