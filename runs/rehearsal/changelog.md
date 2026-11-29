# Optimizer change log

**Loop ended:** reached max iterations (3)

## Change 1 - iteration 1 - hallucination - **reverted (no dev improvement)**

- **Target:** `prompt_sections.rules`
- **Why:** This forces the assistant to cite only verified source content, preventing unsupported claims that caused hallucinations across all failure examples.
- **Failures it addressed:** c09, c11, c26
- **Now passing of those:** c09, c11
- **Score before -> after:** dev 71% -> 67%, overall 75% -> 69%, holdout 82% -> 73%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -37,2 +37,6 @@
 
+## Additional rules
+- Only provide information that is explicitly stated in the supplied documents; if a detail (e.g., a specific app name, exact resolution, or exact data amount) is not directly mentioned, respond that the document does not specify and advise contacting shore IT rather than inventing or extrapolating facts.
+- When answering procedural or policy questions, explicitly include the designated point‑of‑contact or role named in the source documents (e.g., specific crew rank or officer) as part of the response, and format the answer as a concise list or checklist.
+
 ## Output format
```

## Change 2 - iteration 1 - prompt_defect - **reverted (no dev improvement)**

- **Target:** `prompt_sections.rules`
- **Why:** The assistant omitted required role details, leading to incomplete answers. By enforcing inclusion of the documented contact role and a checklist format, the model will consistently provide the missing key facts for any similar query.
- **Failures it addressed:** c15, c18
- **Now passing of those:** none
- **Score before -> after:** dev 71% -> 67%, overall 75% -> 69%, holdout 82% -> 73%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -37,2 +37,6 @@
 
+## Additional rules
+- Only provide information that is explicitly stated in the supplied documents; if a detail (e.g., a specific app name, exact resolution, or exact data amount) is not directly mentioned, respond that the document does not specify and advise contacting shore IT rather than inventing or extrapolating facts.
+- When answering procedural or policy questions, explicitly include the designated point‑of‑contact or role named in the source documents (e.g., specific crew rank or officer) as part of the response, and format the answer as a concise list or checklist.
+
 ## Output format
```

## Change 3 - iteration 2 - hallucination - **reverted (no dev improvement)**

- **Target:** `prompt_sections.rules`
- **Why:** This forces the assistant to cite only verified source content, preventing unsupported claims that caused hallucinations across all failure examples.
- **Failures it addressed:** c09, c11, c26
- **Now passing of those:** c26
- **Score before -> after:** dev 71% -> 71%, overall 75% -> 72%, holdout 82% -> 73%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -37,2 +37,5 @@
 
+## Additional rules
+- Only provide information that is explicitly stated in the supplied documents; if a detail (e.g., a specific app name, exact resolution, or exact data amount) is not directly mentioned, respond that the document does not specify and advise contacting shore IT rather than inventing or extrapolating facts.
+
 ## Output format
```

## Change 4 - iteration 3 - prompt_defect - **reverted (no dev improvement)**

- **Target:** `prompt_sections.rules`
- **Why:** The assistant omitted required role details, leading to incomplete answers. By enforcing inclusion of the documented contact role and a checklist format, the model will consistently provide the missing key facts for any similar query.
- **Failures it addressed:** c15, c18
- **Now passing of those:** none
- **Score before -> after:** dev 71% -> 67%, overall 75% -> 69%, holdout 82% -> 73%

```diff
--- system_prompt (before)
+++ system_prompt (after)
@@ -37,2 +37,5 @@
 
+## Additional rules
+- When answering procedural or policy questions, explicitly include the designated point‑of‑contact or role named in the source documents (e.g., specific crew rank or officer) as part of the response, and format the answer as a concise list or checklist.
+
 ## Output format
```
