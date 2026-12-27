"""Worked examples of the full advisor, same cases as in v3. Writes outputs/verification/v3_cases.md and API examples."""
import json

from finrec import FinRecAdvisor
from finrec import config as C

OUT, API = C.OUTPUTS / "verification", C.OUTPUTS / "api_examples"
API.mkdir(parents=True, exist_ok=True)
a = FinRecAdvisor()
NEW = {"company_name": "Hypothetical Retail Co. (invented figures)", "sector_group": "Wholesale and retail trade", "fiscal_year": 2025,
       "short_term_liabilities": 420_000, "long_term_liabilities": 180_000, "equity": 250_000, "revenue": 700_000, "net_profit": -35_000,
       "total_assets": 850_000, "current_assets": 380_000, "cash": 30_000, "trade_receivables": 190_000, "inventories": 150_000,
       "trade_payables": 120_000, "short_term_borrowings": 240_000, "long_term_borrowings": 140_000, "cost_of_sales": 560_000,
       "operating_profit": 45_000, "finance_expense": 90_000, "interest_expense": 70_000, "operating_cash_flow": -20_000,
       "previous_year": {"short_term_liabilities": 300_000, "long_term_liabilities": 170_000, "equity": 290_000, "revenue": 690_000,
                         "net_profit": 12_000, "total_assets": 760_000, "trade_receivables": 150_000, "inventories": 140_000,
                         "trade_payables": 125_000, "cost_of_sales": 545_000}}
cases = [("Arena Bilgisayar 2024 (statement lines from the KAP filing)", {"company_id": "C0063", "fiscal_year": 2024}),
         ("Tiryaki Agro 2025 (statement lines from the KAP filing)", {"company_id": "C0684", "fiscal_year": 2025}),
         ("Arena Bilgisayar 2025 (v3 could not assess liquidity here; v4 can)", {"company_id": "C0063", "fiscal_year": 2025}),
         ("New company with full statement lines (hypothetical)", {"financial_data": NEW})]
f3 = lambda x: "n/a" if x is None else f"{x:,.3f}"
pc = lambda x: "n/a" if x is None else f"{x:.1%}"
md = ["# Full advisor: worked cases", "", "Amounts are thousand TL. Scenario and trade-off results are hypothetical arithmetic, not outcomes.", ""]
for title, t in cases:
    r = a.analyze_company(**t) if "company_id" in t else a.analyze_new_company(t["financial_data"])
    v, l, s = r["vulnerability"], r["liquidity"], r["sub_strategies"]
    md += [f"## {title}", "", f"**{r['headline']}**", "",
           "- Vulnerability: " + ", ".join(f"{k.replace('_', ' ')} {x['score']} ({x['level']})" for k, x in v.items()),
           f"- Liquidity: {l['level']}. {l['message']}" + (f" Current ratio {l['ratios']['current_ratio']:.2f}." if l["ratios"] else ""),
           f"- Data reliability: {r['data_reliability']['level']}. " + "; ".join(r["data_reliability"]["issues"] + r["data_reliability"]["notes"]), ""]
    if r["trends"]["dimensions"]:
        md += [f"- Trend since FY{r['trends']['comparable_from']}: " + ", ".join(f"{k.replace('_', ' ')} {x['direction']}" for k, x in r["trends"]["dimensions"].items()), ""]
    md += ["| Indicator | Company | Peer median | Position | Peers |", "|---|---|---|---|---|"]
    for i in r["peer_comparison"]["indicators"]:
        q = f3 if i["indicator"] in ("debt_to_equity", "asset_turnover") else pc
        md.append(f"| {i['label']} | {q(i['company'])} | {q(i['peer_median'])} | {i['position']} | {i['n_peers']} ({i['peer_group']}) |")
    md += ["", "| Sub-strategy | Under | Status | Relevance | Evidence | Why and how much |", "|---|---|---|---|---|---|"]
    for x in s["items"]:
        if x["status"] == "Not indicated":
            continue
        why = "Missing: " + ", ".join(x["missing_fields"]) if x["status"] == "Data needed" else \
            "; ".join(q["description"] for q in x["signals"] if q["met"]) + ". " + (x["quantified_gap"] or "") + \
            (f" Blocked: {'; '.join(x['blocked_by'])} is not met." if x["blocked_by"] else "")
        md.append(f"| {x['sub_strategy_id']} {x['name']} | {x['parent_strategy']} | {x['status']} | {'' if x['relevance'] is None else round(x['relevance'])} | {x['evidence_confidence']} | {why} |")
    c = a.compare_scenarios(**t)
    md += ["", "| Scenario | Composite | D/E | Net margin | Level changes |", "|---|---|---|---|---|",
           f"| Starting point | {c['before']['vulnerability']['composite']['score']} | {f3(c['before']['ratios']['debt_to_equity'])} | {pc(c['before']['ratios']['net_profit_margin'])} | |"]
    md += [f"| {q['label']} | {q['composite']['score']} ({q['composite']['level']}) | {f3(q['debt_to_equity'])} | {pc(q['net_profit_margin'])} | {'; '.join(q['level_changes'])} |" for q in c["scenarios"] if "error" not in q]
    o = a.optimize(**t)
    b = o["balanced_plan"]
    md += ["", f"Trade-off search: {o['plans_evaluated']} combinations, {len(o['pareto_front'])} efficient. Moderate composite level: {o['target_levels']['moderate']}. "
           f"Balanced plan: new equity {b['equity_injection']:,.0f}, asset sales {b['asset_sale_repayment']:,.0f}, net margin +{b['margin_improvement_points']:.1f} points, composite {b['composite_score']:.1f} ({b['composite_level']}).", ""]
(OUT / "v3_cases.md").write_text("\n".join(md))

dump = lambda n, x: (API / n).write_text(json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False))
dump("metadata.json", a.metadata())
dump("existing_company_analysis.json", a.analyze_company("C0063", 2024))
dump("new_company_request.json", NEW)
dump("new_company_analysis.json", a.analyze_new_company(NEW))
req = {"company_id": "C0063", "fiscal_year": 2024, "levers": {"equity_injection": 1_000_000, "cost_reduction": 300_000, "interest_rate": 0.35}}
dump("simulate_request.json", req)
dump("simulate_response.json", a.simulate(req["levers"], company_id="C0063", fiscal_year=2024))
dump("optimize_response.json", a.optimize(company_id="C0063", fiscal_year=2024))
dump("coverage.json", a.coverage())
dump("history_with_former_name.json", a.history("C0388", include_other_names=True))
print("v3 cases and API examples written")
