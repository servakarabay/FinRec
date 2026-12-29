# FinRec: Financial Intelligence & Strategy Recommendations

Web application on top of FinRec Engine v4.0. The engine is included unchanged in `engine/`; every score, ratio and scenario on screen is its output.

## Start

Python 3.10 or newer is required. Node.js is not: the interface is already built.

- **Windows:** double-click `start_windows.bat`
- **macOS / Linux:** run `./start_mac_linux.command`
- **By hand:** `python -m pip install -r requirements.txt`, then `python run.py`

The browser opens http://localhost:8000. The first start needs internet to install four Python packages; after that the application works offline (KAP links excepted).
If the port is taken: `python run.py --port 8010`.

## Screens

| Screen | Content |
|---|---|
| Overview | Dataset statistics, sector coverage, vulnerability distribution, most recommended strategies, data coverage |
| Company Explorer | Search and filters over 470 to 715 companies per year, 2020-2025 |
| Knowledge Graph | Interactive map of companies, sectors, ratios, warning signals, strategies and sub-strategies. Double-click a node to expand it |
| Financial Profile | History against the sector, statement lines, KAP notification links |
| New Company Analysis | Own figures or ratios, optional detail, previous year, currency and unit, live result |
| Health & Recommendations | Vulnerability, three ranked strategies, eleven sub-strategies with evidence, scenarios, data reliability |
| Peer Benchmarking | Sector medians and gaps, sector map, closest sector peers, financially similar companies |
| What-if Simulator | Before and after for repayment, equity, asset sales, margin, revenue, financing cost, working capital |
| Financial Optimization | Pareto frontier under your constraints, three suggested plans, scenario comparison |

## Reading the Knowledge Graph

Every node and arrow is a stored or live engine result for the selected year; the page adds no scores of its own.

| Arrow | Meaning |
|---|---|
| `OPERATES_IN` | Sector of the company |
| `SIMILAR_TO` | One of the five closest companies in the same sector and year |
| `WEAK_IN` | The ratio is in the Moderate band, or High (thick arrow) |
| `PRIORITY_1` to `PRIORITY_3` | Rank of the main strategy for the company |
| `RECOMMENDED`, `CONDITIONAL`, `CONSIDER` | Status of the sub-strategy for the company |
| `SUPPORTS` | A warning signal the company meets, and the sub-strategy it points to. Shown for Recommended and Conditional |
| `PART_OF`, `TARGETS` | Sub-strategy of a strategy, and the ratio the strategy addresses |

## Limits to state when presenting

- Scores are relative to 2020-2023 reference companies. They are not credit ratings or bankruptcy probabilities.
- Sub-strategy rules have not been measured for accuracy, because no labelled outcomes exist.
- What-if and optimization results are one-year arithmetic, not forecasts. They cover non-financial companies only.
- Statement line items exist mainly for 2024 and 2025. Missing values are shown as missing, never as zero.
- "Debt repayment" has no lever of its own in the engine: a repayment is entered through its source of funds (equity, asset sale, working capital, conversion).
- A plan opened in the simulator uses a tax rate of 0, because the engine defines the plan's margin as an after-tax target.
- Keep the server local. KAP does not allow its figures to be republished without MKK's written permission (`engine/docs/DATA_V4.md`), and there is no login.

## Structure

| Path | Content |
|---|---|
| `run.py` | Starts the server |
| `webapp/server.py` | Serves the interface, mounts `engine/api.py` at `/api/engine`, adds list and overview routes |
| `webapp/build_index.py` | Runs the engine for all 3,612 company-years for lists and the overview (about 25 s). Only needed if engine data changes |
| `webapp/static/` | Built interface |
| `webapp/tests/` | Checks that the web layer equals the engine: `pip install pytest httpx`, then `python -m pytest webapp/tests -q` |
| `frontend/` | Source (React, TypeScript, ECharts). Rebuild with `npm install && npm run build` |
| `engine/` | FinRec Engine v4.0; `webapp/engine_v4.sha256` lets the tests prove it is unmodified |

Figures you enter and scenarios you save stay in your browser's local storage; the server does not store them.
