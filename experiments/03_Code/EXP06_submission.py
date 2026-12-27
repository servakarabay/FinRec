"""EXP06 - Recommendation files for the real FinRec catalog, with a format check.

submission.csv                 user_id, rank, item_id, score: all three strategies for every FY2025 firm (main model + EXP05 rule)
submission_sub_strategies.csv  sub-strategies the V4 rules mark Recommended or Consider in the FY2025 filings, at most ten per
                               firm and never padded. Its score is the V4 rule relevance (0-100), not a model prediction.
Neither file is the official Top-10 submission: that needs the issued data and its IDs. No hidden-test score is claimed."""
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup
from EVAL01_ranking_metrics import SCENARIO, per_profile
from EXP05_business_rule import MAIN, mean_scores, rerank, solvency_guard

COLUMNS = ["user_id", "rank", "item_id", "score"]


def check(d, users, items, k):
    """Raise if a file breaks the format of the assignment; return its size."""
    problems = {"columns": list(d.columns) != COLUMNS, "missing values": d.isna().any().any(), "unknown items": not set(d.item_id) <= set(items),
                "unknown users": not set(d.user_id) <= set(users), "duplicate items": d.duplicated(["user_id", "item_id"]).any(),
                "ranks not 1..n": (d.groupby("user_id")["rank"].apply(lambda r: list(r) != list(range(1, len(r) + 1)))).any(),
                "score rises with rank": (d.groupby("user_id").score.diff() > 1e-9).any(), "list too long": d.groupby("user_id").size().max() > k}
    if any(problems.values()):
        raise AssertionError([p for p, bad in problems.items() if bad])
    return {"rows": len(d), "users": d.user_id.nunique(), "mean_list_length": len(d) / d.user_id.nunique()}


def main():
    s = load_setup()
    curve = pd.read_csv(common.RESULTS / "EXP05_constraint_curve.csv")
    cap = float(curve.cap[curve.chosen].iloc[0])
    P, ids = mean_scores(s, MAIN)
    guard, users = solvency_guard(s)[s.test], s.p.user_id[s.test].to_numpy()
    with common.start_run("EXP06", __file__, "submission.csv", {"cap": cap, "base_runs": ids}, scenario=SCENARIO["B"],
                          notes="FinRec catalog; not the official issued-data submission") as run:
        Q, offset, _ = rerank(P[s.test], guard, cap)
        order = np.argsort(-Q, 1, kind="stable")
        soft = np.exp(P[s.test] - offset)
        soft /= soft.sum(1, keepdims=True)
        soft[guard, 0] += 1                                 # a guarded firm keeps S2 first; the +1 makes the rule visible in the score
        d = pd.DataFrame({"user_id": np.repeat(users, 3), "rank": np.tile([1, 2, 3], len(users)), "item_id": np.array(common.S)[order].ravel(),
                          "score": np.take_along_axis(soft, order, 1).ravel().round(6)})
        run["other_metrics"] = check(d, users, common.S, 3)
        if run["other_metrics"]["users"] != s.test.sum():
            raise AssertionError("a user has no recommendation")
        run["test_ndcg"] = round(float(per_profile(s.Y[s.test], Q)["NDCG@3"].mean()), 6)
        (common.OUT / "06_Submission").mkdir(exist_ok=True)
        d.to_csv(common.OUT / "06_Submission" / "submission.csv", index=False)
        run["output_path"] = "06_Submission/submission.csv"
        print(run["other_metrics"])
    with common.start_run("EXP06", __file__, "submission_sub_strategies.csv", {"source": "V4 outputs/sub_strategies_2025.csv"}, scenario="V4 rules on FY2025 filings",
                          notes="rule output, never evaluated against labels") as run:
        v = pd.read_csv(common.PREVIOUS / "sub_strategies_2025.csv", encoding="utf-8-sig")
        v = v[v.status.isin(["Recommended", "Consider"])].sort_values(["company_id", "relevance", "sub_strategy_id"], ascending=[True, False, True])
        v["user_id"], v["rank"] = v.company_id + "_2025", v.groupby("company_id").cumcount() + 1
        v = v[v["rank"] <= 10].rename(columns={"sub_strategy_id": "item_id", "relevance": "score"})[COLUMNS]
        run["other_metrics"] = check(v, s.p.user_id, v.item_id.unique(), 10)
        v.to_csv(common.OUT / "06_Submission" / "submission_sub_strategies.csv", index=False)
        run["output_path"] = "06_Submission/submission_sub_strategies.csv"
        print(run["other_metrics"])


if __name__ == "__main__":
    main()
