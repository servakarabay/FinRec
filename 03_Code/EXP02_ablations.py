"""EXP02 - Ablations of the FinRec main model: remove one component of rule v2 at a time.

These are FinRec components. The link to the three CP1 hypotheses is still open."""
import json

import pandas as pd

from common import S, load_predictions, read_registry, save_csv, save_predictions, start_run
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import SCENARIO, score_run
from EVAL02_statistical_tests import paired_test
from finrec import config as C
from finrec.financial_scoring import ReferenceScorer, suitability


def scores(s, mode="regime", loss_floor=C.LOSS_FLOOR, peer_groups=True):
    p = s.p if peer_groups else s.p.assign(peer_class="corporate")
    old = C.LOSS_FLOOR
    C.LOSS_FLOOR = loss_floor
    try:
        V = ReferenceScorer(mode).fit(p[s.train]).transform(p)[S].to_numpy(float)
    finally:
        C.LOSS_FLOOR = old
    return with_fallback(s, suitability(V))


VARIANTS = {"without accounting-regime reference": {"mode": "pooled"},
            "without loss floor": {"loss_floor": 0.0}, "without peer groups": {"peer_groups": False}}


def main():
    s = load_setup()
    main_run = [r for r in read_registry() if r["experiment_id"] == "MAIN01" and r["status"] == "executed"
                and r["model"] == "Rule v2 base score"][-1]
    full = with_fallback(s, load_predictions(s, "MAIN01_rule_v2"))
    rows = [{"variant": "full rule v2 (MAIN01)", "run_id": main_run["run_id"], "val_NDCG@3": float(main_run["val_ndcg"]),
             "test_NDCG@3": float(main_run["test_ndcg"]), "test_MAE": json.loads(main_run["other_metrics"])["test_MAE"]}]
    for name, change in VARIANTS.items():
        with start_run("EXP02", __file__, name, change, scenario=SCENARIO["A"]) as run:
            P = scores(s, **change)
            score_run(run, s, P, is_rating=True)
            run["output_path"] = save_predictions(s, P, "EXP02_" + name.replace(" ", "_").replace("-", "_"))
            row = {"variant": name, "run_id": run["run_id"], "val_NDCG@3": run["val_ndcg"], "test_NDCG@3": run["test_ndcg"],
                   "test_MAE": run["other_metrics"]["test_MAE"]}
        row |= {k + "_vs_full": v for k, v in paired_test(s.Y[s.test], P[s.test], full[s.test]).items() if k != "n"}
        rows.append(row)
    save_csv(pd.DataFrame(rows), "EXP02_ablation_summary.csv")


if __name__ == "__main__":
    main()
