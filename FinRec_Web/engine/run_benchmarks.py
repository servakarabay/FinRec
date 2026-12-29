"""Coursework models on the common protocol and the final-engine report:  python run_benchmarks.py
Run after run_pipeline.py. Needs requirements-benchmarks.txt."""
import json

import numpy as np
import pandas as pd

from finrec import benchmarks as B
from finrec import config as C
from finrec import data_preprocessing as D
from finrec import evaluation as E
from finrec import experiments as X
from finrec import models as M
from finrec.financial_scoring import ReferenceScorer
from finrec.recommendation_engine import FinRecEngine

S = M.S
OUT = C.OUTPUTS


def save(df, name):
    df.to_csv(OUT / name, index=False, float_format="%.6g", encoding="utf-8-sig")
    print(f"  {name}: {len(df)} rows")


def main():
    p = D.build_profiles()
    labels = D.original_labels(p)
    s = X.Setup(p, labels, ReferenceScorer.load(C.ARTIFACTS / "reference_scorer.json"))
    settings = json.loads((C.ARTIFACTS / "engine_settings.json").read_text())
    knn = M.FeatureKNN(**settings["knn"]).fit(s.X[s.train], s.Y[s.train], s.peer[s.train])
    _, fm = X.tune_fm(s)
    _, _, _, A, H = X.compare_models(s, knn, fm)

    print("1. HW3 under its own random split (reproduction)")
    rep = B.reproduce_hw3(D.load_ratings())
    reported = {"HW3 user-kNN (cosine)": (1.3993, 1.2053), "HW3 user-kNN (Pearson)": (1.3896, 1.1724),
                "HW3 SVD": (1.1665, 0.9570), "HW3 NMF": (1.2914, 1.0056)}
    rep["reported_RMSE"] = rep.model.map(lambda m: reported[m][0])
    rep["reported_MAE"] = rep.model.map(lambda m: reported[m][1])
    save(rep, "14_hw3_original_protocol_reproduction.csv")

    print("2. Common temporal protocol")
    hw3 = B.hw3_on_common_protocol(s)
    grid, graph, chosen, isolated = B.tune_graph(s)
    save(grid.sort_values(["model", "NDCG@3"], ascending=[True, False]), "15_graph_validation_grid.csv")
    print("  chosen:", chosen, "isolated companies:", isolated)
    mean = np.nanmean(s.Y[s.train], axis=0)
    raw = {("A_current_ratios", k): v for k, v in A.items()}
    raw |= {("B_history_only", k): v for k, v in {**H, **hw3, **graph}.items()}
    rows = []
    for (scen, name), P in raw.items():
        fresh = name in hw3 or name in graph
        for split, mask in (("validation", s.val), ("test", s.test)):
            if not np.isfinite(P[mask]).any():
                continue
            F = np.where(np.isfinite(P), P, mean)
            r = E.evaluate(s.Y[mask], F[mask], name, scenario=scen, split=split)
            r.pop("coverage")
            un = E.evaluate(s.Y[mask & s.unseen], F[mask & s.unseen], name)
            full = np.isfinite(s.Y).all(1) & mask
            r |= {"unseen_company_NDCG@1": un["NDCG@1"], "unseen_company_NDCG@3": un["NDCG@3"],
                  "unseen_company_MAE": un["MAE"], "n_unseen_ranked": un["n_ranked_profiles"],
                  "company_specific_for_unseen": scen[0] == "A" and name not in ("Global mean", "Strategy mean", "HW4 FM (saved)"),
                  "run_type": "re-run on common protocol" if fresh else
                  "saved coursework predictions" if "(saved)" in name else "engine pipeline",
                  **B.recommendation_profile(F[full])}
            rows.append(r)
    res = pd.DataFrame(rows)
    save(res, "16_all_models_common_protocol.csv")

    print("3. Base scoring model and final engine, reported separately")
    engine = FinRecEngine.load()
    prio, suit = np.full_like(s.X, np.nan), np.full_like(s.X, np.nan)
    for i in np.where(s.val | s.test)[0]:
        for x in engine.recommend_existing_company(p.company_id[i], int(p.fiscal_year[i]))["recommendations"]:
            j = S.index(x["strategy_id"])
            prio[i, j] = np.nan if x["priority_score"] is None else x["priority_score"]
            suit[i, j] = np.nan if x["suitability_rating"] is None else x["suitability_rating"]
    base = A["Rule v2 (continuous)"]
    rows, ranked = [], np.isfinite(prio).all(1)
    keep = ["n_ranked_profiles", "NDCG@1", "NDCG@2", "NDCG@3", "Precision@1", "Top1_accuracy"]
    for split, mask in (("validation", s.val), ("test", s.test)):
        for group, g in (("companies the engine ranks completely", mask & ranked),
                         ("same, unseen companies only", mask & ranked & s.unseen)):
            for name, P, T in (("Base scoring model (rule v2)", base, base),
                               ("Final engine (priority order)", prio, suit)):
                r = E.evaluate(s.Y[g], P[g], name)
                rows.append({"split": split, "group": group, "output": name, **{k: r[k] for k in keep},
                             "MAE_of_suitability_1_5": E.rating_metrics(s.Y[g], T[g])["MAE"],
                             **B.recommendation_profile(P[g & np.isfinite(s.Y).all(1)])})
    save(pd.DataFrame(rows), "17_base_model_vs_final_engine.csv")
    full = s.test & np.isfinite(s.Y).all(1)
    d, lo, hi = E.paired_bootstrap(s.Y[s.test & ranked], base[s.test & ranked], prio[s.test & ranked])
    print(f"  test profiles fully labelled {full.sum()}, ranked completely {(full & ranked).sum()}; "
          f"base minus engine NDCG@3 {d:.4f} [{lo:.4f}, {hi:.4f}]")
    boot = [{"model_a": "Base scoring model (rule v2)", "model_b": "Final engine (priority order)",
             "difference": d, "ci95_low": lo, "ci95_high": hi}]
    ref = H["Persistence (frozen at 2023)"]
    for name, P in {**hw3, **graph}.items():
        F = np.where(np.isfinite(P), P, mean)
        a, b, c = E.paired_bootstrap(s.Y[s.test], F[s.test], ref[s.test])
        boot.append({"model_a": name, "model_b": "Persistence (frozen at 2023)", "difference": a, "ci95_low": b, "ci95_high": c})
    save(pd.DataFrame(boot).assign(metric="NDCG@3", split="test"), "18_benchmark_bootstrap.csv")
    t = res[res.split == "test"].sort_values(["scenario", "NDCG@3"], ascending=[True, False])
    print(t[["scenario", "model", "MAE", "RMSE", "NDCG@1", "NDCG@3", "Top1_accuracy", "unseen_company_NDCG@3",
             "top1_share_S2", "top1_share_S3", "top1_share_S4", "ranking_entropy", "between_company_sd"]].round(3).to_string())


if __name__ == "__main__":
    main()
