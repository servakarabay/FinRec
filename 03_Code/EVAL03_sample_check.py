"""EVAL03 - Why the final engine scores 0.975 in FinRec V4 and 0.969 in MAIN01.

V4 leaves out profiles without a complete priority ranking. MAIN01 keeps them and gives each missing
priority score the neutral value 50. The engine and its scores are the same in both."""
import numpy as np
import pandas as pd

from common import load_predictions, save_csv, start_run
from DATA02_temporal_split import load_setup
from EVAL01_ranking_metrics import SCENARIO, per_profile
from MAIN01_rule_engine import engine_scores


def main():
    s = load_setup()
    with start_run("EVAL03", __file__, "Evaluation sample of the final engine", scenario=SCENARIO["A"],
                   notes="Preliminary evaluation: the treatment of missing priority scores is not final") as run:
        raw = engine_scores(s)[0]
        saved = load_predictions(s, "MAIN01_final_engine")
        if np.nanmax(np.abs(np.where(np.isfinite(raw), raw, 50.0) - saved)[s.test]) > 1e-3:
            raise AssertionError("engine scores differ from the saved MAIN01 scores")
        full = s.test & np.isfinite(s.Y).all(1)
        complete = np.isfinite(raw).all(1)
        rows = []
        for name, m in (("complete priority ranking (V4 sample)", full & complete),
                        ("at least one missing score, set to 50", full & ~complete), ("all labelled profiles (MAIN01 sample)", full)):
            rows.append({"sample": name, "n": int(m.sum()), "test_NDCG@3": per_profile(s.Y[m], saved[m])["NDCG@3"].mean()})
        run["other_metrics"] = {r["sample"]: [r["n"], round(r["test_NDCG@3"], 6)] for r in rows}
        run["output_path"] = save_csv(pd.DataFrame(rows), "EVAL03_sample_check.csv")


if __name__ == "__main__":
    main()
