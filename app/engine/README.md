# FinRec: Explainable Financial Strategy Recommender (v2.0)

Ranks three financial improvement strategies (S2 Reduce Debt, S3 Improve Profitability, S4 Improve Asset
Efficiency) for companies in Türkiye, for both existing dataset companies and completely new ones.

Outputs are **relative vulnerability indicators and analytical suggestions**. They are not credit ratings,
bankruptcy probabilities or investment advice, and no financial benefit has been validated.

## Run

```bash
pip install -r requirements.txt
python example_usage.py        # two quick recommendations
python run_pipeline.py         # rebuild all artifacts and outputs (about 15 s, CPU only)
python run_verification.py     # verification cases and 11 checks
python -m pytest -q tests      # 13 tests
```

## Use from Python

```python
from finrec import recommend_existing_company, recommend_new_company

recommend_existing_company("C0002", 2025)
recommend_new_company({
    "company_name": "My Company",
    "short_term_liabilities": 300, "long_term_liabilities": 200, "equity": 250,
    "revenue": 900, "net_profit": 20, "total_assets": 750})        # any single currency unit
recommend_new_company({"debt_to_equity": 0.9, "net_profit_margin": 0.02, "roa": 0.01})   # decimals
```

Optional new-company fields: `entity_type` (corporate, bank, finance, insurance, spv), `fiscal_year`,
`interest_bearing_debt` (reported separately, never mixed into D/E) and `previous_year` (same amount fields,
enables trend logic). Both functions return a JSON-serialisable dictionary, ready for Streamlit or an API.
`FinRecEngine.load().find_company("AKBANK")` looks up a company ID.

Requesting the year after a company's last statement returns a provisional **history-only outlook**.

## The four scores

| Score | Range | Meaning |
|---|---|---|
| Vulnerability score | 0-100 | Percentile of adverse position against the frozen 2020-2023 reference |
| Suitability rating | 1-5 | Monotone transform of the vulnerability score |
| Model-predicted suitability | 1-5 | Feature-kNN estimate of the original rating; cross-check and fallback |
| Priority score and level | 0-110 | Vulnerability plus at most 10 documented adjustment points, then caps |

## Layout

| Path | Content |
|---|---|
| `finrec/` | `config`, `data_preprocessing`, `financial_scoring`, `risk_assessment`, `strategy_catalog`, `models`, `recommendation_engine`, `explain`, `evaluation`, `experiments` |
| `data/raw/` | Unmodified copies of the original CSV and workbook |
| `data/processed/company_year_profiles.csv` | Corrected profiles with original values and flags side by side |
| `artifacts/` | Reference population, kNN training profiles, engine settings (plain JSON/CSV) |
| `outputs/recommendations_2025.csv` / `.json` | Ranked 2025 recommendations with reasons and actions |
| `outputs/company_vulnerability_scores.csv` | Scores for all 3,612 company-years, v1 and v2 |
| `outputs/similar_companies_2025.csv` | Five closest training companies per company |
| `outputs/05_model_comparison.csv`, `06_cold_start_evaluation.csv` | Main evaluation tables |
| `outputs/strategy_catalog.json` | Decision rules, actions and limitations per strategy |
| `outputs/verification/` | Explained cases (read `verification_cases.md` first) |
| `docs/` | `AUDIT.md`, `METHODOLOGY.md`, `CHECKLIST.md` |
