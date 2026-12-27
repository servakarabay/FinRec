"""Relative financial vulnerability profile (not a credit rating, not a default probability)."""
from __future__ import annotations

import numpy as np

from . import config as C


def band(v: float, moderate=C.MODERATE_CUT, high=C.HIGH_CUT) -> str:
    if v is None or not np.isfinite(v):
        return "Insufficient information"
    return "High" if v >= high else "Moderate" if v >= moderate else "Low"


def composite(v: dict, negative_equity: bool = False, weights=None,
              moderate=C.MODERATE_CUT, high=C.HIGH_CUT,
              composite_high=C.COMPOSITE_HIGH_CUT) -> tuple[float, str]:
    """Weighted leverage + earnings score. Requires leverage and at least one earnings
    indicator; a missing earnings indicator passes its weight to the other one."""
    w = weights or C.COMPOSITE_WEIGHTS
    lev, npm, roa = (v.get(s, np.nan) for s in ("S2", "S3", "S4"))
    earn = [(x, w[s]) for s, x in (("S3", npm), ("S4", roa)) if np.isfinite(x)]
    if not np.isfinite(lev) or not earn:
        return np.nan, "Insufficient information"
    we = sum(a for _, a in earn)
    earnings = sum(x * a for x, a in earn) / we
    score = w["S2"] * lev + (w["S3"] + w["S4"]) * earnings
    earn_high = max(x for x, _ in earn) >= high
    if negative_equity or score >= composite_high or (lev >= high and earn_high):
        return score, "High"
    if score >= moderate or lev >= high or earn_high:
        return score, "Moderate"
    return score, "Low"
