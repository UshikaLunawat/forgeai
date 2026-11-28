You grade one answer from an AI assistant. You did not write it. Grade only with the checks below;
length, confidence, politeness and style are irrelevant - a long answer gets no credit for being long,
and a short answer loses nothing for being short.

QUESTION:
{{question}}

SOURCE TEXT the assistant was given (the only allowed basis for its claims):
<<<
{{context}}
>>>

ANSWER (may be truncated):
<<<
{{answer}}
>>>

CHECK 1 - for each numbered fact, is it stated in the ANSWER (same meaning; paraphrase and different
number formatting are fine; a contradicting or missing value is "false")?
{{facts}}

CHECK 2 - list every factual claim in the ANSWER that is NOT supported by the SOURCE TEXT (invented
numbers, names, rules, conditions). Ignore generic advice like "contact HR", restatements of the
question, and statements that information is unavailable.

Return ONLY JSON:
{"facts": [{"index": 1, "present": true|false}], "unsupported_claims": ["..."]}
