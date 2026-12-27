# FinRec: Explainable Financial Strategy Recommender (v4.0)

Ranks three financial improvement strategies (S2 Reduce Debt, S3 Improve Profitability, S4 Improve Asset
Efficiency) for companies in Türkiye, for both existing dataset companies and completely new ones.

Outputs are **relative vulnerability indicators and analytical suggestions**. They are not credit ratings,
bankruptcy probabilities or investment advice, and no financial benefit has been validated.

Version 4 keeps the ranking of v2/v3 unchanged and adds statement lines collected from KAP filings, official sectors, renamed-company links,
explicit what-if assumptions and an extended API. It is the backend for the web application.

## Run

```bash
pip install -r requirements.txt
python example_usage.py            # quick recommendations and one what-if
python run_verification.py         # 11 checks
python -m pytest -q tests          # 41 tests (the HTTP tests need requirements-api.txt)

# Rebuild everything, in this order
python run_pipeline.py             # scores, models, artifacts (about 15 s)
python run_benchmarks.py           # HW3 and graph models (about 40 s, needs requirements-benchmarks.txt)
python run_company_reports.py      # full analysis of all 2025 companies (about 40 s)
python run_coverage.py             # v3 against v4: coverage, status changes, ranking check
python run_verification_v3.py      # worked cases and API examples
python run_charts.py               # charts (needs matplotlib)
python run_results_v4.py           # example recommendations, feature check, results workbook (about 1 min)
```

## Use

```python
from finrec import FinRecAdvisor
a = FinRecAdvisor()
a.search_companies("arena")
a.analyze_company("C0063", 2024)
a.analyze_new_company({"company_name": "My Company", "sector_group": "Wholesale and retail trade",
    "short_term_liabilities": 300, "long_term_liabilities": 200, "equity": 250,
    "revenue": 900, "net_profit": 20, "total_assets": 750})
a.simulate({"equity_injection": 1_000_000}, company_id="C0063", fiscal_year=2024)
a.optimize(company_id="C0063", fiscal_year=2024)
```

HTTP: `pip install -r requirements-api.txt && uvicorn api:app`. See `docs/API.md` for fields and interface rules.
Start the server for a web app on another origin with `FINREC_CORS_ORIGINS=http://localhost:3000`.
The v2 functions `recommend_existing_company` and `recommend_new_company` still work.

## The four scores

| Score | Range | Meaning |
|---|---|---|
| Vulnerability score | 0-100 | Percentile of adverse position against the frozen 2020-2023 reference |
| Suitability rating | 1-5 | Monotone transform of the vulnerability score |
| Model-predicted suitability | 1-5 | Feature-kNN estimate of the original rating; cross-check and fallback |
| Priority score and level | 0-110 | Vulnerability plus at most 10 documented adjustment points, then caps |

Bankruptcy probability is **not** estimated: there are no verified labels.

## Layout

| Path | Content |
|---|---|
| `finrec/advisor.py` | Entry point for applications |
| `finrec/recommendation_engine.py`, `financial_scoring.py`, `risk_assessment.py` | Ranking engine and scores |
| `finrec/substrategies.py`, `peers.py`, `liquidity.py`, `simulation.py`, `optimization.py` | Layers that never change the ranking |
| `finrec/benchmarks.py`, `experiments.py`, `models.py`, `evaluation.py` | Model comparison |
| `api.py` | Optional HTTP layer |
| `data/raw/` | Unmodified original files |
| `data/external/` | `kap_line_items.csv` (collected lines), sectors, renamed companies, liability split, each with its source |
| `data/previous_results/engine_v3/` | Frozen v3 results used for the before/after comparison |
| `data/processed/company_year_profiles.csv` | Original and corrected values side by side |
| `outputs/16_all_models_common_protocol.csv`, `17_base_model_vs_final_engine.csv` | Main evaluation tables |
| `outputs/FinRec_V4_Results.xlsx` | Start here: coverage, model results, example companies, all recommendations |
| `outputs/21_coverage_before_after.csv` | Data coverage v3 against v4 |
| `outputs/recommendations_2025.csv`, `sub_strategies_2025.csv` | 2025 results; `full_analysis_2025.json` has everything |
| `outputs/*_hypothetical.csv` | Scenario and trade-off calculations, not outcomes |
| `outputs/verification/` | Worked cases: start with `v4_example_recommendations.md` |
| `outputs/charts/`, `outputs/api_examples/` | Charts and sample JSON |
| `docs/` | `API.md`, `DATA_V4.md`, `METHODOLOGY.md`, `AUDIT.md`, `CHECKLIST.md` |

`tools/collect_kap_line_items.py` and `tools/collect_kap_members.py` collect more data from KAP; read `docs/DATA_V4.md` first.
`tools/build_external_data.py` documents how the v3 tables were assembled; its inputs are not needed again.
