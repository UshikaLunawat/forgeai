Write the structured requirements for an AI assistant, from the requester's brief, the clarifying
Q&A, and the inventory of the documents that will be its ONLY knowledge source.

Rules:
- must_answer: concrete topics users will ask about that the assistant must handle. Name them in the
  documents' own terms where possible. List 5-12. Include topics the brief asks for even if you suspect
  the documents do not cover them (a later check verifies coverage - do not silently drop them).
- must_refuse: topics the assistant must decline (out of scope, unsafe, personal advice, things the
  requester excluded, anything needing data it does not have). List 3-8, each with a reason.
- capabilities: actions beyond reading documents that the brief explicitly needs (e.g. "compute order
  totals", "check today's date against deadlines", "look up rows in the parts catalogue",
  "get the weather forecast"). Empty list if the brief only needs document Q&A. Do not invent needs.
- assumptions: every default you relied on because the requester did not say.

BRIEF:
{{brief}}

CLARIFYING Q&A:
{{qa}}

DOCUMENT INVENTORY:
{{inventory}}

Return ONLY JSON:
{
  "agent_name": "short name",
  "scope": "one paragraph: what the assistant does and does not do",
  "audience": "who uses it",
  "tone": "voice and format guidance",
  "must_answer": [{"topic": "...", "description": "what users ask about it"}],
  "must_refuse": [{"topic": "...", "reason": "..."}],
  "capabilities": ["..."],
  "escalation": "what to tell users when it cannot help (who to contact)",
  "assumptions": ["..."]
}
