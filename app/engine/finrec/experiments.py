"""All experiments. Hyperparameters and models are selected on 2024 (validation) only;
2025 (test) is scored once for the comparison tables."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import evaluation as E
from . import models as M
from .financial_scoring import ReferenceScorer, suitability
from .risk_assessment import band, composite

S = M.S


class Setup:
    """Shared matrices: need percentiles X, valid original labels Y, split masks."""

    def __init__(self, profiles, labels, scorer):
        self.p, self.labels, self.scorer = profiles, labels, scorer
        self.V = scorer.transform(profiles)
        self.X = self.V[S].to_numpy(float)
        self.Y = M.label_matrix(labels, profiles.user_id)
        self.Y_all = M.label_matrix(labels, profiles.user_id, valid_only=False)
        self.peer = profiles.peer_class.to_numpy()
        self.company = profiles.company_id.to_numpy()
        inr = profiles.in_original_ratings.to_numpy()
        self.train = (profiles.split == "train").to_numpy()
        self.val = (profiles.split == "validation").to_numpy() & inr
        self.test = (profiles.split == "test").to_numpy() & inr
        seen = set(profiles.company_id[self.train])
        self.unseen = ~profiles.company_id.isin(seen).to_numpy()


def select_reference(profiles, labels) -> pd.DataFrame:
    rows, val = [], None
    for mode in ("pooled", "regime"):
        s = Setup(profiles, labels, ReferenceScorer(mode).fit(profiles[profiles.split == "train"]))
        rows.append(E.evaluate(s.Y[s.val], suitability(s.X[s.val]), mode, split="validation"))
    return pd.DataFrame(rows)


def raw_features(s: Setup) -> np.ndarray:
    """Alternative kNN space: asinh-compressed ratios, robust-scaled on training data."""
    p = s.p
    Z = np.arcsinh(np.column_stack([p.debt_to_equity, 5 * p.net_profit_margin, 10 * p.roa]))
    q = np.nanpercentile(Z[s.train], [25, 50, 75], axis=0)
    return 30 * (Z - q[1]) / (q[2] - q[0])


def tune_knn(s: Setup) -> pd.DataFrame:
    rows = []
    for space, X in (("percentile", s.X), ("scaled_ratio", raw_features(s))):
        for k in (5, 10, 20, 40, 80):
            for w in ("distance", "uniform"):
                m = M.FeatureKNN(k, w).fit(X[s.train], s.Y[s.train], s.peer[s.train])
                rows.append(E.evaluate(s.Y[s.val], m.predict(X[s.val], s.peer[s.val]),
                                       "Feature-kNN", space=space, k=k, weighting=w))
    return pd.DataFrame(rows).sort_values("MAE").reset_index(drop=True)


def _long(s, mask, X=None):
    X = s.X if X is None else X
    i, j = np.where(np.isfinite(s.Y) & mask[:, None])
    return M.FactorizationMachine.design(X[i], s.peer[i], j), s.Y[i, j]


def tune_fm(s: Setup):
    rows, best = [], None
    (A, y), (Av, yv) = _long(s, s.train), _long(s, s.val)
    for k in (2, 4, 8):
        for reg in (0.0, 1e-3, 1e-2):
            m = M.FactorizationMachine(k=k, reg=reg).fit(A, y, Av, yv)
            r = E.evaluate(s.Y[s.val], m.predict_matrix(s.X[s.val], s.peer[s.val]),
                           "Feature-FM", k=k, reg=reg)
            rows.append(r)
            if best is None or r["MAE"] < best[0]:
                best = (r["MAE"], m)
    return pd.DataFrame(rows).sort_values("MAE").reset_index(drop=True), best[1]


def saved_predictions(s: Setup) -> dict:
    """Saved predictions of earlier homework models, aligned to the profile matrix."""
    def mat(df, col):
        return (df.pivot(index="user_id", columns="strategy_id", values=col)
                .reindex(index=s.p.user_id, columns=S).clip(1, 5).to_numpy(float))
    fm = pd.read_csv(C.PREVIOUS / "FM_All_Split_Predictions_Raw.csv", encoding="utf-8-sig")
    mf = pd.read_csv(C.PREVIOUS / "Standard_MF_2025_Test_Predictions.csv")
    b = pd.read_excel(C.PREVIOUS / "Serva_2025_BMF_NCF_Recommendation_Analysis.xlsx",
                      sheet_name="2025_Predictions")
    return {"HW4 FM (saved)": mat(fm, "fm_predicted_rating_raw"),
            "HW MF (saved)": mat(mf, "MF_predicted_rating_raw"),
            "Bayesian MF (saved)": mat(b, "BMF_predicted_rating"),
            "GMF (saved)": mat(b, "GMF_predicted_rating"),
            "NeuMF hybrid (saved)": mat(b, "NeuMF_predicted_rating")}


def lagged(s: Setup, max_lag_year=None):
    """Previous-year percentiles and labels. With max_lag_year, use the latest earlier
    year not after it (information set of a model frozen at the end of training)."""
    key = {(c, y): i for i, (c, y) in enumerate(zip(s.company, s.p.fiscal_year))}
    X = np.full_like(s.X, np.nan)
    Y = np.full_like(s.Y, np.nan)
    has = np.zeros(len(X), bool)
    for i, (c, y) in enumerate(zip(s.company, s.p.fiscal_year)):
        j = None
        if max_lag_year is None:
            j = key.get((c, y - 1))
        else:
            for yy in range(min(y - 1, max_lag_year), 2019, -1):
                if (c, yy) in key:
                    j = key[(c, yy)]
                    break
        if j is not None:
            X[i], Y[i], has[i] = s.X[j], s.Y[j], True
    return X, Y, has


def _peer_mean(s):
    """Training strategy means, the fallback for unavailable predictions."""
    return np.nanmean(s.Y[s.train], axis=0)


def compare_models(s: Setup, knn, fm):
    """Common-protocol comparison for scenario A (current ratios) and B (history only)."""
    mean = _peer_mean(s)
    n = len(s.X)
    native = {}

    def fill(P, name):
        native[name] = np.isfinite(P)
        return np.where(np.isfinite(P), P, mean)

    A = {"Global mean": np.full((n, 3), np.nanmean(s.Y[s.train])),
         "Strategy mean": np.tile(mean, (n, 1)),
         "Rule v2 (continuous)": fill(suitability(s.X), "Rule v2 (continuous)"),
         "Rule v2 (quintile)": fill(np.where(np.isfinite(s.X),
                                             np.clip(np.floor(s.X / 20), 0, 4) + 1, np.nan),
                                    "Rule v2 (quintile)"),
         "Feature-kNN": fill(knn.predict(s.X, s.peer), "Feature-kNN"),
         "Feature-FM": fm.predict_matrix(s.X, s.peer)}
    old = saved_predictions(s)
    A["HW4 FM (saved)"] = old["HW4 FM (saved)"]
    A["NeuMF hybrid (saved)"] = old["NeuMF hybrid (saved)"]

    XL, YL, has = lagged(s)
    XF, YF, _ = lagged(s, max(C.TRAIN_YEARS))
    tr = s.train & has
    tune = []
    for a in (0.1, 1, 10, 100):
        r = M.LaggedRidge(a).fit(XL[tr], s.Y[tr])
        tune.append((E.evaluate(s.Y[s.val & has], r.predict(XL[s.val & has]), "r")["MAE"], a, r))
    _, alpha, ridge = min(tune, key=lambda t: t[0])
    lag_knn = []
    for k in (20, 40, 80, 160):
        m = M.FeatureKNN(k, "uniform").fit(XL[tr], s.Y[tr], s.peer[tr])
        P = m.predict(XL[s.val & has], s.peer[s.val & has])
        P = np.where(np.isfinite(P), P, mean)
        lag_knn.append((E.evaluate(s.Y[s.val & has], P, "k")["MAE"], k, m))
    _, lk, lknn = min(lag_knn, key=lambda t: t[0])
    B = {"Strategy mean": np.tile(mean, (n, 1)),
         "Persistence (last year's rating)": fill(YL, "Persistence (last year's rating)"),
         "Persistence (frozen at 2023)": fill(YF, "Persistence (frozen at 2023)"),
         "Shrunk persistence (50% to mean)": 0.5 * fill(YL, "Shrunk persistence (50% to mean)") + 0.5 * mean,
         "Lagged ridge": fill(np.where(has[:, None], ridge.predict(XL), np.nan), "Lagged ridge"),
         "Lagged feature-kNN": fill(lknn.predict(XL, s.peer), "Lagged feature-kNN"),
         "HW MF (saved)": old["HW MF (saved)"], "Bayesian MF (saved)": old["Bayesian MF (saved)"],
         "GMF (saved)": old["GMF (saved)"]}
    rows = []

    def score(Y, name, mask, **meta):
        r = E.evaluate(Y[mask], preds[name][mask], name, **meta)
        lab = np.isfinite(Y[mask])
        r["coverage_without_fallback"] = float(native.get(name, np.isfinite(preds[name]))[mask][lab].mean())
        r.pop("coverage")
        return r

    groups = {"all": np.ones(n, bool), "seen_company": ~s.unseen, "unseen_company": s.unseen}
    for scen, preds in (("A_current_ratios", A), ("B_history_only", B)):
        for name, P in preds.items():
            for split, mask in (("validation", s.val), ("test", s.test)):
                if not np.isfinite(P[mask]).any():
                    continue            # no saved validation predictions exist
                for g, gm in groups.items():
                    if scen[0] == "B" and g != "all":
                        continue
                    rows.append(score(s.Y, name, mask & gm, scenario=scen,
                                           split=split, group=g, labels="valid_v1"))
                rows.append(score(s.Y_all, name, mask, scenario=scen, split=split,
                                       group="all", labels="all_v1_including_invalid"))
                if scen[0] == "B":
                    rows.append(score(s.Y, name, mask & has, scenario=scen,
                                           split=split, group="has_previous_year",
                                           labels="valid_v1"))
    info = {"ridge_alpha": alpha, "lagged_knn_k": lk}
    return pd.DataFrame(rows), ridge, info, A, B


def company_holdout(s: Setup, k, weighting, folds=5) -> pd.DataFrame:
    """Every company is removed from all training rows before its 2025 profile is scored."""
    ids = np.array(sorted(set(s.company)))
    fold = dict(zip(ids, np.random.default_rng(C.SEED).permutation(len(ids)) % folds))
    f = np.array([fold[c] for c in s.company])
    K, R, FM = (np.full_like(s.X, np.nan) for _ in range(3))
    for i in range(folds):
        tr, te = s.train & (f != i), s.test & (f == i)
        sc = ReferenceScorer(s.scorer.mode).fit(s.p[tr])
        idx = np.where(tr | te | (s.val & (f != i)))[0]
        X = np.full_like(s.X, np.nan)
        X[idx] = sc.transform(s.p.iloc[idx])[S].to_numpy(float)
        R[te] = suitability(X[te])
        K[te] = M.FeatureKNN(k, weighting).fit(X[tr], s.Y[tr], s.peer[tr]).predict(X[te], s.peer[te])
        (A, y), (Av, yv) = _long(s, tr, X), _long(s, s.val & (f != i), X)
        FM[te] = M.FactorizationMachine(k=4).fit(A, y, Av, yv).predict_matrix(X[te], s.peer[te])
    mean = _peer_mean(s)
    rows = []
    for name, P in (("Strategy mean", np.tile(mean, (len(s.X), 1))), ("Rule v2 (continuous)", R),
                    ("Feature-kNN", K), ("Feature-FM", FM)):
        P = np.where(np.isfinite(P), P, mean)
        rows.append(E.evaluate(s.Y[s.test], P[s.test], name, protocol="5-fold company holdout",
                               n_companies=int(len(set(s.company[s.test])))))
        m = s.test & s.unseen
        rows.append(E.evaluate(s.Y[m], P[m], name, protocol="companies first seen after 2023",
                               n_companies=int(len(set(s.company[m])))))
    return pd.DataFrame(rows)


def missing_indicator(s: Setup, knn, fm) -> pd.DataFrame:
    """Hide one ratio and estimate that strategy's rating from the other two."""
    rows, mean = [], _peer_mean(s)
    for j, name in enumerate(S):
        for split, mask in (("validation", s.val), ("test", s.test)):
            m = mask & np.isfinite(s.X).all(1) & np.isfinite(s.Y[:, j])
            X = s.X[m].copy()
            X[:, j] = np.nan
            y = s.Y[m, j]
            preds = {"Strategy mean": np.full(m.sum(), mean[j]),
                     "Feature-kNN": knn.predict(X, s.peer[m])[:, j],
                     "Feature-FM": fm.predict_matrix(X, s.peer[m])[:, j]}
            base = np.abs(preds["Strategy mean"] - y).mean()
            for k, v in preds.items():
                mae = np.abs(v - y).mean()
                rows.append({"hidden_indicator": C.INDICATOR[name][0], "strategy_id": name,
                             "split": split, "model": k, "n": int(m.sum()), "MAE": mae,
                             "MAE_reduction_vs_mean": 1 - mae / base})
    return pd.DataFrame(rows)


