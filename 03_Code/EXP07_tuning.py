"""EXP07 - Validation-only tuning of the FinRec V4 models (finrec.experiments, reused as is)."""
import pandas as pd

from common import SEED, save_csv, start_run
from DATA02_temporal_split import load_setup
from EVAL01_ranking_metrics import SCENARIO
from finrec import experiments as X


def log(run, grid, start, metric, summary, setting):
    """Before = the first or default setting, after = the best setting on FY2024."""
    after = grid.sort_values(metric, ascending=metric == "MAE").iloc[0]
    run["val_ndcg"] = round(float(after["NDCG@3"]), 6)
    run["k"] = 3
    run["other_metrics"] = {"selected_on": metric, "val_before": round(float(start[metric]), 6), "val_after": round(float(after[metric]), 6)}
    run["parameters"] = {"before": setting(start), "after": setting(after)}
    summary.append({"model": run["model"], "run_id": run["run_id"], "selected_on": f"validation {metric}", "before": setting(start),
                    "after": setting(after), "score_before": start[metric], "score_after": after[metric]})


def main():
    s, summary = load_setup(), []
    with start_run("EXP07", __file__, "Rule v2 reference", scenario=SCENARIO["A"]) as run:
        g = X.select_reference(s.p, s.labels)
        run["output_path"] = save_csv(g, "EXP07_reference_grid.csv")
        log(run, g, g[g.model == "pooled"].iloc[0], "NDCG@3", summary, lambda r: f"{r.model} reference")
    with start_run("EXP07", __file__, "Feature-kNN", scenario=SCENARIO["A"]) as run:
        g = X.tune_knn(s)
        run["output_path"] = save_csv(g, "EXP07_knn_grid.csv")
        first = g[(g.space == "percentile") & (g.k == 20) & (g.weighting == "distance")].iloc[0]      # class default
        log(run, g, first, "MAE", summary, lambda r: f"{r.space}, k={r.k}, {r.weighting}")
    with start_run("EXP07", __file__, "Feature-FM", seed=SEED, scenario=SCENARIO["A"]) as run:
        g, _ = X.tune_fm(s)
        run["output_path"] = save_csv(g, "EXP07_fm_grid.csv")
        first = g[(g.k == 8) & (g.reg == 1e-3)].iloc[0]                                                # class default
        log(run, g, first, "MAE", summary, lambda r: f"factors={r.k}, reg={r.reg}")
    save_csv(pd.DataFrame(summary), "EXP07_tuning_summary.csv")


if __name__ == "__main__":
    main()
