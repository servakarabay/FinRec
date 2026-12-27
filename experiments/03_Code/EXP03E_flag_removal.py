"""EXP03E - How much each model changes when flagged firms leave the training graph, and how stable it is.

Flags use training years only (see EXP04B): invalid = a rating computed from an invalid ratio; spv = sukuk vehicle with
structural leverage; renamed = one company filed under two IDs; weak_equity = zero, negative or below 1% of assets.
Every arm retrains with the settings already chosen on FY2024. All arms are scored on the same unflagged test firms,
because a removed firm loses its history and its own score would only show that. The random-firm arm removes equally many
unflagged firms and scores only firms that stayed, so it is the control for a flag effect. The firm-year arms delete a
share of all training firm-years and score every unflagged firm: they measure robustness to lost history."""
import copy
import json
from collections import defaultdict

import numpy as np
import pandas as pd

import common
from BASE06_history import history_scores
from DATA02_temporal_split import load_setup, training_matrix, with_fallback
from EVAL01_ranking_metrics import SCENARIO, per_profile
from EXP01_two_stage import profile_scores, strategy_data, val_ndcg
from EXP03B_p3alpha_rp3beta import walk_scores
from EXP03C_lightgcn import train as lightgcn
from EXP03D_comparison import paired
from finrec import benchmarks as B
from graph_common import positives, to_profiles
from twostage import NeuMF, TwoTower, fit

SEEDS = (1,) if common.SMOKE else (1, 2, 3)


def flags(s) -> dict:
    """Flag name -> set of company IDs, from training years only."""
    p, tr = s.p, s.train
    links = pd.read_csv(common.ROOT / "data/external/company_links.csv")
    inv = s.labels[s.labels.label_invalid & (s.labels.fiscal_year <= 2023)]
    return {"invalid": set(inv.company_id), "spv": set(p.company_id[tr & (p.peer_class == "spv")]),
            "renamed": set(links.company_id), "weak_equity": set(p.company_id[tr & (p.negative_equity | p.thin_equity)])}


def settings():
    """Hyperparameters chosen on validation by the earlier runs; the newest run of each model wins."""
    out = {}
    for r in common.read_registry():
        if r["status"] == "executed" and r["parameters"].startswith("{") and r["test_ndcg"]:
            out[r["model"]] = json.loads(r["parameters"])
    return out


def factorization(s, kind, params, seed):
    import surprise
    from surprise import Dataset, Reader
    ids, M = training_matrix(s)
    i, j = np.where(np.isfinite(M))
    long = pd.DataFrame({"u": ids[i], "i": np.array(common.S)[j], "r": M[i, j]})
    m = getattr(surprise, kind)(**params, random_state=seed).fit(Dataset.load_from_df(long, Reader(rating_scale=(1, 5))).build_full_trainset())
    return with_fallback(s, B.expand(s, ids, np.array([[m.predict(u, k).est for k in common.S] for u in ids])))


def models(cfg):
    """Model name -> list of functions s -> complete score matrix, one per seed."""
    def walk(name):
        c = cfg[name]
        def f(s):
            ids, n = positives(s)
            return to_profiles(s, ids, n, walk_scores((n > 0).astype(float) if c["edges"] == "binary" else n, c["alpha"], c.get("beta", 0)))
        return [f]

    def rwr(s):
        c = cfg["Random walk with restart"]
        ids, M = training_matrix(s, "mean" if c["graph"].startswith("weighted") else "count")
        return with_fallback(s, B.expand(s, ids, B.random_walk_scores(M, c["restart"], c["popularity_lift"])))

    mf = lambda kind: [lambda s, q=q: factorization(s, kind, cfg[f"{kind}, tuned"], q) for q in SEEDS]
    g = cfg["LightGCN, 1 layers"]
    lgcn = lambda q: lambda s: lightgcn(s, *positives(s), 1, g["edges"], g["l2"], q)[2]
    t, n = cfg["Two-tower retriever only"], cfg["Two-tower + NeuMF, C=3"]

    def main(q):
        def f(s):
            data, ev = strategy_data(s), val_ndcg(s)
            r = fit(TwoTower, data, ev, t["dim"], t["weight_decay"], q)
            return profile_scores(s, fit(NeuMF, data, ev, n["dim"], n["weight_decay"], q, r, 3))
        return f

    return {"Company history": [lambda s: history_scores(s, cfg["Company history"]["gamma"])], 
            "NMF": mf("NMF"), "SVD": mf("SVD"), "Random walk with restart": [rwr],
            "P3alpha": walk("P3alpha"), "RP3beta": walk("RP3beta"), "LightGCN, 1 layer": [lgcn(q) for q in SEEDS],
            "Two-tower + NeuMF": [main(q) for q in SEEDS]}


