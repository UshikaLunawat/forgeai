You are fixing a generated AI assistant. Its evaluation found failures of ONE category. Propose ONE
targeted change to its system prompt that fixes the underlying behaviour - not the specific test
questions. The rule must be general (it must also help on unseen questions), at most 45 words, and
must NOT contain any specific answer, number or fact from the examples (that would leak the test set).

FAILURE CATEGORY: {{category}}
WHAT THIS CATEGORY MEANS: {{meaning}}

CURRENT SYSTEM PROMPT SECTIONS:
--- scope ---
{{scope}}
--- answering strategy ---
{{strategy}}
--- existing additional rules ---
{{rules}}

FAILING EXAMPLES:
{{examples}}

Return ONLY JSON:
{"rule": "the new instruction", "refuse_topics": ["only for under_refusal: general topic names to add to the decline list, else empty"], "rationale": "why this fixes the failures"}
