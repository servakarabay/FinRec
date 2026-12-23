"""Company-specific explanations built only from ratios, peers and history."""
from __future__ import annotations

import numpy as np

from . import config as C

LABEL = {"debt_to_equity": "Debt-to-Equity", "net_profit_margin": "Net Profit Margin",
         "roa": "ROA", "asset_turnover": "Asset turnover"}


def fmt(col, v):
    if v is None or not np.isfinite(v):
        return "n/a"
    if col in ("net_profit_margin", "roa"):
        return f"{v:.1%}"
    return f"{v:,.2f}"


def gap(sid, row, scorer, band_name) -> dict | None:
    """Distance to the next better band, in ratio and money terms (other items held constant)."""
    col, sign = C.INDICATOR[sid]
    y, c = int(row["fiscal_year"]), row["peer_class"]
    if sid == "S2" and row["negative_equity"]:
        e = row.get("equity", np.nan)
        return {"target": "equity above zero",
                "message": f"Equity must rise by {-e:,.0f} just to reach zero." if np.isfinite(e) and e < 0
                else "Equity must become positive before D/E is interpretable."}
    if band_name not in ("High", "Moderate") or not np.isfinite(row[col]):
        return None
    cut = C.HIGH_CUT if band_name == "High" else C.MODERATE_CUT
    t = scorer.value_at(col, cut, y, c)
    if sign < 0 and band_name == "High":
        t = max(t, 0.0)                     # leaving the High band requires at least break-even
    nxt = "Moderate" if band_name == "High" else "Low"
    msg = f"{LABEL[col]} of {fmt(col, t)} is the edge of the {nxt} band"
    if sid == "S2" and np.isfinite(row.get("total_liabilities", np.nan)):
        amount = row["total_liabilities"] - t * row["equity"]
        msg += f"; at constant equity this equals {amount:,.0f} less total liabilities"
    base = {"S3": "revenue", "S4": "total_assets"}.get(sid)
    if base and np.isfinite(row.get(base, np.nan)) and np.isfinite(row.get("net_income", np.nan)):
        amount = t * row[base] - row["net_income"]
        msg += f"; at constant {base.replace('_', ' ')} this equals {amount:,.0f} more net profit"
    return {"target": f"{nxt} band", "threshold_ratio": round(t, 4), "message": msg + "."}


def reasoning(sid, row, v, band_name, ctx, scorer) -> list[str]:
    col, sign = C.INDICATOR[sid]
    y, c = int(row["fiscal_year"]), row["peer_class"]
    out, med = [], scorer.value_at(col, 50, y, c)
    n = len(scorer.reference(col, y, c))
    if sid == "S2" and row["negative_equity"]:
        out.append("Total equity is zero or negative, so D/E is undefined. This is treated as the most adverse leverage state, never as low leverage.")
    elif ctx["estimated"].get(sid):
        out.append(f"{LABEL[col]} is not available. The rating is estimated from similar training companies using the remaining ratios, so priority is capped at Medium.")
    elif not np.isfinite(v):
        out.append(f"{LABEL[col]} is not available or not interpretable; no rating is given.")
        return out
    else:
        side = "higher" if sign > 0 else "lower"
        out.append(f"{LABEL[col]} is {fmt(col, row[col])} against a reference median of {fmt(col, med)}; "
                   f"it is {side} (more adverse) than about {min(v, 99.9):.0f}% of {n} {ctx['peer_label']} peers.")
        if sign < 0 and row[col] < 0:
            out.append("The value is negative because the company reported a net loss, which places it in the High band by rule.")
    prev = ctx["previous"]
    if prev and np.isfinite(prev.get(col, np.nan)) and np.isfinite(row[col]):
        d = "worse" if (row[col] - prev[col]) * sign > 0 else "better" if row[col] != prev[col] else "unchanged"
        s = f"Previous year: {fmt(col, prev[col])}, so the ratio is {d} this year"
        s += "." if ctx["trend_comparable"] else " (levels straddle the IAS 29 change and are not strictly comparable)."
        out.append(s)
    if sid == "S3" and ctx["loss_streak"] >= 2:
        out.append(f"Net losses were reported in {ctx['loss_streak']} consecutive available years.")
    if sid == "S4" and ctx["driver"] in ("turnover", "margin"):
        t, tm = ctx["turnover"], ctx["turnover_median"]
        out.append(f"DuPont check: asset turnover is {t:.2f} (peer median {tm:.2f}), so the low return is mainly {ctx['driver']}-driven.")
    if sid == "S2" and ctx["loss"] and band_name in ("High", "Moderate"):
        out.append("A net loss in the same year reduces equity and pushes leverage up further.")
    return out


def headline(name, recs) -> str:
    act = [r for r in recs if r["priority_level"] in ("High", "Medium")]
    if not any(r["rank"] for r in recs):
        return f"{name}: no strategy can be ranked with the available information."
    if not act:
        return f"{name}: no priority intervention is indicated; continue monitoring."
    text = "; ".join(f"{r['strategy_name']} ({r['priority_level']})" for r in act)
    return f"{name}: {text}."
