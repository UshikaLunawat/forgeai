Decide which tools an AI assistant needs. Attach a tool ONLY if typical user requests in the
requirements cannot be served without it. Document Q&A alone needs no tools - the assistant already
gets retrieved document excerpts. Attaching an unnecessary tool is a defect.

REQUIREMENTS:
scope: {{scope}}
must answer: {{must_answer}}
capabilities requested: {{capabilities}}
documents: {{documents}}

AVAILABLE TOOLS:
{{tools}}

Return ONLY JSON:
{"decisions": [{"tool": "name", "attach": true|false, "justification": "which requirement needs it, or why not"}]}
Include one decision for every available tool.
