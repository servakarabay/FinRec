"""Run the full advisor for every 2025 company and write the output tables:  python run_company_reports.py"""
import json

import numpy as np
import pandas as pd

from finrec import FinRecAdvisor
from finrec import config as C

OUT = C.OUTPUTS


def save(df, name):
    df.to_csv(OUT / name, index=False, float_format="%.6g", encoding="utf-8-sig")
    print(f"  {name}: {len(df)} rows")


def main():
    a = FinRecAdvisor()
    p = a.engine.profiles
    full, sub, peer, sim, opt, liq = [], [], [], [], [], []
    for r in p[p.fiscal_year == C.TEST_YEAR].itertuples():
        x = a.analyze_company(r.company_id, C.TEST_YEAR)
        full.append(x)
        key = {"company_id": r.company_id, "company_name": r.company_name, "sector_group": r.sector_group}
        for s in x["sub_strategies"]["items"]:
            sub.append({**key, **{k: s[k] for k in ("sub_strategy_id", "name", "parent_strategy", "parent_priority", "status", "relevance",
                                                    "evidence_confidence", "signals_met", "signals_observed", "signals_total", "quantified_gap")},
                        "blocked_by": "; ".join(s["blocked_by"]), "missing_fields": "; ".join(s["missing_fields"]),
                        "alternatives": "; ".join(y["name"] for y in s["alternatives"]), "data_reliability": x["data_reliability"]["level"]})
        for i in x["peer_comparison"]["indicators"]:
            peer.append({**key, "sector_source": x["peer_comparison"]["sector_source"], **i})
        try:
            t = {"company_id": r.company_id, "fiscal_year": C.TEST_YEAR}
            c = a.compare_scenarios(**t)
            for q in c["scenarios"]:
                if "error" not in q:
                    sim.append({**key, "scenario": q["scenario"], "composite_before": c["before"]["vulnerability"]["composite"]["score"],
                                "level_before": c["before"]["vulnerability"]["composite"]["level"], "composite_after": q["composite"]["score"],
                                "level_after": q["composite"]["level"], "debt_to_equity_after": q["debt_to_equity"],
                                "net_profit_margin_after": q["net_profit_margin"], "roa_after": q["roa"]})
            o = a.optimize(**t)
            b = o["balanced_plan"]
            opt.append({**key, "composite_before": o["baseline"]["composite_score"], "level_before": o["baseline"]["composite_level"],
                        "moderate_target": o["target_levels"]["moderate"], "low_target": o["target_levels"]["low"], "pareto_plans": len(o["pareto_front"]),
                        **{f"balanced_{k}": b[k] for k in ("equity_injection", "asset_sale_repayment", "margin_improvement_points", "composite_score", "composite_level")}})
        except ValueError:
            pass                    # amounts missing, no revenue, or not a non-financial company
    for u, f in a.engine.filings.iterrows():
        c, y = u.split("_")
        x = a.analyze_company(c, int(y))
        liq.append({"user_id": u, "company_name": x["company_name"], "revenue_status": f.status, "liquidity_level": x["liquidity"]["level"],
                    **{k: v for k, v in x["liquidity"]["ratios"].items()}, **(x["sub_strategies"].get("working_capital_days") or {})})
    (OUT / "full_analysis_2025.json").write_text(json.dumps(full, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
    sub, peer, sim, opt = map(pd.DataFrame, (sub, peer, sim, opt))
    save(sub, "sub_strategies_2025.csv")
    save(peer, "sector_peer_comparison_2025.csv")
    save(sim, "scenarios_2025_hypothetical.csv")
    save(opt, "pareto_plans_2025_hypothetical.csv")
    save(pd.DataFrame(liq), "liquidity_verified_filings.csv")
    s = sub.groupby(["sub_strategy_id", "name", "status"]).size().unstack(fill_value=0).reset_index()
    save(s, "19_sub_strategy_status_summary.csv")
    print(s.to_string())
    # How often would a sector-relative reading differ from the score's all-company reading?
    V = a.peers.p[(a.peers.p.fiscal_year == C.TEST_YEAR) & (a.peers.p.peer_class == "corporate")].set_index("company_id")
    rows = []
    for k, ind in (("S2", "debt_to_equity"), ("S3", "net_profit_margin"), ("S4", "roa")):
        q = peer[(peer.indicator == ind) & (peer.scope == "sector")].set_index("company_id").adverse_percentile
        v = V["V_" + k].reindex(q.index)
        rows.append({"strategy_id": k, "indicator": ind, "n": len(q), "spearman": v.corr(q, method="spearman"),
                     "score_high_but_sector_below_median": int(((v >= C.HIGH_CUT) & (q < 50)).sum()), "score_high": int((v >= C.HIGH_CUT).sum()),
                     "score_low_but_sector_worst_quintile": int(((v < C.MODERATE_CUT) & (q >= 80)).sum()), "score_low": int((v < C.MODERATE_CUT).sum())})
    save(pd.DataFrame(rows), "20_sector_vs_general_reading.csv")
    print(pd.DataFrame(rows).to_string())
    med = peer[peer.scope == "sector"].drop_duplicates(["sector_group", "indicator"])
    print("sectors with own benchmark:", med.sector_group.nunique(), "| scope share", peer.scope.value_counts(normalize=True).round(3).to_dict())
    print(sim.groupby("scenario")[["composite_before", "composite_after"]].mean().round(1))
    print(opt.moderate_target.value_counts().to_dict(), opt.low_target.value_counts().to_dict())


if __name__ == "__main__":
    main()
