"""Example recommendations, feature checks and one results workbook:  python run_results_v4.py  (last step)"""
import json

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from finrec import FinRecAdvisor
from finrec import config as C

OUT = C.OUTPUTS
a = FinRecAdvisor()
p = a.engine.profiles
KEY = ["C0063"]                                             # Arena Bilgisayar, the running example since v2
for t in ("ARCLK", "MGROS", "THYAO", "KCHOL", "SISE", "TUPRS", "KONTR", "KRDMD"):
    m = p[(p.ticker == t) & (p.fiscal_year == C.TEST_YEAR)]
    KEY += m.company_id.tolist()
KEY += a.engine.profiles.query("fiscal_year == 2025 and sector_group == 'Brokerage houses'").company_id.head(1).tolist()
rows, md = [], ["# Example recommendations for real companies, FY2025", "",
                "Large listed companies chosen for recognisability, not for results. Amounts are thousand TL. Rankings are relative indicators, not investment advice; "
                "sub-strategies follow documented rules whose accuracy has not been measured.", ""]
for c in KEY:
    r = a.analyze_company(c, C.TEST_YEAR)
    v, f, l = r["vulnerability"], r["financing"], r["liquidity"]
    subs = [s for s in r["sub_strategies"]["items"] if s["status"] in ("Recommended", "Consider", "Conditional")]
    top = r["recommendations"]
    g = lambda x, q="{:,.2f}": "n/a" if x is None else q.format(x)
    md += [f"## {r['company_name']}", "", f"{r['headline']}", "",
           f"- Sector: {r['peer_comparison']['sector_group']} ({r['peer_comparison']['sector_source']}). Composite vulnerability {g(v['composite']['score'], '{:.0f}')} ({v['composite']['level']}).",
           f"- Liquidity vulnerability: {l['level']}; current ratio {g(l['ratios'].get('current_ratio'))}, quick ratio {g(l['ratios'].get('quick_ratio'))}.",
           "- Financing: " + ("the operating result is negative, so it covers neither finance expense nor interest." if (r["statement_lines"]["items"].get("operating_profit") or 0) < 0 else
                              f"operating profit covers finance expense {g(f['operating_profit_to_finance_expense'])} times" + (f" and reported interest {g(f['operating_profit_to_interest_expense'])} times." if f["operating_profit_to_interest_expense"] else "; the filing does not state interest separately.")),
           f"- Source of statement lines: {r['statement_lines']['source'] or 'none collected'} {r['statement_lines']['source_url'] or ''}", "",
           "| Rank | Strategy | Priority | Vulnerability | Suitability |", "|---|---|---|---|---|"]
    md += [f"| {s['rank'] or ''} | {s['strategy_name']} | {s['priority_level']} | {g(s['vulnerability_score'], '{:.0f}')} | {g(s['suitability_rating'])} |" for s in top]
    md += ["", "| Sub-strategy | Status | Evidence | Reason and size |", "|---|---|---|---|"]
    md += [f"| {s['sub_strategy_id']} {s['name']} | {s['status']} | {s['evidence_confidence']} | {'; '.join(q['description'] for q in s['signals'] if q['met'])}. {s['quantified_gap'] or ''}"
           f"{' Condition not met: ' + '; '.join(s['blocked_by']) + '.' if s['blocked_by'] else ''} |" for s in subs[:6]]
    md += ["" if subs else "| none indicated | | | |", ""]
    rows.append({"company": r["company_name"], "sector": r["peer_comparison"]["sector_group"], "composite": v["composite"]["score"], "level": v["composite"]["level"],
                 "first strategy": top[0]["strategy_name"], "priority": top[0]["priority_level"], "liquidity": l["level"], "current ratio": l["ratios"].get("current_ratio"),
                 "top sub-strategies": "; ".join(f"{s['name']} ({s['status']})" for s in subs[:3])})
(OUT / "verification" / "v4_example_recommendations.md").write_text("\n".join(md))

