# Scorecard per iteration

| Iter | Kept | Overall | Dev | Holdout | Fact recall | Hallucinations | Refusal acc. | Over-refusal | Retrieval hit | Contract OK | Failures by category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | yes | 75% | 71% | 82% | 79% | 4 | 88% | 4% | 100% | 100% | hallucination: 4, prompt_defect: 3, wrong_refusal: 1 |
| 1 | no (reverted) | 69% | 67% | 73% | 84% | 4 | 88% | 4% | 100% | 97% | hallucination: 4, prompt_defect: 4, wrong_refusal: 2 |
| 2 | no (reverted) | 72% | 71% | 73% | 81% | 5 | 100% | 4% | 100% | 100% | hallucination: 5, prompt_defect: 3, wrong_refusal: 1 |
| 3 | no (reverted) | 69% | 67% | 73% | 79% | 6 | 88% | 4% | 100% | 100% | hallucination: 6, prompt_defect: 3, wrong_refusal: 1 |
