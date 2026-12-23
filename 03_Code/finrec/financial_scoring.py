"""Suitability scoring.

v1  : exact reproduction of the original 1-5 target ratings (kept for reproducibility).
v2.0: fixed training-reference scoring that also works for a single unseen company.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C


# ---------------------------------------------------------------- v1 (original)
def score_v1(raw: pd.DataFrame) -> pd.DataFrame:
    """rating = floor(5 * (rank - 1) / (n - 1)) + 1, capped at 5, where rank is the
    adverse rank within fiscal year x statement type (all years pooled for holding
    and insurance)."""
    out = pd.DataFrame(index=raw.index)
    group = raw.reference_group
    for s, (col, sign) in C.INDICATOR.items():
        v = (raw[col] * sign).where(group != "no reference")
        g = v.groupby(group)
        pct = (g.rank(method="min") - 1) / (g.transform("count") - 1)
        out[s] = np.floor((5 * pct).round(9)).clip(0, 4) + 1
    return out


# ------------------------------------------------------------------------- v2
def regime(year: int, peer: str, mode: str = "regime") -> str:
    """Accounting regime. Banks, finance companies and insurers did not adopt IAS 29
    with the other companies, so their years are pooled."""
    if mode == "pooled" or peer != "corporate":
        return "all"
    return "ias29" if year >= C.IAS29_START else "nominal"


class ReferenceScorer:
    """Adverse percentile (0-100) of a ratio against a frozen training population."""

    INDICATORS = {"debt_to_equity": 1, "net_profit_margin": -1, "roa": -1,
                  "asset_turnover": -1}

    def __init__(self, mode: str = "regime"):
        self.mode, self.ref = mode, {}

    def fit(self, train: pd.DataFrame) -> "ReferenceScorer":
        t = train[train.peer_class != "spv"]
        reg = [regime(y, c, self.mode) for y, c in zip(t.fiscal_year, t.peer_class)]
        self.ref = {}
        for (c, r), g in t.groupby([t.peer_class, pd.Series(reg, index=t.index)]):
            for col in self.INDICATORS:
                v = np.sort(g[col].dropna().to_numpy(float))
                if len(v):
                    self.ref[f"{c}|{r}|{col}"] = v
        return self

    def reference(self, col, year, peer):
        # SPVs have no peer benchmark of their own; corporate values are informational only.
        peer = "corporate" if peer == "spv" else peer
        return self.ref.get(f"{peer}|{regime(year, peer, self.mode)}|{col}", np.array([]))

    def score(self, col: str, value, year: int, peer: str) -> float:
        ref = self.reference(col, year, peer)
        if value is None or not np.isfinite(value) or len(ref) < 5:
            return np.nan
        lo, hi = np.searchsorted(ref, value, "left"), np.searchsorted(ref, value, "right")
        pct = 100 * (lo + 0.5 * (hi - lo)) / len(ref)
        return float(pct if self.INDICATORS[col] > 0 else 100 - pct)

    def value_at(self, col: str, adverse_pct: float, year: int, peer: str) -> float:
        """Ratio located at an adverse percentile (used for gap-to-threshold messages)."""
        ref = self.reference(col, year, peer)
        if len(ref) < 5:
            return np.nan
        q = adverse_pct if self.INDICATORS[col] > 0 else 100 - adverse_pct
        return float(np.quantile(ref, q / 100))

    def vulnerability(self, row) -> dict:
        """Strategy need scores V (0-100) for one profile, with explicit overrides."""
        y, c = int(row["fiscal_year"]), row["peer_class"]
        v = {s: self.score(col, row[col], y, c) for s, (col, _) in C.INDICATOR.items()}
        if row.get("negative_equity"):
            v["S2"] = 100.0                       # never read negative equity as low leverage
        for s, col in (("S3", "net_profit_margin"), ("S4", "roa")):
            if np.isfinite(v[s]) and row[col] < 0:
                v[s] = max(v[s], C.LOSS_FLOOR)
        v["turnover"] = self.score("asset_turnover", row.get("asset_turnover", np.nan), y, c)
        return v

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        cols = ["fiscal_year", "peer_class", "debt_to_equity", "net_profit_margin", "roa",
                "asset_turnover", "negative_equity"]
        out = [self.vulnerability(r) for r in df[cols].to_dict("records")]
        return pd.DataFrame(out, index=df.index)

    def save(self, path: Path):
        path.write_text(json.dumps({"mode": self.mode, "scoring_version": C.SCORING_VERSION,
                                    "reference": {k: v.tolist() for k, v in self.ref.items()}}))

    @classmethod
    def load(cls, path: Path) -> "ReferenceScorer":
        d = json.loads(path.read_text())
        s = cls(d["mode"])
        s.ref = {k: np.array(v) for k, v in d["reference"].items()}
        return s


def suitability(v):
    """Map need V (0-100) to the 1-5 scale; quintile k of v1 is centred on k."""
    return np.clip(0.5 + np.asarray(v, float) / 20.0, 1.0, 5.0)
