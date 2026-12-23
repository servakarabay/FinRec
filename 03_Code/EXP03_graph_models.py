"""EXP03 - Graph models on the company-strategy graph: random walk with restart and DeepWalk.

The code is finrec.benchmarks from FinRec V4, reused as is. EXP03A to EXP03D hold the
graph statistics, P3alpha, RP3beta, LightGCN and the comparison. The effect of removing flags is pending."""
import time

import pandas as pd

from common import load_predictions, save_csv, save_predictions, start_run
from DATA02_temporal_split import load_setup, training_matrix, with_fallback
from EVAL01_ranking_metrics import SCENARIO, per_profile, score_run
from EVAL02_statistical_tests import best_baseline
from finrec import benchmarks as B


def graph_components(M):
    """Connected components of the bipartite graph; an isolated company is its own component."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components
    return connected_components(csr_matrix(B.bipartite(M)), directed=False)[0]


def main():
    s = load_setup()
    t = time.time()
    grid, best, chosen, isolated = B.tune_graph(s)
    tuning = round(time.time() - t, 1)
    save_csv(grid.sort_values(["model", "NDCG@3"], ascending=[True, False]), "EXP03_validation_grid.csv")
    base = best_baseline()
    ref = with_fallback(s, load_predictions(s, base["output_path"].split("/")[-1][:-4]))
    years = pd.Series(s.company[s.train]).value_counts()
    history = pd.Series(s.company).map(years).fillna(0).to_numpy()
    groups = {"no training history": history == 0, "1-2 training years": (history > 0) & (history <= 2),
              "3-4 training years": history >= 3}
    comp = {g: graph_components(training_matrix(s, w)[1]) for g, w in
            (("weighted (mean rating)", "mean"), ("binary (years rated >= 4)", "count"))}
    rows = []
    for name, P in best.items():
        c = {k: v for k, v in chosen[name].items()}
        with start_run("EXP03", __file__, name, c, seed="1,2,3" if name == "DeepWalk" else "", scenario=SCENARIO["B"],
                       notes=f"seconds covers scoring only; the shared grid of both models took {tuning} s") as run:
            P = with_fallback(s, P)
            run["other_metrics"] = {"components": comp[c["graph"]], "isolated_companies": isolated[c["graph"]]}
            score_run(run, s, P)
            run["output_path"] = save_predictions(s, P, "EXP03_" + name.split()[0].lower())
            for g, m in groups.items():
                a, b = (per_profile(s.Y[s.test & m], Q[s.test & m])["NDCG@3"] for Q in (P, ref))
                rows.append({"model": name, "run_id": run["run_id"], "group": g, "n": len(a), "NDCG@3": a.mean(),
                             "best_baseline": base["model"], "gain_vs_best_baseline": (a - b).mean()})
    save_csv(pd.DataFrame(rows), "EXP03_gains_by_group.csv")


if __name__ == "__main__":
    main()
