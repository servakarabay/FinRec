
# FinRec — Financial Strategy Recommendation System

**Course:** VBA343E — Recommender Systems  
**Project Team:** Serva Karabay & Dila Ergül

## Project Overview

FinRec is an explainable financial recommendation and decision-support system developed for Turkish companies using financial statements obtained from the Public Disclosure Platform (KAP).

The system evaluates a company's financial vulnerability and identifies which financial strategies should be prioritized:

- **S2 — Reduce Debt**
- **S3 — Improve Profitability**
- **S4 — Improve Asset Efficiency**

FinRec extends these three main strategies into 11 technical sub-strategies, providing company-specific recommendations supported by financial indicators and sector comparisons.

![Health and Recommendations screen of the web application](docs/web_app.png)

## Key Features

- Financial vulnerability assessment
- Personalized strategy ranking
- Eleven technical sub-strategies
- Explainable financial recommendations
- Sector and peer benchmarking
- Cold-start support for new companies
- What-if scenario simulation
- Multi-objective financial optimization
- Interactive web application

## Run the Demo

Python 3.10 or newer is required.

The data is provided separately in `FinRec_Data_Package.zip`. See [Data Access](docs/DATA_ACCESS.md) for details.

```bash
python setup_data.py path/to/FinRec_Data_Package.zip
python -m pip install -r app/requirements.txt
python app/run.py
```

Open `http://localhost:8000` in your browser.

After installing the dataset, Windows users can also double-click `app/start_windows.bat`.

**Existing company:** Open Company Explorer, search for Arena Bilgisayar, select a fiscal year, and explore Health & Recommendations.

**New company:** Open New Company Analysis and enter financial figures. The system generates recommendations without requiring model retraining.

## Repository Structure

| Folder | Content |
|---|---|
| [`app/`](app/README.md) | Web application and FinRec Engine V4 |
| [`experiments/`](experiments/README.md) | Baselines, two-stage recommendation, graph models, ablations, tuning and evaluation |
| [`coursework/`](coursework/README.md) | Previous coursework: similarity, KNN, SVD, NMF, MF, FM, Bayesian MF, GMF and NeuMF |
| [`docs/`](docs) | Data access, development history, sources and AI disclosure |

## Dataset and Evaluation

| Property | Description |
|---|---|
| Data source | Public Disclosure Platform (KAP) |
| Period | 2020–2025 |
| Companies in the original rating dataset | 800 |
| Original ratings | 10,296 |
| Main strategies | 3 |
| Technical sub-strategies | 11 |
| Training period | 2020–2023 |
| Validation period | 2024 |
| Test period | 2025 |

The ratings are synthetic and generated from three financial indicators:

- Debt-to-equity ratio
- Net profit margin
- Return on assets (ROA)

Invalid ratings identified during the data quality audit are excluded from the final experiments.

Five temporal split and leakage checks were completed successfully (R002).

## Recommendation Models

Throughout the project, we investigated multiple recommendation approaches:

- Similarity-based recommendation
- Collaborative filtering
- Matrix Factorization (MF)
- Factorization Machines (FM)
- Bayesian Matrix Factorization (BMF)
- Neural Collaborative Filtering (NCF)
- Random Walk and DeepWalk
- P3α, RP3β and LightGCN
- Two-Tower Retrieval and NeuMF Re-ranking

## Experimental Results

### Three-Strategy Catalog

History-only evaluation on 602 companies in 2025.

| Model | Recall@1 | NDCG@3 | Run IDs |
|---|---:|---:|---|
| MostPopular | 0.271 | 0.882 | R003 |
| LightGCN, 1 layer | 0.501 | 0.926 | R029–R031 |
| NMF, tuned | 0.503 | 0.934 | R045–R047 |
| SVD, tuned | 0.514 | 0.937 | R048–R050 |
| Two-Tower Retriever | 0.540 | 0.942 | R052–R054 |
| Two-Tower + NeuMF | 0.541 | 0.941 | R055–R057 |

The two-stage model achieves competitive results but does not significantly outperform the strongest baseline, tuned SVD (p = 0.26, R111).

### Expanded Catalog — 11 Technical Sub-Strategies

Separate evaluation on 459 companies in 2025.

| Model | NDCG@3 |
|---|---:|
| RP3β — Best Baseline | 0.487 |
| Two-Tower Retriever | 0.520 |
| Two-Tower + NeuMF | 0.542 |

The two-stage model achieves an approximately 11.3% relative improvement over the best evaluated baseline in this experiment.

The improvement is statistically significant, but the targets remain rule-generated. Results should not be directly compared with the three-strategy experiment.

## Final Recommendation Engine

FinRec Engine V4 uses a transparent, rule-based financial scoring and recommendation approach.

The final engine achieves an NDCG@3 of 0.969 (R010) in the current-feature evaluation setting.

This approach was selected because it provides:

- Explainable financial recommendations
- Sensitivity to the company's current financial condition
- Support for previously unseen companies
- Integration with sector benchmarking and financial simulations

The final engine uses current financial ratios that also define the synthetic ratings. Its performance should not be directly compared with the history-only recommendation models.

## Group Contributions

### Serva Karabay

- Bayesian Matrix Factorization
- Neural network-based recommendation models
- Graph-based recommendation
- Web application development
- Final presentation preparation

### Dila Ergül

- Similarity-based recommendation and scoring
- Matrix Factorization
- Factorization Machines
- Graph-based recommendation
- Web application development
- Final presentation preparation

## Limitations

- The original ratings are rule-generated rather than observed user preferences.
- Agreement with synthetic ratings does not establish actual financial improvement.
- The original three-strategy catalog limits the complexity of recommendation experiments.
- Detailed financial statement coverage varies across years and companies.
- What-if scenarios represent hypothetical financial calculations rather than forecasts.

FinRec is a financial decision-support system, not a bankruptcy prediction or investment advisory system.

## AI Assistance

OpenAI ChatGPT and Anthropic Claude were used throughout the project for code generation, debugging, financial strategy development, methodological exploration, data analysis, web application development, documentation and presentation preparation.

Further details are available in [Sources and AI Use](docs/SOURCES_AND_AI_USE.md).

## Testing

```bash
python -m pip install pytest httpx openpyxl

cd app
python -m pytest -q webapp/tests

cd engine
python -m pytest -q tests

cd ../../experiments
python -m pip install -r 03_Code/requirements.txt
./make_smoke.sh
```

## Documentation

- [Development History](docs/DEVELOPMENT_HISTORY.md)
- [Data Access](docs/DATA_ACCESS.md)
- [Sources and AI Use](docs/SOURCES_AND_AI_USE.md)
- [Experiment Documentation](experiments/README.md)
- [Web Application Documentation](app/README.md)
