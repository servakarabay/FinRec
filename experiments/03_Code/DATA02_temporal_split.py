"""DATA02 - Global temporal split by fiscal year, train-only reference and leakage checks."""
import numpy as np
import pandas as pd

from common import PROCESSED, RATINGS_FILE, S, save_csv, start_run
from DATA01_preprocessing import LABELS, PROFILES
from finrec import config as C
from finrec import experiments as X
from finrec.financial_scoring import ReferenceScorer

SPLIT_FILE = PROCESSED / "temporal_split.csv"
SCORER_FILE = PROCESSED / "reference_scorer.json"


def _read():
    return (pd.read_csv(PROFILES, float_precision="round_trip", low_memory=False),
            pd.read_csv(LABELS, float_precision="round_trip"))


def load_setup(scorer=None) -> X.Setup:
    """Matrices and split masks used by every model: need percentiles X, valid labels Y."""
    p, labels = _read()
    split = pd.read_csv(SPLIT_FILE).set_index("user_id").split
    p["split"] = p.user_id.map(split)
    return X.Setup(p, labels, scorer or ReferenceScorer.load(SCORER_FILE))


def training_matrix(s, what="mean", years=C.TRAIN_YEARS):
    """Company x strategy history: mean rating, or number of years with rating >= 4."""
    m = s.train & s.p.fiscal_year.isin(years).to_numpy()
    Y = pd.DataFrame(s.Y[m], columns=S, index=s.company[m])
    g = (Y if what == "mean" else (Y >= 4).astype(float)).groupby(level=0)
    M = g.mean() if what == "mean" else g.sum()
    return M.index.to_numpy(), M.to_numpy(float)


def with_fallback(s, P):
    """Companies without a usable history get the training mean rating per strategy."""
    return np.where(np.isfinite(P), P, np.nanmean(s.Y[s.train], axis=0))


def main():
    with start_run("DATA02", __file__, "Global temporal split") as run:
        p, labels = _read()
        p[["user_id", "company_id", "fiscal_year", "split"]].to_csv(SPLIT_FILE, index=False)
        ReferenceScorer("regime").fit(p[p.split == "train"]).save(SCORER_FILE)
        s = load_setup()
        given = pd.read_csv(RATINGS_FILE, encoding="utf-8-sig").drop_duplicates("user_id").set_index("user_id")
        rated = p[p.in_original_ratings].set_index("user_id")
        years = p.groupby("split").fiscal_year.agg(["min", "max"])
        refit = ReferenceScorer("regime").fit(p[p.fiscal_year <= max(C.TRAIN_YEARS)])
        checks = {
            "train years end before validation year": years.loc["train", "max"] < years.loc["validation", "min"],
            "validation year ends before test year": years.loc["validation", "max"] < years.loc["test", "min"],
            "split equals the split in the ratings file": bool((given.recommended_split == rated.split.reindex(given.index)).all()),
            "no company-year ID in two splits": not p.user_id.duplicated().any(),
            "score reference uses training years only": all(np.array_equal(refit.ref[k], v) for k, v in s.scorer.ref.items()),
        }
        if not all(checks.values()):
            raise AssertionError(checks)
        full = np.isfinite(s.Y).all(1)
        size = {"ratings_" + k: int((labels.recommended_split == k).sum()) for k in ("train", "validation", "test")}
        size |= {"valid_ratings_test": int(np.isfinite(s.Y[s.test]).sum()),
                 "ranked_profiles_validation": int((full & s.val).sum()), "ranked_profiles_test": int((full & s.test).sum()),
                 "ranked_test_companies_unseen_in_train": int((full & s.test & s.unseen).sum())}
        run["other_metrics"] = size | {"leakage_checks_passed": f"{sum(checks.values())}/{len(checks)}"}
        rows = [{"check": k, "value": "pass"} for k in checks] + [{"check": k, "value": v} for k, v in size.items()]
        run["output_path"] = save_csv(pd.DataFrame(rows), "DATA02_split_and_leakage_checks.csv")


if __name__ == "__main__":
    main()
