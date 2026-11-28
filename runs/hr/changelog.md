# Optimizer change log

**Loop ended:** early stop: iteration 1 gained only +0% dev (< min_gain 2%) - not paying for itself

## Change 1 - iteration 1 - hallucination - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** This prevents the assistant from fabricating connections or extensions between policies, eliminating hallucinated claims about how one document modifies or applies to another when such links are not present in the source texts.
- **Failures it addressed:** c13, c15
- **Now passing of those:** none
- **Score before -> after:** dev 90% -> 90%, overall 86% -> 89%, holdout 78% -> 89%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -33,2 +33,5 @@
 
+## Additional rules
+- Only assert statements that are explicitly supported by the provided document excerpts; if a claim about a policy's interaction or applicability is not directly mentioned, respond that the information is not available rather than inferring or extending it.
+
 ## Output format
```
