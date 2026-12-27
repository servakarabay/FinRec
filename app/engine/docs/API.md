# Backend Guide for the Web Application

Two ways to integrate. Both return the same JSON.

- **Python:** `from finrec import FinRecAdvisor; a = FinRecAdvisor()`. Loads in under a second; keep one instance.
- **HTTP:** `pip install -r requirements-api.txt`, then `uvicorn api:app --port 8000`. Interactive documentation is at `/docs`.

| Screen | HTTP | Python |
|---|---|---|
| Form options, definitions, labels | `GET /metadata` | `metadata()` |
| Company search (Turkish or plain letters) | `GET /companies?q=arena&sector=&year=` | `search_companies("arena")` |
| Existing company | `GET /companies/{id}/analysis?fiscal_year=2025` | `analyze_company(id, 2025)` |
| Multi-year chart | `GET /companies/{id}/history` | `history(id)` |
| New company | `POST /analysis` | `analyze_new_company(data)` |
| Own what-if | `POST /simulate` | `simulate(levers, company_id=... or financial_data=...)` |
| Six ready scenarios | `POST /scenarios` | `compare_scenarios(...)` |
| Trade-off chart | `POST /optimize` | `optimize(...)` |

`POST /simulate`, `/scenarios` and `/optimize` take `company_id` (and optional `fiscal_year`) **or** `company` with entered data.
Example requests and full responses are in `outputs/api_examples/`.

## New-company input

Any single currency unit; expenses are positive; ratios are decimals (0.05 = 5%).

- *Core:* `short_term_liabilities`, `long_term_liabilities`, `equity`, `revenue`, `net_profit`, `total_assets`.
- *Or ratios:* `debt_to_equity`, `net_profit_margin`, `roa` (scores work; amounts, simulation and trade-offs do not).
- *Recommended:* `sector_group` (values in `/metadata`), `fiscal_year`, `previous_year` (same fields).
- *Unlocks liquidity:* `current_assets`, `cash`, `inventories`, `operating_cash_flow`.
- *Unlocks all sub-strategies:* `trade_receivables`, `inventories`, `trade_payables`, `cost_of_sales`, `short_term_borrowings`,
  `long_term_borrowings`, `operating_profit`, `finance_expense`.

## Main response fields

| Field | Use |
|---|---|
| `headline`, `recommendations[]` | Ranked strategies with priority, urgency, suitability, reasons, gap and actions |
| `vulnerability` | Leverage, profitability, asset return and composite, each with score and level |
| `sub_strategies.items[]` | Status, relevance, signals, conditions, amount, alternatives, missing fields |
| `peer_comparison`, `closest_sector_peers`, `similar_companies` | Same-year sector context; training profiles used by kNN |
| `trends`, `liquidity`, `data_reliability`, `data_quality_warnings` | Context and caveats |
| `definitions`, `disclaimer`, `bankruptcy_probability` | Show these texts next to the scores |

## Rules for the interface

- `null` means not available. Never show it as 0 or Low.
- Label everything with `hypothetical: true` as a calculation, not a forecast.
- Never label a score as risk of bankruptcy, and never present agreement with the ratings as proof of benefit.
- Existing-company amounts are thousand TL; new-company amounts keep the user's unit.
- A financial institution or sukuk vehicle has no sub-strategies, simulation or trade-off (HTTP 422 with a readable `detail`).
- Unknown companies return 404; invalid input returns 422.
- `api.py` has no login, rate limit or CORS rule. Add them before public hosting.
