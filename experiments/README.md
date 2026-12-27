# FinRec: two-stage and graph-based recommendation

Course VBA343E, Recommender Systems. Dila Ergül and Serva Karabay.
FinRec ranks three financial strategies (S2 Reduce Debt, S3 Improve Profitability, S4 Improve Asset Efficiency) for Turkish companies from KAP statements.

Read this first: FinRec does not meet the data minimums of the homework (10,296 interactions, 800 firms, 3 items), and we hold no issued copy
and no CP1 constraint. Everything here is an adaptation on our own data. `docs/REQUIREMENTS_AUDIT.md` lists what is done, adapted, blocked and open.

| Folder | Content |
|---|---|
| 03_Code | One file per experiment ID; `finrec/` is the unchanged FinRec V4 package |
| 04_Results | Result tables; `predictions/` holds the scores of every ranked model |
| 05_Run_Registry | `run_registry.csv`, `mlflow.db`, and `mlflow_run_map.csv` (Run ID to MLflow run) |
| 06_Submission | `submission.csv` (3 items for 714 firms), `submission_sub_strategies.csv` (V4 rule output) |
| 07_Report | Report, PDF and DOCX |
| docs | Data card, hypotheses, requirement audit |

## Set up
    pip install -r 03_Code/requirements.txt
    python ../setup_data.py path/to/FinRec_Data_Package.zip       # the data is not in the repository, see ../docs/DATA_ACCESS.md

Run every command from this folder (`experiments/`).

## Run
    ./make_smoke.sh                                    # whole pipeline, reduced settings, about 4 minutes on 4 CPU cores
    python 03_Code/run_homework.py                    # steps added after Week 12, full settings, about 11 minutes
    mlflow ui --backend-store-uri sqlite:///05_Run_Registry/mlflow.db

## Explain one firm
    python 03_Code/explain.py --user C0002                           # FinRec V4 engine, reads FY2025 ratios
    python 03_Code/explain.py --user C0002 --submission              # model and rule behind submission.csv
    python 03_Code/explain.py --user C0002 --submission --cap 0.50   # live change: another cap

## Experiments
| ID | File | Question |
|---|---|---|
| BASE01-06 | BASE0x_*.py | Baselines; BASE05B tunes NMF and SVD |
| EXP01 | EXP01_two_stage.py | Two-stage model on 3 strategies (A) and on 6 or 11 sub-strategies (B) |
| EXP02 | EXP02_ablations.py, EXP02B_main_model_ablations.py | Rule-engine ablations (Week 12); hypotheses H1-H3 |
| EXP03 | EXP03A-F | Graph statistics, P3alpha, RP3beta, LightGCN, flag removal, depth |
| EXP04 | EXP04_forensics.py, EXP04B_flags_and_errors.py | Data defects, flagged IDs, errors by group |
| EXP05 | EXP05_business_rule.py | Proposed constraint: balanced first advice with a solvency guard |
| EXP06 | EXP06_submission.py | Recommendation files and format check |
| EXP07 | EXP07_tuning.py | Rule, kNN and FM tuning (Week 12) |

R001-R041 are the Week 12 runs, copied unchanged and imported into MLflow. Later runs were logged while they ran.
Scores from different information sets are never compared: history-only models read ratings up to FY2023, the V4 engine reads the ratios of the scored year.
