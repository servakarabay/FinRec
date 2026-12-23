"""EXP04B - Flagged IDs with evidence, and ranking errors by company group and by strategy.

FinRec is our own data, so these are natural defects of the source. They are NOT the deliberate modifications of the
issued copy, which we have not received; nothing here can be scored against the instructor's key."""
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup
from EVAL01_ranking_metrics import SCENARIO, per_profile
from EVAL04_final_comparison import history_models
from EXP03D_comparison import paired

MODELS = ("Two-tower + NeuMF, C=3", "Company history", "NMF", "P3alpha", "LightGCN, 1 layer")


def affected_ids(s):
    p, out = s.p.set_index("user_id"), []
    add = lambda ids, flag, evidence: out.extend({"user_id": u, "company_id": p.company_id[u], "fiscal_year": p.fiscal_year[u], "flag": flag, "evidence": e}
                                                 for u, e in zip(ids, evidence))
    bad = s.labels[s.labels.label_invalid]
    why = {"S2": "D/E label computed although liabilities did not satisfy the balance identity", "S3": "margin label computed from a footnote number or near-zero revenue",
           "S4": "ROA label computed from a footnote number in the net income cell"}
    add(bad.user_id, "invalid_label", bad.strategy_id + ": " + bad.strategy_id.map(why))
    q = p[p.negative_equity]
    add(q.index, "negative_equity", [f"equity {x:,.0f} thousand TL; the original S2 label is missing" for x in q.equity])
    q = p[p.thin_equity & ~p.negative_equity]
    add(q.index, "thin_equity", [f"equity / assets {x:.4f}; D/E is unstable" for x in q.equity / q.total_assets])
    q = p[p.peer_class == "spv"]
    add(q.index, "sukuk_vehicle", ["issuance vehicle; leverage is structural"] * len(q))
    links = pd.read_csv(common.ROOT / "data/external/company_links.csv").set_index("company_id")
    q = p[p.company_id.isin(links.index)]
    add(q.index, "renamed_company", [f"same KAP member as {links.current_company_id[c]}: {links.evidence_url[c]}" for c in q.company_id])
    return pd.DataFrame(out)


def main():
    s = load_setup()
    with common.start_run("EXP04B", __file__, "Flagged IDs and errors by group", {"models": len(MODELS)}, scenario=SCENARIO["B"],
                          notes="natural defects of FinRec data, not the deliberate modifications of the issued copy") as run:
        ids = affected_ids(s)
        common.save_csv(ids, "EXP04B_flagged_ids.csv")
        summary = ids.groupby("flag").agg(rows=("user_id", "size"), firm_years=("user_id", "nunique"), companies=("company_id", "nunique")).reset_index()
        common.save_csv(summary, "EXP04B_flag_summary.csv")
        full = s.test & np.isfinite(s.Y).all(1)
        p, Y = s.p[full], s.Y[full]
        years = p.company_id.map(pd.Series(s.company[s.train]).value_counts()).fillna(0).to_numpy()
        flagged = p.company_id.isin(ids.company_id[ids.fiscal_year <= 2023]).to_numpy()
        size = pd.qcut(p.total_assets, 3, labels=["small", "middle", "large"]).to_numpy()
        top = Y == Y.max(1, keepdims=True)
        only = top.sum(1) == 1
        G = {"history": {"none": years == 0, "1-2 years": (years > 0) & (years <= 2), "3-4 years": years >= 3},
             "size (total assets)": {k: size == k for k in ("small", "middle", "large")},
             "company type": {k: (p.peer_class == k).to_numpy() for k in p.peer_class.unique()},
             "flag up to FY2023": {"flagged": flagged, "not flagged": ~flagged},
             "largest need (strategy)": {k: only & top[:, j] for j, k in enumerate(common.S)}}
        M = history_models(s)
        per = {m: {k: np.mean([per_profile(s.Y[full], P[full])[k] for P in M[m][3]], 0) for k in ("NDCG@3", "Top1_accuracy")} for m in MODELS}
        rows = []
        for kind, groups in G.items():
            for g, m in groups.items():
                if m.sum() < 10:
                    continue
                for name in MODELS:
                    t = per[name]["NDCG@3"][m]
                    d = paired(t - per["Company history"]["NDCG@3"][m]) if name != "Company history" else {}
                    rows.append({"group_type": kind, "group": g, "n": int(m.sum()), "model": name, "test_NDCG@3": t.mean(), "largest_need_ranked_first": per[name]["Top1_accuracy"][m].mean(),
                                 **{k + "_vs_history": v for k, v in d.items()}})
        run["other_metrics"] = {f"{r.flag}_firm_years": r.firm_years for r in summary.itertuples()}
        run["output_path"] = common.save_csv(pd.DataFrame(rows), "EXP04B_errors_by_group.csv")
    print(summary, "\n", pd.DataFrame(rows).pivot_table(index=["group_type", "group", "n"], columns="model", values="test_NDCG@3").round(3).to_string())
    print(pd.DataFrame(rows).pivot_table(index=["group_type", "group", "n"], columns="model", values="largest_need_ranked_first").round(3).to_string())


if __name__ == "__main__":
    main()
