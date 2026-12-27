# FinRec: financial strategy recommendations for Turkish companies

Course project, VBA343E Recommender Systems. Serva Karabay and Dila Ergül.

FinRec reads a company's annual statement and ranks what to fix first: **reduce debt (S2)**, **improve profitability (S3)** or **improve asset efficiency (S4)**.
It explains each rank, suggests from 11 technical sub-strategies, compares the company with its sector, and works for companies it has never seen.

![Model comparison from the engine benchmarks](app/engine/outputs/charts/01_model_comparison.png)

## Run the demo

Python 3.10 or newer (tested on 3.13). The data is not in this repository; it comes as `FinRec_Data_Package.zip` (see [docs/DATA_ACCESS.md](docs/DATA_ACCESS.md)).

```bash
python setup_data.py path/to/FinRec_Data_Package.zip   # once
python -m pip install -r app/requirements.txt
python app/run.py                                      # opens http://localhost:8000
```

After `setup_data.py`, Windows users can instead double-click `app/start_windows.bat`.

**Try an existing company:** Company Explorer, search for Arena Bilgisayar, fiscal year 2024, then Health & Recommendations.
**Try a new company:** New Company Analysis, enter your own figures. Nothing is retrained.

## Repository

| Folder | Content |
|---|---|
| [`app/`](app/README.md) | Web application (React, FastAPI) and the final engine, `app/engine/` |
| [`experiments/`](experiments/README.md) | Baselines, two-stage model, graph models, ablations, tuning, run registry (R001 to R122), report |
| [`coursework/`](coursework/README.md) | Earlier homework: KNN, SVD, NMF, MF, FM, Bayesian MF, GMF, NeuMF |
| [`docs/`](docs) | [Data access](docs/DATA_ACCESS.md), [development history](docs/DEVELOPMENT_HISTORY.md), [sources and AI use](docs/SOURCES_AND_AI_USE.md) |

## Data and evaluation

800 companies, 3 strategies and 10,296 ratings from KAP statements, 2020 to 2025. The ratings are **synthetic**: we computed them from debt/equity, net margin and return on assets.
Training uses 2020-2023, settings are chosen on 2024, and 2025 is the test year. Five split and leakage checks pass (run R002).

Models that see only past ratings, 602 companies, test year 2025:

| Model | Recall@1 | NDCG@3 | Runs |
|---|---|---|---|
| Most popular | 0.271 | 0.882 | R003 |
| LightGCN, 1 layer | 0.501 | 0.926 | R029-R031 |
| NMF, tuned | 0.503 | 0.934 | R045-R047 |
| SVD, tuned (best baseline) | 0.514 | 0.937 | R048-R050 |
| Two-tower + NeuMF | 0.541 | 0.941 | R055-R057 |

The lead of the two-stage model over SVD is not significant (p = 0.26, R111). Full table: `experiments/04_Results/EVAL04_final_comparison.csv`.

The engine in the web app is a transparent rule and scores 0.969 (R010). **Do not compare it with the table above:** it reads the 2025 ratios that also define the 2025 ratings.
We use it in the product because it follows the current statement, explains itself and needs no history.

## What the results do not show

Agreement with synthetic ratings is not proof that a strategy improves a company. FinRec does not predict bankruptcy and is not investment advice.
With three items, Recall@3 is always 1 and a metric at 10 has no meaning, so we report Recall@1 and NDCG@3.

## Tests

```bash
python -m pip install pytest httpx openpyxl
python -m pytest -q app/webapp/tests
cd app/engine && python -m pytest -q tests
cd ../../experiments && pip install -r 03_Code/requirements.txt && ./make_smoke.sh    # whole experiment pipeline, about 4 minutes
```
