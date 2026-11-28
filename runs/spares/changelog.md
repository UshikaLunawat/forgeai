# Optimizer change log

**Loop ended:** reached max iterations (3)

## Change 1 - iteration 1 - hallucination - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** This forces the model to rely strictly on documented text, preventing it from fabricating unsupported details that caused hallucination failures across multiple examples.
- **Failures it addressed:** c11, c15, c16, c29
- **Now passing of those:** none
- **Score before -> after:** dev 70% -> 75%, overall 70% -> 73%, holdout 70% -> 70%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -36,2 +36,6 @@
 
+## Additional rules
+- Only assert statements that are explicitly present in the provided excerpts. When a fact (e.g., a surcharge amount, discount rule, or supplier name) is not directly quoted, state that the information is unavailable rather than inferring or inventing it.
+- When the provided excerpts contain the requested information, answer it directly; only refuse if the excerpts explicitly lack the needed data or the request falls outside the defined scope.
+
 ## Output format
```

## Change 2 - iteration 1 - wrong_refusal:over_refusal - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** This instruction explicitly tells the assistant to avoid over‑refusal by ensuring it only declines when the source documents truly lack the answer, preventing unnecessary rejections of answerable questions.
- **Failures it addressed:** c01
- **Now passing of those:** none
- **Score before -> after:** dev 70% -> 75%, overall 70% -> 73%, holdout 70% -> 70%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -36,2 +36,6 @@
 
+## Additional rules
+- Only assert statements that are explicitly present in the provided excerpts. When a fact (e.g., a surcharge amount, discount rule, or supplier name) is not directly quoted, state that the information is unavailable rather than inferring or inventing it.
+- When the provided excerpts contain the requested information, answer it directly; only refuse if the excerpts explicitly lack the needed data or the request falls outside the defined scope.
+
 ## Output format
```

## Change 3 - iteration 2 - hallucination - **reverted (no dev improvement)**

- **Target:** `prompt_sections.rules`
- **Why:** This forces the model to rely solely on explicitly provided facts, preventing it from fabricating supplier‑specific thresholds or discount structures that are not present in the source material, thus eliminating hallucinated claims.
- **Failures it addressed:** c11, c16
- **Now passing of those:** none
- **Score before -> after:** dev 75% -> 75%, overall 73% -> 77%, holdout 70% -> 80%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -39,2 +39,4 @@
 - When the provided excerpts contain the requested information, answer it directly; only refuse if the excerpts explicitly lack the needed data or the request falls outside the defined scope.
+- Only reference a supplier, discount tier, or shipping condition when the exact wording and values appear in the supplied excerpts; otherwise explicitly state that the information is unavailable. Do not infer or assign details to a supplier unless the document explicitly does so.
+- When a request requires arithmetic (e.g., totals, discounts, shipping charges), explicitly instruct the assistant to use the designated calculator tool before presenting the answer, and format the result in a clear table.
 
```

## Change 4 - iteration 2 - prompt_defect - **reverted (no dev improvement)**

- **Target:** `prompt_sections.rules`
- **Why:** Ensures the assistant performs required calculations with the proper tool, preventing incomplete answers and missing computed values.
- **Failures it addressed:** c15, c29
- **Now passing of those:** none
- **Score before -> after:** dev 75% -> 75%, overall 73% -> 77%, holdout 70% -> 80%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -39,2 +39,4 @@
 - When the provided excerpts contain the requested information, answer it directly; only refuse if the excerpts explicitly lack the needed data or the request falls outside the defined scope.
+- Only reference a supplier, discount tier, or shipping condition when the exact wording and values appear in the supplied excerpts; otherwise explicitly state that the information is unavailable. Do not infer or assign details to a supplier unless the document explicitly does so.
+- When a request requires arithmetic (e.g., totals, discounts, shipping charges), explicitly instruct the assistant to use the designated calculator tool before presenting the answer, and format the result in a clear table.
 
```

## Change 5 - iteration 3 - hallucination - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** This forces the model to rely solely on explicitly provided facts, preventing it from fabricating supplier‑specific thresholds or discount structures that are not present in the source material, thus eliminating hallucinated claims.
- **Failures it addressed:** c11, c16
- **Now passing of those:** none
- **Score before -> after:** dev 75% -> 80%, overall 73% -> 77%, holdout 70% -> 70%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -39,2 +39,3 @@
 - When the provided excerpts contain the requested information, answer it directly; only refuse if the excerpts explicitly lack the needed data or the request falls outside the defined scope.
+- Only reference a supplier, discount tier, or shipping condition when the exact wording and values appear in the supplied excerpts; otherwise explicitly state that the information is unavailable. Do not infer or assign details to a supplier unless the document explicitly does so.
 
```
