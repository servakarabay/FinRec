"""Rebuild every artifact and output from the original files:  python run_pipeline.py"""
import json
import time

import numpy as np
import pandas as pd

from finrec import config as C
from finrec import data_preprocessing as D
from finrec import evaluation as E
from finrec import experiments as X
from finrec import models as M
from finrec.financial_scoring import ReferenceScorer, score_v1, suitability
from finrec.recommendation_engine import FinRecEngine
from finrec.risk_assessment import band, composite
from finrec.strategy_catalog import CATALOG

S = M.S


def save(df, name, folder=C.OUTPUTS):
    df.to_csv(folder / name, index=False, float_format="%.6g", encoding="utf-8-sig")
    print(f"  {name}: {len(df)} rows")


def main():
    t0 = time.time()
    for d in (C.PROCESSED, C.ARTIFACTS, C.OUTPUTS):
        d.mkdir(parents=True, exist_ok=True)
    print("1. Data")
    p = D.build_profiles()
    labels = D.original_labels(p)
    p.to_csv(C.PROCESSED / "company_year_profiles.csv", index=False)
    save(D.data_quality_summary(p, labels), "01_data_quality_summary.csv")
    raw = D.load_company_scores()
    v1 = score_v1(raw)
    save(pd.DataFrame([{"strategy_id": s, "ratings": int(raw[s].notna().sum()),
                        "mismatches": int(((v1[s] != raw[s]) & raw[s].notna()).sum())}
                       for s in S]), "02_v1_score_reproduction.csv")

    print("2. Reference and scoring")
    ref = X.select_reference(p, labels)
    save(ref, "03_reference_selection_validation.csv")
    mode = ref.sort_values("NDCG@3").model.iloc[-1]
    scorer = ReferenceScorer(mode).fit(p[p.split == "train"])
    scorer.save(C.ARTIFACTS / "reference_scorer.json")
    s = X.Setup(p, labels, scorer)

    print("3. Model selection on 2024, one test pass on 2025")
    gk = X.tune_knn(s)
    save(gk, "04a_knn_validation_grid.csv")
    b = gk[gk.space == "percentile"].iloc[0]
    knn = M.FeatureKNN(int(b.k), b.weighting).fit(s.X[s.train], s.Y[s.train], s.peer[s.train])
    gf, fm = X.tune_fm(s)
    save(gf, "04b_fm_validation_grid.csv")
    comp, ridge, info, A, B = X.compare_models(s, knn, fm)
    save(comp, "05_model_comparison.csv")
    save(X.company_holdout(s, int(b.k), b.weighting), "06_cold_start_evaluation.csv")
    mi = X.missing_indicator(s, knn, fm)
    save(mi, "07_missing_indicator_evaluation.csv")
    q = mi[(mi.split == "validation") & (mi.model == "Feature-kNN")]
    imputable = q[q.MAE_reduction_vs_mean >= 0.20].strategy_id.tolist()
    save(X.predictive_validity(s), "08_next_year_outcome_check.csv")
    save(X.band_sensitivity(s, (p.fiscal_year == C.TEST_YEAR).to_numpy()),
         "09_composite_sensitivity_2025.csv")
    boot, Yt = [], s.Y[s.test]
    for preds, pairs in ((A, [("Rule v2 (continuous)", "Feature-kNN"), ("Rule v2 (continuous)", "Feature-FM"),
                              ("Rule v2 (continuous)", "NeuMF hybrid (saved)"),
                              ("Rule v2 (continuous)", "HW4 FM (saved)"),
                              ("NeuMF hybrid (saved)", "Strategy mean")]),
                         (B, [("Lagged ridge", "Persistence (last year's rating)"),
                              ("Lagged ridge", "Bayesian MF (saved)")])):
        for a, c in pairs:
            d, lo, hi = E.paired_bootstrap(Yt, preds[a][s.test], preds[c][s.test])
            boot.append({"model_a": a, "model_b": c, "metric": "NDCG@3", "split": "test",
                         "mean_difference": d, "ci95_low": lo, "ci95_high": hi})
    save(pd.DataFrame(boot), "10_paired_bootstrap.csv")

    print("4. Artifacts")
    tr = p[s.train].reset_index(drop=True)
    kt = tr[["company_id", "company_name", "fiscal_year", "peer_class", *D.RATIOS]].copy()
    for j, k in enumerate(S):
        kt[f"V_{k}"], kt[f"Y_{k}"] = s.X[s.train][:, j], s.Y[s.train][:, j]
    kt.to_csv(C.ARTIFACTS / "knn_training_profiles.csv", index=False)
    settings = {"scoring_version": C.SCORING_VERSION, "reference_mode": mode,
                "train_years": C.TRAIN_YEARS, "ranking_model": "Rule v2 (fixed training reference)",
                "support_model": "Feature-kNN", "history_only_model": "Lagged ridge",
                "knn": {"k": int(b.k), "weighting": b.weighting},
                "ridge": {"alpha": info["ridge_alpha"], "coef": ridge.coef.tolist()},
                "imputable_strategies": imputable}
    (C.ARTIFACTS / "engine_settings.json").write_text(json.dumps(settings, indent=2))
    (C.OUTPUTS / "strategy_catalog.json").write_text(json.dumps(
        {k: {**v, "actions": [dict(zip(("id", "title", "detail"), a)) for a in v["actions"]]}
         for k, v in CATALOG.items()}, indent=2))

    print("5. Company-level outputs")
    out = p[["user_id", "company_id", "company_name", "fiscal_year", "peer_class", "split", *D.RATIOS,
             "asset_turnover", "negative_equity", "thin_equity"]].copy()
    for j, k in enumerate(S):
        n = C.DIMENSION[k]
        out[f"{n}_score"] = s.X[:, j].round(2)
        out[f"{n}_level"] = [band(x) for x in s.X[:, j]]
        out[f"suitability_v2_{k}"] = suitability(s.X[:, j]).round(3)
        out[f"rating_v1_{k}"] = s.Y_all[:, j]
    c = [composite(dict(zip(S, x)), n) for x, n in zip(s.X, p.negative_equity)]
    out["composite_score"], out["composite_level"] = [round(a, 2) for a, _ in c], [z for _, z in c]
    save(out, "company_vulnerability_scores.csv")
    cmp = []
    for j, k in enumerate(S):
        ok = np.isfinite(s.Y_all[:, j]) & np.isfinite(s.X[:, j])
        a, z = s.Y_all[ok, j], np.clip(np.floor(s.X[ok, j] / 20), 0, 4) + 1
        for grp, m in (("train", s.train[ok]), ("validation", s.val[ok]), ("test", s.test[ok])):
            cmp.append({"strategy_id": k, "split": grp, "n": int(m.sum()),
                        "same_rating": (a == z)[m].mean(), "within_one": (np.abs(a - z) <= 1)[m].mean(),
                        "v2_higher": (z > a)[m].mean(), "v2_lower": (z < a)[m].mean()})
    save(pd.DataFrame(cmp), "11_v1_vs_v2_comparison.csv")

    engine = FinRecEngine.load()
    rows, sim, full = [], [], []
    for r in p[p.fiscal_year == C.TEST_YEAR].itertuples():
        res = engine.recommend_existing_company(r.company_id, C.TEST_YEAR)
        full.append(res)
        for x in res["recommendations"]:
            rows.append({"company_id": r.company_id, "company_name": r.company_name, "fiscal_year": C.TEST_YEAR,
                         "peer_class": r.peer_class, "rank": x["rank"], **{k: x[k] for k in (
                             "strategy_id", "strategy_name", "priority_level", "priority_score", "urgency",
                             "vulnerability_score", "vulnerability_level", "suitability_rating",
                             "suitability_basis", "model_predicted_suitability")},
                         "near_tie_with_next": x.get("near_tie_with_next", False),
                         "reasoning": " ".join(x["reasoning"]),
                         "actions": "; ".join(a["title"] for a in x["actions"]),
                         "warnings": " | ".join(res["data_quality_warnings"])})
        for n, x in enumerate(res["similar_companies"], 1):
            sim.append({"company_id": r.company_id, "company_name": r.company_name, "neighbour_rank": n,
                        **{f"similar_{k}": v for k, v in x.items() if k != "original_ratings"}})
    rec = pd.DataFrame(rows)
    save(rec, "recommendations_2025.csv")
    # Effect of the priority adjustments on agreement with the original ratings.
    pr = (rec.assign(user_id=rec.company_id + "_2025")
          .pivot(index="user_id", columns="strategy_id", values="priority_score")
          .reindex(index=p.user_id[s.test], columns=S).to_numpy(float))
    ok = np.isfinite(pr).all(1)
    save(pd.DataFrame([E.evaluate(Yt[ok], suitability(s.X[s.test][ok]), "Rule v2 before adjustments"),
                       E.evaluate(Yt[ok], suitability(pr[ok]), "Final priority after adjustments and caps")]),
         "13_priority_adjustment_effect.csv")
    save(pd.DataFrame(sim), "similar_companies_2025.csv")
    (C.OUTPUTS / "recommendations_2025.json").write_text(json.dumps(full, ensure_ascii=False))
    print(f"Done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
