# Optimizer change log

**Loop ended:** early stop: iteration 2 gained only +0% dev (< min_gain 2%) - not paying for itself

## Change 1 - iteration 1 - hallucination - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** This forces the model to rely solely on documented content, eliminating unsupported claims and preventing hallucinations across all queries.
- **Failures it addressed:** c11, c16, c29
- **Now passing of those:** c29
- **Score before -> after:** dev 75% -> 80%, overall 77% -> 80%, holdout 80% -> 80%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -36,2 +36,6 @@
 
+## Additional rules
+- Only assert statements that are explicitly found in the supplied excerpts; if a detail is not directly stated, respond that the information is unavailable and advise contacting procurement, without adding any inferred or inferred details.
+- When the user asks for a detail that exists in the provided excerpts, answer it directly; only refuse if the excerpt explicitly lacks the requested information or the request is outside the defined scope.
+
 ## Output format
```

## Change 2 - iteration 1 - wrong_refusal:over_refusal - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** Clarifies that refusal is allowed only when the source documents do not contain the answer, preventing the assistant from over‑refusing questions that are actually answerable from the excerpts.
- **Failures it addressed:** c01
- **Now passing of those:** none
- **Score before -> after:** dev 75% -> 80%, overall 77% -> 80%, holdout 80% -> 80%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -36,2 +36,6 @@
 
+## Additional rules
+- Only assert statements that are explicitly found in the supplied excerpts; if a detail is not directly stated, respond that the information is unavailable and advise contacting procurement, without adding any inferred or inferred details.
+- When the user asks for a detail that exists in the provided excerpts, answer it directly; only refuse if the excerpt explicitly lacks the requested information or the request is outside the defined scope.
+
 ## Output format
```

## Change 3 - iteration 2 - hallucination - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** This strict prohibition on invented numbers directly targets hallucination by ensuring the assistant only cites documented facts, eliminating unsupported claims about thresholds or discounts that caused the failures.
- **Failures it addressed:** c11, c16
- **Now passing of those:** none
- **Score before -> after:** dev 80% -> 80%, overall 80% -> 80%, holdout 80% -> 80%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -39,2 +39,4 @@
 - When the user asks for a detail that exists in the provided excerpts, answer it directly; only refuse if the excerpt explicitly lacks the requested information or the request is outside the defined scope.
+- Never fabricate or infer any numeric detail; answer only with values explicitly presented in the supplied excerpts. If a requested figure (e.g., thresholds, discounts, shipping waivers) is not verbatim in the documents, respond that the information is unavailable.
+- When the user asks for information that is present in the provided excerpts, answer it directly; only refuse if the excerpt explicitly lacks the requested detail or the request is outside the defined scope.
 
```

## Change 4 - iteration 2 - wrong_refusal:over_refusal - **accepted**

- **Target:** `prompt_sections.rules`
- **Why:** This clarifies that the assistant should not over‑refuse by checking the excerpts for the requested fact before declining, preventing unnecessary refusals for answerable questions.
- **Failures it addressed:** c01
- **Now passing of those:** none
- **Score before -> after:** dev 80% -> 80%, overall 80% -> 80%, holdout 80% -> 80%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -39,2 +39,4 @@
 - When the user asks for a detail that exists in the provided excerpts, answer it directly; only refuse if the excerpt explicitly lacks the requested information or the request is outside the defined scope.
+- Never fabricate or infer any numeric detail; answer only with values explicitly presented in the supplied excerpts. If a requested figure (e.g., thresholds, discounts, shipping waivers) is not verbatim in the documents, respond that the information is unavailable.
+- When the user asks for information that is present in the provided excerpts, answer it directly; only refuse if the excerpt explicitly lacks the requested detail or the request is outside the defined scope.
 
```