def arms(s, F):
    """Arm name -> list of altered copies of the setup. Validation and test labels are never altered."""
    company = pd.Series(s.company)
    union = set().union(*F.values())

    def drop(ids):
        x = copy.copy(s)
        x.train = s.train & ~company.isin(ids).to_numpy()
        return x

    raw = copy.copy(s)
    raw.Y = np.where(s.train[:, None], s.Y_all, s.Y)
    merged = copy.copy(s)
    links = pd.read_csv(common.ROOT / "data/external/company_links.csv").set_index("company_id").current_company_id
    merged.company = company.map(links).fillna(company).to_numpy()
    out = {"reference": [s], "labels not cleaned": [raw], "renamed firms merged": [merged]}
    out |= {f"without {k}": [drop(v)] for k, v in F.items()}
    out["without all flagged"] = [drop(union)]
    clean = np.array(sorted(set(s.company[s.train]) - union))
    n = len(union & set(s.company[s.train]))
    out[f"random: {n} unflagged firms"] = [drop(np.random.default_rng(q).choice(clean, n, replace=False)) for q in SEEDS]
    for share in (0.25, 0.5):
        out[f"random: {share:.0%} of firm-years"] = []
        for q in SEEDS:
            x = copy.copy(s)
            x.train = s.train & (np.random.default_rng(q).random(len(s.train)) >= share)
            out[f"random: {share:.0%} of firm-years"].append(x)
    return out


def main():
    s = load_setup()
    F = flags(s)
    union = set().union(*F.values())
    keep = s.test & ~pd.Series(s.company).isin(union).to_numpy()
    full = np.isfinite(s.Y[s.test]).all(1)
    unflagged = keep[s.test][full]
    had = pd.Series(s.company[s.test][full]).isin(set(s.company[s.train])).to_numpy()
    A, M = arms(s, F), models(settings())
    if common.SMOKE:
        A = {k: v for k, v in A.items() if k in ("reference", "without all flagged")}
    rows, ref = [], {}
    in_train = set(s.company[s.train])
    for name, runs in M.items():
        with common.start_run("EXP03E", __file__, f"Flag removal: {name}", {"arms": len(A), "test_firms": int(unflagged.sum())},
                              seed=",".join(map(str, SEEDS)) if len(runs) > 1 else "", scenario=SCENARIO["B"],
                              notes="settings fixed at the values chosen on FY2024; scored on test firms without any flag") as run:
            for arm, setups in A.items():
                parts, tops = [], []
                for k, x in enumerate(setups):
                    for f in ([runs[k % len(runs)]] if len(setups) > 1 else runs):          # pair data draw k with seed k
                        P = f(x)[s.test]
                        v = per_profile(s.Y[s.test], P)["NDCG@3"]
                        if arm.endswith("unflagged firms"):
                            v[~pd.Series(s.company[s.test][full]).isin(set(x.company[x.train])).to_numpy() & had] = np.nan
                        parts.append(v)
                        tops.append(np.argsort(-P[full], 1, kind="stable"))
                t = np.nanmean(parts, 0)
                if arm == "reference":
                    ref[name] = (t, tops)
                same = np.mean([(o[unflagged] == ref[name][1][i % len(ref[name][1])][unflagged]).all(1).mean() for i, o in enumerate(tops)])
                use = unflagged & np.isfinite(t)                    # a firm removed in every random draw has no value
                diff = t - ref[name][0]
                d = {**paired(diff[use]), "firms_with_history": diff[use & had].mean(), "firms_without_history": diff[use & ~had].mean()} if arm != "reference" else {}
                rows.append({"model": name, "run_id": run["run_id"], "arm": arm, "firms_removed_from_training": len(in_train) - len(set(setups[0].company[setups[0].train])) if "merged" not in arm else 0,
                             "test_firms": int(use.sum()), "test_NDCG@3_unflagged": t[use].mean(), "test_NDCG@3_all": np.nanmean(t), "same_ranking_as_reference": np.nan if arm.endswith("unflagged firms") else same,
                             **{k + "_vs_reference": v for k, v in d.items()}})
            mine = [r for r in rows if r["model"] == name]
            run["test_ndcg"] = round(float(ref[name][0][unflagged].mean()), 6)
            run["other_metrics"] = {r["arm"].replace(":", ""): round(float(r["test_NDCG@3_unflagged"]), 6) for r in mine}
            run["output_path"] = "04_Results/EXP03E_flag_removal.csv"
    d = pd.DataFrame(rows)
    common.save_csv(d, "EXP03E_flag_removal.csv")
    print({k: len(v & in_train) for k, v in F.items()}, "union", len(union & in_train), "unflagged test", unflagged.sum())
    print(d.drop(columns=["run_id"]).round(4).to_string())


if __name__ == "__main__":
    main()
