A keyword retriever failed to find the right document for these user questions because users and
documents use different words. For each question you see the passage that SHOULD have been found.
Propose query expansions: map words/phrases users typed to the vocabulary the documents use.
Keys must be words that appear in the questions; values must be words that appear in the passages.
Make them general (they apply to all future questions), max 8 entries.

{{examples}}

Return ONLY JSON:
{"expansions": {"user word": ["document word", "document phrase"]}, "rationale": "..."}
