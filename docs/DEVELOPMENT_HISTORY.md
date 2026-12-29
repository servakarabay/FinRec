# Development history

Git history starts on 23 December 2026. Earlier work was done without version control, so its dates come from the files in the original packages.
Those packages were imported on 27 December, each in its own commit, and the commit message states the original date. No commit was backdated.

| Date (2026) | Work | Evidence |
|---|---|---|
| 5-8 Nov | HW3: KNN with cosine and Pearson similarity, SVD, NMF, random 80/20 split | File dates; `coursework/HW3_surprise/` |
| 15-22 Dec | HW4: matrix factorization and factorization machine on the temporal split | File dates; `coursework/HW4_mf_fm/` |
| 1-7 Dec | HW5: similarity, Bayesian MF, GMF, NeuMF, scoring audit; status report | File dates; `coursework/HW5_similarity_bmf_ncf/` |
| 16 Dec | Company-strategy graph prepared, no graph model run yet | File dates; `coursework/graph_preparation/` |
| 16-18 Dec | Engine v2: data audit, corrected scoring, new companies | Package time 18:54 UTC; import commit |
| 18-20 Dec | Engine v3: common benchmark, 11 sub-strategies, sectors, what-if, API | Package time 19:46 UTC; import commit |
| 20-22 Dec | Engine v4: statement lines from KAP filings, official sectors | Package time 21:55 UTC; import commit |
| 22-25 Dec | Web application | Package time 05:26 UTC; import commit |
| 23 Dec | Week 12 package, runs R001 to R041 | `run_registry.csv`, 07:31 to 08:05 UTC; commit `0072095` |
| 24-25 Dec | Hypotheses written, then the two-stage model, tuned baselines, graph, ablation and constraint experiments, runs R042 to R122 | Commits `ec061dd` to `362dd6f`; registry, 11:42 to 11:54 UTC |
| 23-25 Dec | Slides, versions 1 and 2; check on 8 concordat cases | File dates |
| 23 Dec | One-page summary; final repository; Bayesian MF, GMF and NeuMF re-run | File dates; commits of this date |

## What changed our direction

| Finding | What we did next |
|---|---|
| NeuMF had the lowest rating error but put the same strategy first for 680 of 696 companies | We judged models by ranking and by how advice is spread, not by error alone |
| A footnote number had been read as revenue in 276 records | We checked filings, corrected 13 and excluded the affected ratings |
| No graph model beat the best baseline; a second LightGCN layer lowered NDCG@3 from 0.926 to 0.916 | We kept graph models out of the product |
| Week 12 compared against SVD and NMF with fixed settings | We tuned both. SVD rose from 0.903 to 0.937 and became the best baseline |
| None of our three hypotheses on the two-stage model was supported | We report it, and use the rule engine in the application |

## Who did what

| Member | Contribution |
|---|---|
| Serva Karabay | **[TO BE FILLED BY THE TEAM]** |
| Dila Ergül | **[TO BE FILLED BY THE TEAM]** |

Commits made by the AI assistant carry the author name "Claude". See [SOURCES_AND_AI_USE.md](SOURCES_AND_AI_USE.md).
