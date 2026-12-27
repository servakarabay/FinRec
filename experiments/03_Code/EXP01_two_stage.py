"""EXP01 - Two-stage recommendation, adapted to the FinRec catalog. NOT the official 200-to-10 task.

EXP01A  Real catalog: three strategies and the project labels. Stage 1 keeps C of 3, stage 2 orders them (Top-3).
EXP01B  Expanded catalog: the V4 technical sub-strategies. The target is their rule-derived state in the FY2025
        filings (DATA03). It is a diagnostic state, not a relevance label, and its scores are not comparable with EXP01A.
        B6 = six sub-strategies with states since FY2020; B11 = all eleven, five of which have fewer than 80 training states."""
import json
import time

import numpy as np
import pandas as pd

import common
from BASE03_itemknn import item_scores
from BASE04_easer import ease_weights
from DATA02_temporal_split import load_setup
from DATA03_expanded_catalog import STATES, SUB
from EVAL01_ranking_metrics import SCENARIO, bootstrap_ci, per_profile, score_run
from EXP03B_p3alpha_rp3beta import walk_scores
from EXP03D_comparison import paired
from twostage import SEEDS, YEARS, Data, NeuMF, TwoTower, tune

B = SCENARIO["B"]
SIX = ["S2.1", "S2.3", "S2.4", "S3.1", "S3.2", "S4.4"]
TARGET = "B-expanded: sub-strategy states up to FY2023; target = V4 rule state in the filed year (not a relevance label)"


# ------------------------------------------------------------------ EXP01A: the three strategies
def strategy_data(s, features=False, history="sequence"):
    firms = np.unique(s.company)
    fi, yi = np.searchsorted(firms, s.company), s.p.fiscal_year.to_numpy() - 2020
    H = np.full((len(firms), 6, 3), np.nan)
    H[fi, yi] = np.where((s.train | s.val | s.test)[:, None], s.Y, np.nan)
    d = Data(firms, H / 5, 2 ** H - 1, history=history)
    if features:                                # H2 only: past ratios, size, peer class and sector
        V = s.V[["S2", "S3", "S4", "turnover"]].to_numpy(float) / 100
        size = np.log10(s.p.total_assets.clip(lower=1).to_numpy(float)) / 10
        x = np.column_stack([np.nan_to_num(V), np.isfinite(V), np.nan_to_num(size), s.p.negative_equity.astype(float)])
        d.F = np.zeros((len(firms), 6, x.shape[1]))
        d.F[fi, yi] = x
        static = pd.get_dummies(s.p.set_index(fi)[["peer_class", "sector_group"]].groupby(level=0).first()).to_numpy(float)
        d.static = static
    d.where = (fi, s.p.fiscal_year.to_numpy())
    return d


def profile_scores(s, m):
    return m.scores(*m.data.where)


def val_ndcg(s):
    return lambda m: per_profile(s.Y[s.val], m.scores(*(x[s.val] for x in m.data.where)))["NDCG@3"].mean()


def register(s, name, fits, setting, rows, eid, source, params, scenario=B, stage="", notes=""):
    """One registry row per seed. Returns the run IDs and the per-firm test values, averaged over seeds."""
    ids, test, val = [], [], []
    slug = f"{eid}_{name}".lower().replace(" ", "_").replace(",", "").replace("=", "").replace("+", "plus")
    for q, m in fits.items():
        with common.start_run(eid, source, name, {**params, "dim": setting[0], "weight_decay": setting[1]}, seed=q, scenario=scenario, notes=notes) as run:
            t = time.time()
            P = profile_scores(s, m)
            chain = [m] + ([m.stage1] if m.stage1 is not None else [])
            run["other_metrics"] = {"best_epoch": m.epoch, "train_seconds": round(sum(x.seconds for x in chain), 2),
                                    "parameters": sum(x.parameters for x in chain),
                                    "score_ms_per_1000_firms": round(1e6 * (time.time() - t) / len(P), 2)}
            score_run(run, s, P)
            run["output_path"] = common.save_predictions(s, P, f"{slug}_seed{q}")
        ids.append(run["run_id"])
        test.append(per_profile(s.Y[s.test], P[s.test]))
        val.append(run["val_ndcg"])
    n = np.mean([x["NDCG@3"] for x in test], 0)
    lo, hi = bootstrap_ci(n)
    rows.append({"model": name, "run_ids": " ".join(ids), "seeds": len(ids), "val_NDCG@3": np.mean(val), "test_NDCG@3": n.mean(),
                 "test_sd_over_seeds": np.std([x["NDCG@3"].mean() for x in test], ddof=1) if len(test) > 1 else np.nan,
                 "ci95_low": lo, "ci95_high": hi, "test_Recall@1": np.mean([np.nanmean(x["Recall@1"]) for x in test]),
                 "test_Recall@2": np.mean([np.nanmean(x["Recall@2"]) for x in test]),
                 "test_MRR@3": np.mean([np.nanmean(x["MRR@3"]) for x in test]), "parameters": sum(x.parameters for x in chain),
                 "train_seconds_per_seed": np.mean([x.seconds + (x.stage1.seconds if x.stage1 is not None else 0) for x in fits.values()])})
    return n