def predictive_validity(s: Setup) -> pd.DataFrame:
    """Do bands in year t separate reported outcomes in year t+1? Uses realised net loss and
    negative equity, which are not inputs of the year-t score."""
    p = s.p.assign(**{f"V_{k}": s.V[k] for k in S})
    comp = [composite(dict(zip(S, x)), ne) for x, ne in zip(s.X, p.negative_equity)]
    p["V_composite"], p["band_composite"] = [c[0] for c in comp], [c[1] for c in comp]
    p["loss"] = np.where(p.roa.notna(), p.roa < 0, np.nan)
    nxt = p[["company_id", "fiscal_year", "loss", "negative_equity", "roa"]].copy()
    nxt["fiscal_year"] -= 1
    m = p[p.peer_class == "corporate"].merge(nxt, on=["company_id", "fiscal_year"],
                                             suffixes=("", "_next"))
    rows = []
    for period, g in (("2020-2023 to next year", m[m.fiscal_year < 2024]),
                      ("2024 to 2025 (out of reference)", m[m.fiscal_year == 2024])):
        for score, outcome in (("S2", "negative_equity_next"), ("S3", "loss_next"),
                               ("S4", "loss_next"), ("composite", "loss_next"),
                               ("composite", "negative_equity_next")):
            q = g[g[outcome].notna() & ~g.negative_equity] if outcome.startswith("neg") \
                else g[g[outcome].notna()]
            b = q.band_composite if score == "composite" else q[f"V_{score}"].map(band)
            a = E.auc(q[f"V_{score}"], q[outcome].astype(bool))
            for lvl in ("Low", "Moderate", "High"):
                r = q[outcome].astype(float)[b == lvl]
                rows.append({"period": period, "score": score, "outcome_next_year": outcome,
                             "band": lvl, "n": len(r), "events": int(r.sum()),
                             "event_rate": r.mean(), "AUC_of_score": a})
    return pd.DataFrame(rows)


