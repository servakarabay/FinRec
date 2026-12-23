"""EXP03D - Graph models against the history-only baselines, on the same 602 test firms.

Same-year ratio models (MAIN01, EXP02) are left out: they use information these models do not have."""
import numpy as np
import pandas as pd

import common
from DATA02_temporal_split import load_setup, with_fallback
from EVAL01_ranking_metrics import SCENARIO, bootstrap_ci, per_profile

HISTORY = SCENARIO["B"]
GRAPH = ("EXP03B", "EXP03C")

N_PERM = 10000


def ndcg(s, P, mask):
    return per_profile(s.Y[mask], P[mask])["NDCG@3"]


def scores(s, row):
    return with_fallback(s, common.load_predictions(s, row["output_path"].split("/")[-1][:-4]))


def paired(d, seed=common.SEED):
    """Paired bootstrap interval and sign-flip p-value of per-firm differences (same method as EVAL02)."""
    lo, hi = bootstrap_ci(d)
    sign = np.random.default_rng(seed).choice([-1.0, 1.0], (N_PERM, len(d)))
    p = (1 + (np.abs((sign * d).mean(1)) >= abs(d.mean()) - 1e-12).sum()) / (N_PERM + 1)
    return {"difference": d.mean(), "ci95_low": lo, "ci95_high": hi, "p_sign_flip": p}


def main():
    s = load_setup()
    with common.start_run("EXP03D", __file__, "Comparison with history-only baselines", {"n_boot": 2000, "n_perm": N_PERM},
                          seed=common.SEED, scenario=HISTORY) as run:
        models = {}
        done = [r for r in common.read_registry() if r["status"] == "executed" and r["scenario"] == HISTORY and r["test_ndcg"]
                and r["experiment_id"].startswith(("BASE", "EXP03")) and r["output_path"].startswith("04_Results/predictions/")]
        for r in done:
            if r["experiment_id"] not in GRAPH:
                P = scores(s, r)
                models[r["model"]] = (r["run_id"], ndcg(s, P, s.val), ndcg(s, P, s.test), r["seed"], "package")
        graph = list({(r["model"], r["seed"]): r for r in done if r["experiment_id"] in GRAPH}.values())    # latest run per seed
        for name in dict.fromkeys(r["model"] for r in graph):
            rs = [r for r in graph if r["model"] == name]
            Q = [scores(s, r) for r in rs]
            models[name] = (" ".join(r["run_id"] for r in rs), np.mean([ndcg(s, P, s.val) for P in Q], axis=0),
                            np.mean([ndcg(s, P, s.test) for P in Q], axis=0), ",".join(r["seed"] for r in rs), "graph")
        base = max((k for k in models if models[k][4] == "package" and "walk" not in k.lower()), key=lambda k: models[k][1].mean())
        full = s.test & np.isfinite(s.Y).all(1)
        years = pd.Series(s.company).map(pd.Series(s.company[s.train]).value_counts()).fillna(0).to_numpy()[full]
        groups = {"no history": years == 0, "1-2 years": (years > 0) & (years <= 2), "3-4 years": years >= 3}
        rows, gains = [], []
        for name, (ids, v, t, seed, origin) in models.items():
            lo, hi = bootstrap_ci(t)
            rows.append({"model": name, "run_ids": ids, "seeds": seed, "origin": origin, "val_NDCG@3": v.mean(), "test_NDCG@3": t.mean(),
                         "test_ci95_low": lo, "test_ci95_high": hi, "best_baseline": base,
                         **({} if name == base else {k + "_vs_best": x for k, x in paired(t - models[base][2]).items()})})
            if origin == "graph":
                gains += [{"model": name, "group": g, "n": int(m.sum()), "test_NDCG@3": t[m].mean(), "gain_vs_best_baseline": (t - models[base][2])[m].mean()}
                          for g, m in groups.items()]
        run["other_metrics"] = {"best_baseline_on_validation": base, "baseline_run": models[base][0], "test_firms": int(full.sum())}
        common.save_csv(pd.DataFrame(gains), "EXP03D_gains_by_group.csv")
        d = pd.DataFrame(rows).sort_values("test_NDCG@3", ascending=False)
        run["output_path"] = common.save_csv(d, "EXP03D_history_only_comparison.csv")
    print(d.drop(columns=["seeds", "best_baseline"]).to_string())


if __name__ == "__main__":
    main()