def two_stage(s, features=False, history="sequence", cs=(3, 2)):
    """Tune the retriever, then one re-ranker per candidate size."""
    data, ev = strategy_data(s, features, history), val_ndcg(s)
    r, g1, grid = tune(TwoTower, data, ev)
    out = {"retriever": (r, g1)}
    for c in cs:
        m, g2, more = tune(NeuMF, data, ev, r, c)
        out[c] = (m, g2)
        grid += [{**x, "candidates": c} for x in more]
    return out, grid


def run_a(s):
    fits, grid = two_stage(s)
    common.save_csv(pd.DataFrame(grid), "EXP01A_validation_grid.csv")
    rows, per = [], {}
    info = {"catalog": 3, "history": "sequence"}
    per["retriever"] = register(s, "Two-tower retriever only", *fits["retriever"], rows, "EXP01", __file__, info)
    for c in (3, 2):
        per[c] = register(s, f"Two-tower + NeuMF, C={c}", *fits[c], rows, "EXP01", __file__, {**info, "candidates": c})
    d = pd.DataFrame(rows)
    d["main_model"] = d.model == "Two-tower + NeuMF, C=3"
    common.save_csv(d, "EXP01A_two_stage_top3.csv")
    print(d.drop(columns="run_ids").to_string())


# ------------------------------------------------------------------ EXP01B: the expanded catalog
def rank_metrics(G, P, draws=20, k=3):
    """NDCG@3, Recall@3, MRR@3 per firm over labelled items; ties are broken at random and averaged over draws."""
    rng, out = np.random.default_rng(common.SEED), []
    P = np.where(np.isfinite(G), P, -np.inf)
    g0, disc = np.nan_to_num(G), 1 / np.log2(np.arange(2, k + 2))
    ideal = (np.sort(g0, 1)[:, ::-1][:, :k] * disc).sum(1)
    n = (g0 > 0).sum(1)
    for _ in range(draws):
        o = np.lexsort((rng.random(P.shape), -P), axis=1)[:, :k]
        g = np.take_along_axis(g0, o, 1)
        hit = g > 0
        out.append([(g * disc).sum(1) / ideal, hit.sum(1) / np.minimum(n, k), np.where(hit.any(1), 1 / (hit.argmax(1) + 1), 0)])
    first = [np.bincount(o[:, j], minlength=G.shape[1]) for j in range(k)]
    return dict(zip(("NDCG@3", "Recall@3", "MRR@3"), np.mean(out, 0))), o


def catalog_quality(top, items):
    """Coverage: items that appear in some Top-3. Diversity: share of item pairs in a list with different parents."""
    parent = np.array([i[:2] for i in items])[top]
    pairs = [(0, 1), (0, 2), (1, 2)]
    share = np.bincount(top.ravel(), minlength=len(items)) / top.size
    return {"coverage": float((share > 0).mean()), "diversity": float(np.mean([parent[:, a] != parent[:, b] for a, b in pairs])), "max_item_share": float(share.max())}


def expanded_data(items):
    d = pd.read_csv(STATES).query("sub_strategy_id in @items")
    firms = np.unique(d.company_id)
    H = np.full((len(firms), 6, len(items)), np.nan)
    H[np.searchsorted(firms, d.company_id), d.fiscal_year - 2020, [items.index(x) for x in d.sub_strategy_id]] = d.state
    parent = pd.get_dummies([i[:2] for i in items]).to_numpy(float)
    return Data(firms, H / 2, 2 ** H - 1, item_info=np.concatenate([np.eye(len(items)), parent], 1))


def baselines(data, G_val, fv):
    """The simple models on the same matrix, each tuned on FY2024. Firms without a positive history get popularity."""
    H = data.H[:, :4]
    pop = np.nanmean(H, axis=(0, 1))
    w = lambda g: np.maximum(g, 1e-4) ** np.arange(3, -1, -1)[None, :, None] * np.isfinite(H)
    count = np.nansum(H > 0, 1).astype(float)
    fill = lambda P: np.where(count.sum(1, keepdims=True) > 0, P, 0) + 1e-9 * pop
    hist = lambda g: np.where(w(g).sum(1) > 0, (np.nan_to_num(H) * w(g)).sum(1) / np.maximum(w(g).sum(1), 1e-12), pop) + 1e-9 * pop
    grid = {"MostPopular": {"-": np.tile(pop, (len(H), 1))},
            "Company history": {f"gamma={g}": hist(g) for g in (0, .1, .25, .5, .75, 1)},
            "ItemKNN": {f"k={k}, shrink={h}": fill(item_scores(count, k, h)) for k in (1, 2, 3, 5) for h in (0, 10, 100)},
            "EASE^R": {f"lambda={l}": fill(count @ ease_weights(count, l)) for l in (.1, 1, 10, 100, 1000)},
            "RP3beta": {f"alpha={a}, beta={b}": fill(walk_scores(count, a, b)) for a in (.5, 1, 2) for b in (0, .25, .5, 1)}}
    out = {}
    for name, g in grid.items():
        v = {k: rank_metrics(G_val, P[fv])[0]["NDCG@3"].mean() for k, P in g.items()}
        k = max(v, key=v.get)
        out[name] = (k, v[k], g[k])
    return out


