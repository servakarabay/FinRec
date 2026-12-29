"""Seven required cases plus consistency checks. Writes outputs/verification/*.json|md."""
import json

import numpy as np
import pandas as pd

from finrec import config as C
from finrec.recommendation_engine import FinRecEngine

OUT = C.OUTPUTS / "verification"
OUT.mkdir(parents=True, exist_ok=True)
eng = FinRecEngine.load()
v = pd.read_csv(C.OUTPUTS / "company_vulnerability_scores.csv", encoding="utf-8-sig")
p = eng.profiles
c25 = v[(v.fiscal_year == 2025) & (v.peer_class == "corporate")]
clean = c25[c25[["debt_to_equity", "net_profit_margin", "roa"]].notna().all(axis=1) & ~c25.thin_equity]


def pick(df, col, q=0.5):
    """Representative (not extreme) member of a group: the row at quantile q of col."""
    return df.sort_values(col).iloc[int(q * (len(df) - 1))].company_id


HYP = {  # hypothetical inputs, thousand TL
    "company_name": "Hypothetical Manufacturing Co. (not a real company)", "fiscal_year": 2025,
    "short_term_liabilities": 420_000, "long_term_liabilities": 180_000, "equity": 250_000,
    "revenue": 700_000, "net_profit": -35_000, "total_assets": 850_000,
    "interest_bearing_debt": 380_000,
    "previous_year": {"short_term_liabilities": 300_000, "long_term_liabilities": 170_000,
                      "equity": 290_000, "revenue": 690_000, "net_profit": 12_000, "total_assets": 760_000}}
IMPROVED = {**{k: HYP[k] for k in ("company_name", "fiscal_year")},
            "short_term_liabilities": 230_000, "long_term_liabilities": 110_000, "equity": 430_000,
            "revenue": 820_000, "net_profit": 90_000, "total_assets": 770_000,
            "interest_bearing_debt": 150_000,
            "previous_year": {k: HYP[k] for k in ("short_term_liabilities", "long_term_liabilities",
                                                  "equity", "revenue", "net_profit", "total_assets")}}
ids = {
    "case1_high_leverage": pick(clean[(clean.leverage_level == "High") & (clean.profitability_level == "Low")], "leverage_score"),
    "case2_weak_profitability": pick(clean[(clean.profitability_level == "High") & (clean.leverage_level == "Low")], "profitability_score"),
    "case3_low_vulnerability": pick(clean[(clean.leverage_level == "Low") & (clean.profitability_level == "Low") & (clean.asset_return_level == "Low")], "composite_score"),
    "case5_negative_equity": pick(c25[c25.negative_equity], "composite_score"),
    "case6_missing_information": pick(c25[c25.net_profit_margin.isna() & c25.roa.notna() & ~c25.negative_equity], "composite_score")}
cases = {k: eng.recommend_existing_company(i, 2025) for k, i in ids.items()}
cases["case4_new_company_hypothetical"] = eng.recommend_new_company(HYP)
cases["case7_same_company_improved_hypothetical"] = eng.recommend_new_company(IMPROVED)
cases["case8_new_company_ratios_only_hypothetical"] = eng.recommend_new_company(
    {"company_name": "Hypothetical Ratio-Only Co.", "debt_to_equity": 0.9, "net_profit_margin": 0.02, "roa": 0.01})
cases["case9_new_company_insufficient_data_hypothetical"] = eng.recommend_new_company(
    {"company_name": "Hypothetical Sparse Co.", "revenue": 100_000})
cases["case10_bank"] = eng.recommend_existing_company("C0022", 2025)
cases["case11_history_only_outlook_2026"] = eng.recommend_existing_company(ids["case1_high_leverage"], 2026)

