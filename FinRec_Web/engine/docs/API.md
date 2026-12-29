# Backend Guide for the Web Application (engine v4.0)

Two ways to integrate. Both return the same JSON.

- **Python:** `from finrec import FinRecAdvisor; a = FinRecAdvisor()`. Loads in about a second; keep one instance.
- **HTTP:** `pip install -r requirements-api.txt`, then `uvicorn api:app --port 8000`. Interactive documentation is at `/docs`.
  Set `FINREC_CORS_ORIGINS=http://localhost:3000` (comma-separated) when the web app runs on another origin.

| Screen | HTTP | Python |
|---|---|---|
| Form options, definitions, labels, assumptions | `GET /metadata` | `metadata()` |
| Data coverage page (**new**) | `GET /coverage` | `coverage()` |
| Company search (Turkish or plain letters) | `GET /companies?q=arena&sector=&year=` | `search_companies("arena")` |
| Existing company | `GET /companies/{id}/analysis?fiscal_year=2025` | `analyze_company(id, 2025)` |
| Multi-year chart | `GET /companies/{id}/history?include_other_names=true` | `history(id, include_other_names=True)` |
| New company | `POST /analysis` | `analyze_new_company(data)` |
| Own what-if | `POST /simulate` | `simulate(levers, company_id=... or financial_data=...)` |
| Six ready scenarios | `POST /scenarios` | `compare_scenarios(...)` |
| Trade-off chart | `POST /optimize` | `optimize(...)` |

`POST /simulate`, `/scenarios` and `/optimize` take `company_id` (and optional `fiscal_year`) **or** `company` with entered data.
Example requests and full responses are in `outputs/api_examples/`.

## What changed since v3

Nothing was removed or renamed. A v3 client keeps working.

| Where | New |
|---|---|
| Analysis | `statement_lines`, `financing`, `other_names`; more rows in `peer_comparison.indicators` |
| Sub-strategies | status `Not applicable` with `not_applicable_reason`; peer and prior-year signals for receivables, inventory and cash cycle |
| Input | optional `interest_expense` |
| Simulation | levers options `interest_rate`, `asset_sale_gain_pct`; response fields `standing_assumptions`, `cash_effects` |
| Trade-off | `repayment_exceeds_borrowings` in every plan |
| Search | `statement_line_years` |
| `sector_source` | new values, see below |

## New-company input

Any single currency unit; expenses are positive; ratios are decimals (0.05 = 5%).

- *Core:* `short_term_liabilities`, `long_term_liabilities`, `equity`, `revenue`, `net_profit`, `total_assets`.
- *Or ratios:* `debt_to_equity`, `net_profit_margin`, `roa` (scores work; amounts, simulation and trade-offs do not).
- *Recommended:* `sector_group` (values in `/metadata`), `fiscal_year`, `previous_year` (same fields).
- *Unlocks liquidity:* `current_assets`, `cash`, `inventories`, `operating_cash_flow`.
- *Unlocks all sub-strategies:* `trade_receivables`, `inventories`, `trade_payables`, `cost_of_sales`, `short_term_borrowings` (include the current portion of
  long-term loans), `long_term_borrowings`, `operating_profit`, `finance_expense`.
- *Optional:* `interest_expense`, the interest part of finance expense. Label the two fields clearly: **finance expense is not interest.**

## Main response fields

| Field | Use |
|---|---|
| `headline`, `recommendations[]` | Ranked strategies with priority, urgency, suitability, reasons, gap and actions |
| `vulnerability` | Leverage, profitability, asset return and composite, each with score and level |
| `sub_strategies.items[]` | `status`, `relevance`, `signals[]`, `feasibility_conditions[]`, `quantified_gap`, `alternatives`, `missing_fields`, `needs_outside_kap` |
| `liquidity` | `status` (`assessed`, `insufficient_data`, `not_applicable`), `level` = liquidity **vulnerability** (High is weak), `ratios` |
| `statement_lines` | Used lines, `source`, `source_url` of the filing, `missing`, `filing_flags` |
| `financing` | Borrowings, finance expense, interest expense, both cover ratios, rough interest rate; `note` must be shown |
| `other_names` | Records of the same company under another legal name |
| `peer_comparison`, `closest_sector_peers`, `similar_companies` | Same-year sector context; training profiles used by kNN |
| `trends`, `data_reliability`, `data_quality_warnings` | Context and caveats |
| `definitions`, `disclaimer`, `bankruptcy_probability` | Show these texts next to the scores |

`statement_lines.source`: `kap_filing_collected`, `kap_next_filing_comparatives` (FY2024 from the FY2025 filing), `kap_filing_hand_verified`, `user_input` or `null`.

`sector_source`: `kap_official`, `kap_official_via_member_id`, `kap_business_description`, `inferred_from_company_name` (**mark as estimated**), `statement_type`,
`company_name_rule`, `user_input`, `unknown`.

## Simulation

```json
{"company_id": "C0063", "fiscal_year": 2024,
 "levers": {"equity_injection": 1000000, "cost_reduction": 300000, "interest_rate": 0.35}}
```

- Show `standing_assumptions[]` (`topic`, `assumption`, `set_by_user`) beside every result, and `assumptions[]` for what happened in this run.
- `cash_effects`: `new_equity_received`, `asset_sale_proceeds`, `working_capital_released`, `liabilities_repaid`, `of_which_borrowings` (`null` when unknown),
  `liabilities_converted_without_cash`, `tax_on_extra_result`, `after_tax_profit_kept_as_cash`.
- Without `interest_rate` no interest saving is counted. Ask the user for the rate of their own loans; do not fill it from finance expense.
- Percent levers: `revenue_growth_pct` and `asset_sale_gain_pct` are percent; `tax_rate`, `interest_rate` and `incremental_margin` are decimals.

## Rules for the interface

- `null` means not available. Never show it as 0 or Low.
- Label everything with `hypothetical: true` as a calculation, not a forecast.
- Never label a score as risk of bankruptcy, and never present agreement with the ratings as proof of benefit.
- Say that sub-strategies follow rules whose accuracy has not been measured.
- Existing-company amounts are thousand TL; new-company amounts keep the user's unit.
- A financial institution or sukuk vehicle has no sub-strategies, simulation or trade-off (HTTP 422 with a readable `detail`).
- Unknown companies return 404; invalid input returns 422.
- `api.py` has no login or rate limit. Add them before public hosting, and read *Rights* in `DATA_V4.md` before showing KAP figures publicly.
