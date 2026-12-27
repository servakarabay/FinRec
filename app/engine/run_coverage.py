"""Before/after comparison of v3 and v4 for the 2025 companies:  python run_coverage.py  (after run_company_reports.py)"""
import json

import pandas as pd

from finrec import FinRecAdvisor
from finrec import config as C
from finrec.recommendation_engine import DETAIL

OLD, OUT = C.PREVIOUS / "engine_v3", C.OUTPUTS
KNOWN = ("Recommended", "Consider", "Conditional", "Not indicated")
a = FinRecAdvisor()
p = a.engine.profiles
p = p[(p.peer_class == "corporate")]
rows = []


def add(area, item, before, after, total, note=""):
    rows.append({"area": area, "item": item, "total": total, "before_v3": before, "after_v4": after, "before_pct": 100 * before / total,
                 "after_pct": 100 * after / total, "note": note})


filed = a.engine.filings
for y in (2025, 2024):
    q = p[p.fiscal_year == y]
    for k in DETAIL:
        before = int(sum(u in filed.index and k in filed and pd.notna(filed.loc[u, k]) for u in q.user_id))
        add(f"Statement line, FY{y}", k, before, sum(k in a.engine._filed_items(u) for u in q.user_id), len(q))
old, new = (pd.read_csv(f, encoding="utf-8-sig") for f in (OLD / "sub_strategies_2025.csv", OUT / "sub_strategies_2025.csv"))
n = old.company_id.nunique()
assert set(old.company_id) == set(new.company_id)
for s, g in new.groupby("sub_strategy_id"):
    b = old[old.sub_strategy_id == s]
    na = int(g.status.eq("Not applicable").sum())
    add("Sub-strategy evaluated, FY2025", f"{s} {g.name.iloc[0]}", int(b.status.isin(KNOWN).sum()), int(g.status.isin(KNOWN).sum()), n,
        f"{na} not applicable (client-money sectors)" if na else "")
full = json.loads((OUT / "full_analysis_2025.json").read_text())
rank_old = pd.read_csv(OLD / "ranking_2025.csv").set_index("company_id")
corp = [x for x in full if x["peer_class"] == "corporate"]
add("Liquidity assessed, FY2025", "current ratio", int((rank_old.liquidity_status[[x["company_id"] for x in corp]] == "assessed").sum()),
    sum(x["liquidity"]["status"] == "assessed" for x in corp), len(corp))
t = pd.DataFrame(rows)
t.to_csv(OUT / "21_coverage_before_after.csv", index=False, float_format="%.4g", encoding="utf-8-sig")
print(t.round(1).to_string())

m = old.merge(new, on=["company_id", "sub_strategy_id"], suffixes=("_v3", "_v4"))
c = m.groupby(["sub_strategy_id", "status_v3", "status_v4"]).size().rename("companies").reset_index()
c.to_csv(OUT / "22_sub_strategy_changes_v3_v4.csv", index=False, encoding="utf-8-sig")
print(c.to_string())
# the three-strategy ranking must be identical
diff = 0
for x in full:
    for r in x["recommendations"]:
        for k in ("rank", "priority_level", "priority_score", "suitability_rating"):
            o, w = rank_old.loc[x["company_id"], f"{r['strategy_id']}_{k}"], r[k]
            diff += not ((pd.isna(o) and w is None) or o == w or (isinstance(w, float) and abs(o - w) < 1e-9))
print("ranking values that differ from v3:", diff, "of", len(full) * 12)
json.dump({"companies_2025": len(full), "ranking_values_compared": len(full) * 12, "ranking_values_different": int(diff)},
          open(OUT / "23_ranking_regression_v3_v4.json", "w"), indent=1)
