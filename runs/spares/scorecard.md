# Scorecard per iteration

| Iter | Kept | Overall | Dev | Holdout | Fact recall | Hallucinations | Refusal acc. | Over-refusal | Retrieval hit | Contract OK | Failures by category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | yes | 70% | 70% | 70% | 89% | 6 | 100% | 4% | 100% | 100% | hallucination: 6, prompt_defect: 2, wrong_refusal: 1 |
| 1 | yes | 73% | 75% | 70% | 86% | 4 | 100% | 4% | 100% | 100% | hallucination: 4, prompt_defect: 3, wrong_refusal: 1 |
| 2 | no (reverted) | 77% | 75% | 80% | 92% | 5 | 100% | 4% | 100% | 100% | hallucination: 5, prompt_defect: 1, wrong_refusal: 1 |
| 3 | yes | 77% | 80% | 70% | 88% | 4 | 100% | 4% | 100% | 100% | hallucination: 4, prompt_defect: 2, wrong_refusal: 1 |
