# Hypotheses for the main model (EXP02)

Written and committed on 23 December 2026, before the two-stage model was built or run.
They were NOT registered at CP1, and the Week 12 baseline and graph results were already known.
They are therefore prospective for the main model, not a CP1 registration.

Main model: two-tower retriever, then NeuMF re-ranker. Information: ratings up to FY2023.
Metric: NDCG@3 per test firm (FY2025), mean of seeds 1, 2, 3. Settings are chosen on FY2024.
Test: paired bootstrap 95% interval and sign-flip test, Holm-corrected over the three hypotheses.

| ID | Hypothesis | Ablation | Supported when |
|---|---|---|---|
| H1 | The order of past years carries signal beyond the average of past ratings. | Replace the year-by-year history by its mean | full > ablated, corrected p < 0.05 |
| H2 | Past ratios, peer class and sector add signal beyond past ratings. | Add these features to the main model | with features > main, corrected p < 0.05 |
| H3 | The re-ranking stage improves the order given by the retriever. | Retriever only | full > ablated, corrected p < 0.05 |

H2 changes the information set. Its variant is reported as an ablation, never as a like-for-like model.
A hypothesis that is not supported is reported as such.
