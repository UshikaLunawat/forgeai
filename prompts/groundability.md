You check whether a knowledge base can support a topic an assistant is required to answer.
Be strict: "supported" means the excerpts contain the actual information needed to answer typical
questions on this topic, not just that the words appear. If unsure, say "partial".

TOPIC: {{topic}}
WHAT USERS ASK: {{description}}

EXCERPTS (retrieved from the documents; ids in brackets):
{{excerpts}}

Return ONLY JSON:
{
  "verdict": "supported" | "partial" | "unsupported",
  "evidence": [{"chunk_id": "id from the brackets", "quote": "an EXACT short quote (5-25 words) copied character-for-character from that excerpt"}],
  "missing": "what users would ask about this topic that the excerpts cannot answer ('' if nothing)"
}