# Does every feature run for every company, not only for the examples?
checks = {k: {"ok": 0, "not_applicable": 0, "failed": 0} for k in ("analysis", "simulation", "scenarios", "trade_off", "new_company_with_same_figures")}
same = 0
for q in p[p.fiscal_year == C.TEST_YEAR].itertuples():
    t = {"company_id": q.company_id, "fiscal_year": C.TEST_YEAR}
    x = a.engine.existing_inputs(q.company_id, C.TEST_YEAR)["row"]
    figures = {"company_name": q.company_name, "fiscal_year": C.TEST_YEAR, "entity_type": q.peer_class, "equity": x["equity"], "revenue": x["revenue"], "net_profit": x["net_income"],
               "total_assets": x["total_assets"], "short_term_liabilities": x["short_term_liabilities"], "long_term_liabilities": x["long_term_liabilities"],
               "sector_group": x["sector_group"] if q.peer_class == "corporate" and isinstance(x["sector_group"], str) else None, **x["items"]}
    figures = {k: v for k, v in figures.items() if v is not None and not (isinstance(v, float) and np.isnan(v))}
    jobs = {"analysis": lambda: a.analyze_company(**t), "simulation": lambda: a.simulate({"equity_injection": 0.05 * x["total_liabilities"], "interest_rate": 0.3}, **t),
            "scenarios": lambda: a.compare_scenarios(**t), "trade_off": lambda: a.optimize(**t)}
    if q.peer_class == "corporate":
        jobs["new_company_with_same_figures"] = lambda: a.analyze_new_company(figures)
    res = {}
    for k, job in jobs.items():
        try:
            res[k] = job()
            json.dumps(res[k], allow_nan=False)
            checks[k]["ok"] += 1
        except ValueError as e:
            readable = any(w in str(e) for w in ("available for non-financial", "needs", "cannot exceed", "exceeds"))
            checks[k]["not_applicable" if readable else "failed"] += 1
        except Exception as e:                               # noqa: BLE001 - counted and reported
            checks[k]["failed"] += 1
            print(q.company_id, k, repr(e))
    if len(res) >= 2 and "new_company_with_same_figures" in res:
        s, w = ({y["strategy_id"]: y["vulnerability_score"] for y in res[k]["recommendations"]} for k in ("analysis", "new_company_with_same_figures"))
        same += all((s[k] is None) == (w[k] is None) and (s[k] is None or abs(s[k] - w[k]) <= 0.2) for k in s)
checks["new_company_with_same_figures"]["same_vulnerability_as_existing_company"] = same
(OUT / "24_feature_check_all_2025_companies.json").write_text(json.dumps(checks, indent=1))
print(json.dumps(checks, indent=1))

# ---------------------------------------------------------------- workbook
read = lambda n: pd.read_csv(OUT / n, encoding="utf-8-sig")
sheets = {
    "Example companies": (pd.DataFrame(rows), "Example FY2025 results. Relative indicators, not investment advice."),
    "Coverage before-after": (read("21_coverage_before_after.csv"), "Data coverage of non-financial companies: engine v3 against v4. Missing items stay missing."),
    "Sub-strategy status": (read("19_sub_strategy_status_summary.csv"), "FY2025 companies by status. The rules have no outcome labels; accuracy is not measured."),
    "Status changes v3-v4": (read("22_sub_strategy_changes_v3_v4.csv"), "How the status of each sub-strategy moved after the KAP lines were added."),
    "Model results": (read("16_all_models_common_protocol.csv"), "2025 test set, common protocol. Labels derive from the same ratios, so this is agreement with a scoring rule."),
    "Base vs final engine": (read("17_base_model_vs_final_engine.csv"), "Quote the final-engine row for the product."),
    "Recommendations 2025": (read("recommendations_2025.csv").drop(columns=["warnings"]), "Ranked strategies of all FY2025 companies."),
    "Sub-strategies 2025": (read("sub_strategies_2025.csv").query("status in ['Recommended', 'Consider', 'Conditional']"), "Indicated sub-strategies of all FY2025 companies."),
}
with pd.ExcelWriter(OUT / "FinRec_V4_Results.xlsx", engine="openpyxl") as w:
    for name, (d, title) in sheets.items():
        d.to_excel(w, sheet_name=name, index=False, startrow=2)
        s = w.sheets[name]
        s["A1"], s["A1"].font = title, Font(bold=True, size=12)
        for i, col in enumerate(d.columns, 1):
            h = s.cell(3, i)
            h.font, h.fill, h.alignment = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3A5F"), Alignment(wrap_text=True, vertical="center")
            width = d[col].map(lambda x: len(str(x)) if pd.notna(x) else 0).quantile(.9) if len(d) else 10
            s.column_dimensions[get_column_letter(i)].width = float(min(max(width, len(str(col)) * .8, 9) + 2, 60))
            if pd.api.types.is_float_dtype(d[col]):
                fmt = "#,##0.0" if str(col).endswith("pct") or d[col].abs().max() > 10 else "0.000"
                for r in range(4, 4 + len(d)):
                    s.cell(r, i).number_format = fmt
        s.freeze_panes, s.auto_filter.ref = "B4", f"A3:{get_column_letter(len(d.columns))}{3 + len(d)}"
print("workbook written")
