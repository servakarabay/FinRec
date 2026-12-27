# Requirement audit

Status: **Done** (on FinRec data) · **Adapted** (done in a form that differs from the instructions) · **Blocked** (needs something from the instructor) · **Open** (needs a decision or action by the team)

## Data
| Requirement | Status | Evidence or gap |
|---|---|---|
| 20,000 interactions, 1,000 users, 500 items | Blocked | FinRec has 10,296, 800 and 3. See `docs/DATA_CARD.md`. The instructor must accept the FinRec adaptation or name another dataset. |
| One-page data card | Done | `docs/DATA_CARD.md` |
| Use only the issued copy | Blocked | No issued copy is in the project files. |

## Tasks
| Task | Requirement | Status | Evidence or gap |
|---|---|---|---|
| 1 | Time split and leakage check | Done | DATA02 (5 of 5 checks) |
| 1 | Full-catalog ranking, Recall, NDCG, MRR at 10 | Adapted | Full catalog, but K = 3. With three items a metric at 10 has no meaning. |
| 1 | Coverage and diversity | Adapted | Coverage at rank 1 and entropy of the first advice (EVAL04). List diversity is reported on the expanded catalog (EXP01B). |
| 1 | Tuned MostPopular, RecentPopular, ItemKNN, EASE^R, matrix factorization | Done | BASE01-04; NMF and SVD tuned in BASE05B (Week 12 used fixed HW3 settings) |
| 1 | Bootstrap intervals and paired tests | Done | EVAL04 |
| 2 | NeuMF, SASRec, two-tower or SR-GNN as a two-stage system | Done | EXP01: two-tower retriever, NeuMF re-ranker |
| 2 | 200 candidates to 10 | Blocked | Needs a catalog of at least 200 items. EXP01A keeps 3 or 2 of 3; EXP01B keeps 4 of 6 and 6 of 11. |
| 2 | Three hypotheses registered at CP1 | Adapted | Written before the model was built (first commits of this repository), but not registered at CP1 |
| 2 | One ablation per hypothesis, 3 seeds, cost | Done | EXP02B; cost in EXP01A |
| 2 | Beat the best baseline or explain why not | Done | Not beaten significantly; explained in the report |
| 3 | Degrees, components, k-cores, communities | Done | EXP03A |
| 3 | P3alpha or RP3beta, and LightGCN, tuned | Done | EXP03B, EXP03C |
| 3 | When more layers hurt | Done | EXP03C, EXP03F |
| 3 | Which users gain from graph models | Done | EXP04B |
| 3 | Change without the flagged users | Done | EXP03E, with natural FinRec flags |
| 4 | Find the deliberate modifications | Blocked | They exist only in the issued copy |
| 4 | Evidence and affected IDs | Adapted | Natural defects of FinRec: `EXP04B_flagged_ids.csv` |
| 4 | Errors by user and item group | Done | EXP04B |
| 4 | explain.py --user ID | Done | `03_Code/explain.py`, engine view and `--submission` view |
| 5 | Assigned business constraint | Blocked | No CP1 constraint is in the project files. EXP05 uses a proposed one and says so. |
| 5 | Accuracy against constraint at 8 or more settings, choice justified | Done | EXP05, ten settings per year |
| 6 | Top 10 for every user, scored on hidden data | Blocked | Needs the issued IDs. `06_Submission/submission.csv` ranks the three real items for all 714 firms. |
| 7 | Defense | Open | `explain.py --submission --cap` supports the live change |

## Deliverables
| Deliverable | Status | Evidence or gap |
|---|---|---|
| Private Git repository with history | Done | History from 23 December 2026, continued in the project repository |
| W&B or MLflow, every number cites a run ID | Done | `05_Run_Registry/mlflow.db`, `mlflow_run_map.csv`, `run_registry.csv` |
| make_smoke.sh under 10 minutes on CPU | Done | See README |
| Report within the page limit | Done | `07_Report/`, two columns, at most 5 pages |
| submission.csv | Adapted | See task 6 |
| CP0 to CP3 | Open | The project files hold no record of what was handed in. Each missed checkpoint costs 5 points. |

## Archived coursework models
FM, NeuMF hybrid, GMF and Bayesian MF are marked `archived` in the registry: their saved predictions were scored, and they are not in the comparison table.

*Correction, 27 December 2026.* The first version of this file and the report call these models not reproducible. Their code is in the HW4 and HW5
packages and is now in `../coursework/`. Bayesian MF, GMF and NeuMF were re-run on that date and gave the reported errors again; see `../coursework/README.md`.
The registry named `neural_network.py` as the source of GMF and NeuMF. The right file is `FinRec_NCF_Adapted.ipynb`.
