"""Liquidity assessment. Reported next to the ranking, never mixed into it.

Liquidity ratios need current assets, which come from collected KAP filings or user input.
Companies without a usable filing stay "Not assessed"; nothing is estimated for them."""
from __future__ import annotations

import numpy as np

from . import config as C

NAN = float("nan")
MISSING = ("Current assets are not available for this company and year, so current, quick and cash ratios cannot be computed. "
           "Only the maturity mix of liabilities is shown, which is not a liquidity measure.")


def assess(row, peer_compare) -> dict:
    if row["peer_class"] in ("bank", "finance", "insurance"):
        return {"status": "not_applicable", "level": "Not assessed", "ratios": {}, "maturity_mix": [],
                "message": "Financial institutions do not classify balance sheets by current and non-current items; use regulatory liquidity ratios."}
    it, st = row.get("items") or {}, row.get("short_term_liabilities", NAN)
    mix = [x for x in peer_compare["indicators"] if x["indicator"] in ("short_term_share", "short_term_liabilities_to_assets")]
    ca = it.get("current_assets", NAN)
    if not (np.isfinite(ca) and st > 0):
        return {"status": "insufficient_data", "level": "Not assessed", "ratios": {}, "maturity_mix": mix,
                "message": MISSING, "required_fields": ["current_assets", "short_term_liabilities"]}
    cash, inv, cfo = (it.get(k, NAN) for k in ("cash", "inventories", "operating_cash_flow"))
    r = {"current_ratio": ca / st, "quick_ratio": (ca - inv) / st, "cash_ratio": cash / st,
         "working_capital": ca - st, "operating_cash_flow_to_short_term_liabilities": cfo / st}
    lo, hi = C.CURRENT_RATIO_CUTS
    level = "High" if r["current_ratio"] < lo else "Moderate" if r["current_ratio"] < hi else "Low"
    msg = {"High": "Short-term liabilities exceed current assets.",
           "Moderate": "Current assets cover short-term liabilities with a limited margin.",
           "Low": "Current assets cover short-term liabilities comfortably."}[level]
    if np.isfinite(r["quick_ratio"]) and r["quick_ratio"] < lo <= r["current_ratio"]:
        msg += " Coverage depends on selling inventory."
    if cfo < 0:
        msg += " Operating cash flow was negative in the year."
    return {"status": "assessed", "level": level, "ratios": r, "maturity_mix": mix, "message": msg,
            "basis": f"Conventional cut-offs (current ratio below {lo:g} / below {hi:g}); not calibrated on sector or outcome data."}
