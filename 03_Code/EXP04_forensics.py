"""EXP04 - Data forensics on the FinRec data: evidence of a change, affected IDs and errors by group.

This covers FinRec only. The forensics on the issued course dataset are pending."""
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from common import S, save_csv, start_run
from DATA02_temporal_split import load_setup
from finrec import config as C
from MAIN01_rule_engine import rule_scores


def main():
    s = load_setup()
    p = s.p
    with start_run("EXP04", __file__, "FinRec data forensics", scenario="FinRec data only") as run:
        corp = p[p.peer_class == "corporate"]
        shift = []
        for y in range(2021, 2026):
            for col in ("debt_to_equity", "net_profit_margin", "roa"):
                a, b = (corp[corp.fiscal_year == k][col].dropna() for k in (y - 1, y))
                t = ks_2samp(a, b)
                shift.append({"change": f"FY{y - 1} to FY{y}", "ratio": col, "median_before": a.median(), "median_after": b.median(),
                              "KS_statistic": t.statistic, "p_value": t.pvalue})
        shift = pd.DataFrame(shift)
        save_csv(shift, "EXP04_change_by_year.csv")
        bad = s.labels[s.labels.label_invalid][["user_id", "company_id", "fiscal_year", "strategy_id"]]
        save_csv(bad, "EXP04_affected_ids.csv")
        err, rows = np.abs(rule_scores(s) - s.Y), []
        for kind, groups in (("item", {k: (slice(None), j) for j, k in enumerate(S)}),
                             ("user: peer class", {k: (p.peer_class == k).to_numpy() for k in C.PEER_CLASSES}),
                             ("user: company in training", {"seen": ~s.unseen, "unseen": s.unseen})):
            for name, g in groups.items():
                e = err[s.test][g] if kind == "item" else err[s.test & g]
                e = e[np.isfinite(e)]
                if len(e):
                    rows.append({"group_type": kind, "group": name, "n_ratings": len(e), "MAE_rule_v2_test": e.mean()})
        top = shift.loc[shift.KS_statistic.idxmax()]
        run["other_metrics"] = {"affected_ratings": len(bad), "affected_company_years": bad.user_id.nunique(),
                                "largest_change": f"{top.ratio} {top.change}", "largest_KS": round(top.KS_statistic, 4)}
        run["output_path"] = save_csv(pd.DataFrame(rows), "EXP04_errors_by_group.csv")


if __name__ == "__main__":
    main()
