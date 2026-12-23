"""MAIN01 - FinRec V4 main model: rule v2 base score and the final priority order.

Both read the ratios of the scored year. The 1-5 label is a rule of the same ratios, so these
scores show agreement with the label rule; they are not a forecast and not comparable with BASE01-05."""
import numpy as np
import pandas as pd

from common import S, save_csv, save_predictions, start_run
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import SCENARIO, score_run
from finrec.financial_scoring import suitability
from finrec.recommendation_engine import FinRecEngine


def rule_scores(s):
    return with_fallback(s, suitability(s.X))


def engine_scores(s):
    """Priority scores of the V4 engine; explain.py writes the reasons inside each call."""
    engine, P, why = FinRecEngine.load(), np.full_like(s.X, np.nan), []
    for i in np.where(s.val | s.test)[0]:
        r = engine.recommend_existing_company(s.company[i], int(s.p.fiscal_year[i]))
        for x in r["recommendations"]:
            if x["priority_score"] is not None:
                P[i, S.index(x["strategy_id"])] = x["priority_score"]
            if s.test[i]:
                why.append({"user_id": s.p.user_id[i], "strategy_id": x["strategy_id"], "rank": x["rank"],
                            "explanation": " ".join(x["reasoning"])})
    return P, pd.DataFrame(why)


def main():
    s = load_setup()
    with start_run("MAIN01", __file__, "Rule v2 base score", {"reference": "regime", "loss_floor": 80}, scenario=SCENARIO["A"]) as run:
        P = rule_scores(s)
        score_run(run, s, P, is_rating=True)
        run["output_path"] = save_predictions(s, P, "MAIN01_rule_v2")
    with start_run("MAIN01", __file__, "Final V4 engine (priority order)", scenario=SCENARIO["A"],
                   notes="Preliminary evaluation: a company without a complete ranking uses score 50 for the missing strategy; see EVAL03") as run:
        P, why = engine_scores(s)
        missing = int((~np.isfinite(P[s.test])).any(1).sum())
        P = np.where(np.isfinite(P), P, 50.0)
        run["other_metrics"] = {"test_profiles_incomplete": missing, "explained_profiles": why.user_id.nunique(),
                                "empty_explanations": int((why.explanation.str.len() == 0).sum())}
        score_run(run, s, P)
        run["output_path"] = save_predictions(s, P, "MAIN01_final_engine")
        save_csv(why[why.user_id.isin(why.user_id.unique()[:10])], "MAIN01_explanation_sample.csv")


if __name__ == "__main__":
    main()