def run_b(tag, items, c):
    data = expanded_data(items)
    pick = lambda y: np.where(np.isfinite(data.G[:, y]).all(1) & (np.nan_to_num(data.G[:, y]).sum(1) > 0))[0]
    fv, ft = pick(4), pick(5)
    Gv, Gt = data.G[fv, 4], data.G[ft, 5]
    ev = lambda m: rank_metrics(Gv, m.scores(fv, np.full(len(fv), 2024)), draws=1)[0]["NDCG@3"].mean()
    r, g1, grid = tune(TwoTower, data, ev)
    m, g2, more = tune(NeuMF, data, ev, r, c)
    common.save_csv(pd.DataFrame(grid + [{**x, "candidates": c} for x in more]), f"EXP01B_{tag}_validation_grid.csv")
    models = {k: ("", v[0], v[1], [v[2][ft]]) for k, v in baselines(data, Gv, fv).items()}
    for name, fits, g in (("Two-tower retriever only", r, g1), (f"Two-tower + NeuMF, C={c}", m, g2)):
        models[name] = ("1,2,3"[:2 * len(SEEDS) - 1], f"dim={g[0]}, weight_decay={g[1]}", np.mean([x.val for x in fits.values()]),
                        [x.scores(ft, np.full(len(ft), 2025)) for x in fits.values()])
    recall_c = [np.mean([(np.nan_to_num(Gt) > 0)[i][np.argsort(-P[i])[:c]].sum() / min(c, (np.nan_to_num(Gt[i]) > 0).sum()) for i in range(len(ft))])
                for P in models["Two-tower retriever only"][3]]
    rows, per = [], {}
    best = max((k for k in models if "tower" not in k), key=lambda k: models[k][2])
    for name, (seeds, setting, v, Ps) in models.items():
        with common.start_run("EXP01", __file__, f"{tag}: {name}", {"setting": setting, "items": len(items)}, seed=seeds, scenario=TARGET,
                              notes="adapted experiment on a rule-derived target; not comparable with S2/S3/S4 scores") as run:
            res = [rank_metrics(Gt, P) for P in Ps]
            n = np.mean([x[0]["NDCG@3"] for x in res], 0)
            lo, hi = bootstrap_ci(n)
            q = pd.DataFrame([catalog_quality(o, items) for _, o in res]).mean().to_dict()
            extra = {"test_Recall@3": np.mean([x[0]["Recall@3"].mean() for x in res]), "test_MRR@3": np.mean([x[0]["MRR@3"].mean() for x in res]), **q}
            if "tower" in name:
                extra |= {f"retrieval_Recall@{c}": np.mean(recall_c)}
            run.update(k=3, val_ndcg=round(float(v), 6), test_ndcg=round(float(n.mean()), 6), test_ndcg_ci95_low=round(float(lo), 6),
                       test_ndcg_ci95_high=round(float(hi), 6), test_mrr=round(float(extra["test_MRR@3"]), 6), other_metrics={**extra, "test_firms": len(ft)})
            run["output_path"] = f"04_Results/EXP01B_{tag}_expanded_catalog.csv"
        per[name] = n
        rows.append({"model": name, "run_id": run["run_id"], "setting": setting, "val_NDCG@3": v, "test_NDCG@3": n.mean(), "ci95_low": lo, "ci95_high": hi, **extra})
    for x in rows:
        if x["model"] != best:
            x |= {k + "_vs_best_baseline": v for k, v in paired(per[x["model"]] - per[best]).items()}
    d = pd.DataFrame(rows)
    d.insert(1, "best_baseline", d.model == best)
    d["test_firms"] = len(ft)
    common.save_csv(d, f"EXP01B_{tag}_expanded_catalog.csv")
    print(tag, len(fv), len(ft), "\n", d.drop(columns=["run_id"]).to_string())


def main():
    run_a(load_setup())
    run_b("B6", SIX, 4)
    run_b("B11", SUB, 6)


if __name__ == "__main__":
    main()