def band_sensitivity(s: Setup, profiles_mask) -> pd.DataFrame:
    """How composite categories in 2025 move under alternative weights, cuts and references."""
    p, X = s.p[profiles_mask], s.X[profiles_mask]
    other = ReferenceScorer("pooled").fit(s.p[s.train]).transform(p)[S].to_numpy(float)
    # Contemporary cross-section: 2025 profiles ranked against each other.
    cont = ReferenceScorer("pooled").fit(p).transform(p)[S].to_numpy(float)
    ne = p.negative_equity.to_numpy()
    def run(X, **k):
        return np.array([composite(dict(zip(S, x)), n, **k)[1] for x, n in zip(X, ne)])
    base = run(X)
    third = {"S2": 1 / 3, "S3": 1 / 3, "S4": 1 / 3}
    alt = {"Baseline (50/25/25, cuts 50/80, regime reference)": base,
           "Equal weights 1/3": run(X, weights=third),
           "Weights 40/30/30": run(X, weights={"S2": .4, "S3": .3, "S4": .3}),
           "Cuts 33/67": run(X, moderate=100 / 3, high=200 / 3),
           "Cuts 40/70": run(X, moderate=40, high=70),
           "Cuts 60/90": run(X, moderate=60, high=90),
           "Pooled 2020-2023 reference": run(other),
           "Contemporary 2025 cross-section": run(cont)}
    rows = []
    for k, v in alt.items():
        ok = (base != "Insufficient information") & (v != "Insufficient information")
        rows.append({"variant": k, **{b: int((v == b).sum()) for b in
                                      ("Low", "Moderate", "High", "Insufficient information")},
                     "same_category_as_baseline": float((v == base)[ok].mean())})
    return pd.DataFrame(rows)