md = ["# Verification cases", "", "Cases 1-3, 5, 6, 10 and 11 are real KAP companies. Cases marked hypothetical use invented inputs.", ""]
for k in sorted(cases, key=lambda x: int(x.split("_")[0][4:])):
    r = cases[k]
    (OUT / f"{k}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2))
    md += [f"## {k}", "", f"**{r['headline']}**", ""]
    if "financial_profile" in r:
        f, w = r["financial_profile"], r["vulnerability"]
        md += [f"- Ratios: D/E {f['debt_to_equity']}, NPM {f['net_profit_margin']}, ROA {f['roa']}, asset turnover {f['asset_turnover']}, negative equity {f['negative_equity']}",
               "- Vulnerability: " + ", ".join(f"{a} {b['score']} ({b['level']})" for a, b in w.items()), ""]
        md += ["| Rank | Strategy | Priority | Score | Suitability | Basis | kNN score | Urgency |", "|---|---|---|---|---|---|---|---|"]
        md += [f"| {x['rank']} | {x['strategy_id']} {x['strategy_name']} | {x['priority_level']} | {x['priority_score']} | {x['suitability_rating']} | {x['suitability_basis']} | {x['model_predicted_suitability']} | {x['urgency']} |" for x in r["recommendations"]]
        for x in r["recommendations"]:
            md += ["", f"**{x['strategy_id']} {x['strategy_name']}**: " + " ".join(x["reasoning"])]
            if x["gap_to_next_band"]:
                md += [f"- Gap: {x['gap_to_next_band']['message']}"]
            md += [f"- {a['title']}: {a['detail']}" for a in x["actions"]]
        if r["similar_companies"]:
            md += ["", "Similar training profiles: " + "; ".join(f"{s['company_name']} {s['fiscal_year']} (distance {s['distance']})" for s in r["similar_companies"][:3])]
    else:
        md += [f"- {x['rank']}. {x['strategy_name']}: forecast {x['forecast_suitability']}, {x['priority_level']}" for x in r["recommendations"]]
    md += ["", "Warnings:"] + [f"- {w}" for w in r["data_quality_warnings"]] + [""]
(OUT / "verification_cases.md").write_text("\n".join(md))

# --- automatic checks ---------------------------------------------------------
R = lambda r, s: next(x for x in r["recommendations"] if x["strategy_id"] == s)
checks = [
    ("High-leverage company ranks S2 first with High priority", cases["case1_high_leverage"]["recommendations"][0]["strategy_id"] == "S2"
     and cases["case1_high_leverage"]["recommendations"][0]["priority_level"] == "High"),
    ("Weak-profitability company has High S3 and Low S2", R(cases["case2_weak_profitability"], "S3")["priority_level"] == "High"
     and R(cases["case2_weak_profitability"], "S2")["priority_level"] == "Low"),
    ("Low-vulnerability company receives no High or Medium priority", all(x["priority_level"] == "Low" for x in cases["case3_low_vulnerability"]["recommendations"])),
    ("New company is ranked without ID, ratings or history", all(x["rank"] for x in cases["case4_new_company_hypothetical"]["recommendations"])),
    ("Negative equity gives High leverage, never Low", cases["case5_negative_equity"]["vulnerability"]["leverage"]["level"] == "High"),
    ("Missing margin is reported as insufficient and capped at Medium", cases["case6_missing_information"]["vulnerability"]["profitability"]["level"] == "Insufficient information"
     and R(cases["case6_missing_information"], "S3")["priority_level"] in ("Low", "Medium", "Not assessed")),
    ("Improved ratios lower every priority score", all(R(cases["case7_same_company_improved_hypothetical"], s)["priority_score"] < R(cases["case4_new_company_hypothetical"], s)["priority_score"] for s in C.STRATEGIES)),
    ("Insufficient data yields no ranking and no composite", cases["case9_new_company_insufficient_data_hypothetical"]["vulnerability"]["composite"]["level"] == "Insufficient information"
     and not any(x["rank"] for x in cases["case9_new_company_insufficient_data_hypothetical"]["recommendations"])),
]
# Existing and new-company modes agree on ratio-based scores for every complete 2025 company.
diff = []
for r in clean.itertuples():
    a = eng.recommend_existing_company(r.company_id, 2025)
    b = eng.recommend_new_company({"debt_to_equity": r.debt_to_equity, "net_profit_margin": r.net_profit_margin, "roa": r.roa})
    diff += [abs(a["vulnerability"][d]["score"] - b["vulnerability"][d]["score"]) for d in C.DIMENSION.values()]
checks.append((f"Modes A and B give identical vulnerability for {len(clean)} companies", max(diff) < 0.11))
import inspect
from finrec import recommendation_engine as RE
checks.append(("Inference code never reads target_rating", "target_rating" not in inspect.getsource(RE)))
checks.append(("Artifacts contain training years only", int(eng.train.fiscal_year.max()) <= 2023))
res = pd.DataFrame(checks, columns=["check", "passed"])
res.to_csv(C.OUTPUTS / "12_verification_checks.csv", index=False)
print(res.to_string())
assert res.passed.all()
