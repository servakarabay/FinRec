"""Load the original FinRec files, detect extraction errors and build one
clean, documented row per company-year. The original files are never modified."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

RATIOS = ["debt_to_equity", "net_profit_margin", "roa"]
_CLASS = {"general": "corporate", "holding": "corporate", "banks": "bank",
          "par-banks": "bank", "finance": "finance", "insurance": "insurance"}


def load_ratings() -> pd.DataFrame:
    return pd.read_csv(C.RAW / "FinRec_HW4_FM_Model_Data_with_Split.csv")


def load_company_scores() -> pd.DataFrame:
    df = pd.read_excel(C.RAW / "FinRec_Surprise_Data.xlsx", sheet_name="Company_Scores")
    df.columns = ["user_id", "company_name", "fiscal_year", "statement_type",
                  "kap_notification_id", "equity", "revenue", "debt_to_equity",
                  "net_profit_margin", "roa", "S1", "S2", "S3", "S4",
                  "reference_group", "control_notes"]
    return df


def peer_class(statement_type: pd.Series, name: pd.Series) -> pd.Series:
    out = statement_type.map(_CLASS)
    # Sukuk issuers are pass-through vehicles with ~50k TL equity: leverage is structural.
    return out.mask(name.str.contains("VARLIK KİRALAMA", regex=False), "spv")


def load_line_items(fields, path=C.EXTERNAL / "kap_line_items.csv") -> dict:
    """Collected KAP statement lines per user_id, converted from TL to thousand TL. Filings that failed
    the reconciliation with the dataset are skipped, so their companies stay "data needed"."""
    if not path.exists():
        return {}
    t = pd.read_csv(path)
    t = t[t.usable]
    prior = [c for c in t.columns if c.startswith("prior_")]
    out = {}
    for r in t.to_dict("records"):
        num = lambda ks, cut=0: {k[cut:]: r[k] / 1000 for k in ks if k in r and np.isfinite(r[k])}
        out[r["user_id"]] = {"items": num(fields), "prior": num(prior, 6), "url": r["source_url"],
                             "flags": r["flags"].split("; ") if isinstance(r["flags"], str) and r["flags"] else [], "basis": r["basis"],
                             "mixed_finance_sector": bool(r["mixed_finance_sector"])}
    return out


def load_verified_filings() -> pd.DataFrame:
    """Line items read from original KAP filings (TL), one row per checked company-year."""
    return pd.read_csv(C.EXTERNAL / "kap_verified_filings.csv").set_index("user_id")


def build_profiles(apply_external: bool = True) -> pd.DataFrame:
    """One row per company-year with original and corrected ratios plus flags.

    With apply_external, revenue and net income that were verified in the original KAP
    filing replace the footnote numbers (columns *_source say where a value comes from),
    and sector and liability-maturity columns are attached. *_original never changes.

    Monetary columns are thousand TL. Net income, assets and liabilities are not
    in the uploads; they are recovered algebraically from the reported ratios:
      net income = NPM x revenue;  assets = net income / ROA  (or equity x (1 + D/E))
    """
    raw = load_company_scores()
    p = raw[["user_id", "company_name", "fiscal_year", "statement_type",
             "kap_notification_id", "equity"]].copy()
    p.insert(1, "company_id", p.user_id.str.split("_").str[0])
    p["peer_class"] = peer_class(p.statement_type, p.company_name)
    for r in RATIOS:
        p[f"{r}_original"] = raw[r]
    p["revenue_original"] = raw.revenue

    rev, eq = raw.revenue, raw.equity
    is_fin = raw.statement_type.isin(["banks", "par-banks", "finance"])
    fin_or_ins = is_fin | raw.statement_type.eq("insurance")

    # E1: the "revenue" cell holds a footnote number (e.g. 41), not an amount.
    note_rev = rev.notna() & (((rev > 0) & (rev < C.NOTE_REVENUE_MAX)) |
                              (fin_or_ins & (rev.abs() < 1000)))
    # E2: net income came from the same note column (NPM is exactly 1), ROA is void too.
    note_ni = note_rev & np.isclose(raw.net_profit_margin, 1.0)

    ni = (raw.net_profit_margin * rev).mask(note_ni)
    fixed_rev = fixed_ni = pd.Series(np.nan, index=raw.index)
    if apply_external:                                  # filings are in TL, profiles in thousand TL
        filed = load_verified_filings()
        fixed_rev = (raw.user_id.map(filed.revenue) / 1000).where(note_rev)
        fixed_ni = (raw.user_id.map(filed.net_income) / 1000).where(note_ni)
    assets_from_ni = (ni / raw.roa).where(raw.roa.abs() > 0)
    assets_from_bs = (eq * (1 + raw.debt_to_equity)).where(~is_fin)
    assets = assets_from_bs.fillna(assets_from_ni)
    ni = ni.fillna((raw.roa * assets).mask(note_ni)).fillna(fixed_ni)
    liabilities = assets - eq

    # E3: for banks and finance companies liabilities were read as note + note.
    de = raw.debt_to_equity.mask(is_fin)
    de = de.fillna((liabilities / eq).where(is_fin & (eq > 0)))

    revenue = rev.mask(note_rev).fillna(fixed_rev)
    immaterial = revenue.notna() & (revenue < C.MIN_REVENUE_TO_ASSETS * assets.fillna(0))
    immaterial |= revenue.notna() & (revenue <= 0)
    npm = raw.net_profit_margin.mask(note_rev | immaterial).fillna((ni / fixed_rev).mask(immaterial))

    p["revenue"], p["net_income"] = revenue, ni
    p["total_assets"], p["total_liabilities"] = assets, liabilities
    p["debt_to_equity"] = de.where(eq > 0)
    p["net_profit_margin"], p["roa"] = npm, raw.roa.mask(note_ni).fillna(fixed_ni / assets)
    p["asset_turnover"] = (revenue / assets).where((assets > 0) & (revenue > 0))
    p["negative_equity"] = (eq <= 0)
    p["thin_equity"] = (eq > 0) & (eq / assets < C.THIN_EQUITY_TO_ASSETS)
    p["flag_note_number_revenue"] = note_rev
    p["flag_note_number_net_income"] = note_ni
    p["flag_leverage_recovered"] = is_fin & p.debt_to_equity.notna()
    p["flag_immaterial_revenue"] = immaterial
    p["revenue_source"] = np.select([fixed_rev.notna(), note_rev, revenue.notna()],
                                    ["kap_filing", "removed_note_number", "original"], "missing")
    p["net_income_source"] = np.select([fixed_ni.notna(), note_ni, ni.notna()],
                                       ["kap_filing", "removed_note_number", "original"], "missing")
    p["leverage_label_invalid"] = is_fin & raw.debt_to_equity.notna()
    p["split"] = np.select([p.fiscal_year <= max(C.TRAIN_YEARS),
                            p.fiscal_year == C.VALIDATION_YEAR],
                           ["train", "validation"], "test")
    p["in_original_ratings"] = p.user_id.isin(load_ratings().user_id)
    if apply_external:
        b = pd.read_csv(C.EXTERNAL / "kap_balance_structure.csv")
        p = p.merge(b[["user_id", "short_term_liabilities", "long_term_liabilities", "consolidated"]],
                    on="user_id", how="left", validate="one_to_one")
        sec = pd.read_csv(C.EXTERNAL / "company_sectors.csv")
        p = p.merge(sec[["company_id", "ticker", "sector_group", "sector_source"]],
                    on="company_id", how="left", validate="many_to_one")
    return p.sort_values(["company_id", "fiscal_year"]).reset_index(drop=True)


def original_labels(profiles: pd.DataFrame) -> pd.DataFrame:
    """Original v1 target ratings with a flag for labels computed from invalid ratios."""
    r = load_ratings()[["user_id", "company_id", "fiscal_year", "strategy_id",
                        "target_rating", "recommended_split"]]
    f = profiles.set_index("user_id")
    bad = pd.DataFrame({
        "S2": f.leverage_label_invalid,
        "S3": f.flag_note_number_revenue | f.flag_immaterial_revenue,
        "S4": f.flag_note_number_net_income}).stack().rename("label_invalid")
    bad.index.names = ["user_id", "strategy_id"]
    return r.merge(bad.reset_index(), on=["user_id", "strategy_id"], how="left")


def data_quality_summary(p: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    rows = [
        ("Company-year profiles in source workbook", len(p)),
        ("Profiles in original ratings file", int(p.in_original_ratings.sum())),
        ("Revenue cell contains a footnote number", int(p.flag_note_number_revenue.sum())),
        ("  of which banks / finance / insurance",
         int((p.flag_note_number_revenue & p.statement_type.isin(
             ["banks", "par-banks", "finance", "insurance"])).sum())),
        ("  corrected from the original KAP filing", int((p.revenue_source == "kap_filing").sum())),
        ("Net income cell also a footnote number (NPM exactly 1)",
         int(p.flag_note_number_net_income.sum())),
        ("  corrected from the original KAP filing", int((p.net_income_source == "kap_filing").sum())),
        ("Immaterial, zero or negative revenue: NPM not interpretable",
         int(p.flag_immaterial_revenue.sum())),
        ("Bank/finance leverage recovered from the accounting identity",
         int(p.flag_leverage_recovered.sum())),
        ("Zero or negative equity", int(p.negative_equity.sum())),
        ("Thin equity (< 1% of assets)", int(p.thin_equity.sum())),
        ("Sukuk issuance vehicles (structural leverage)", int((p.peer_class == "spv").sum())),
        ("Original ratings computed from an invalid ratio", int(labels.label_invalid.sum())),
        ("  S2 ratings affected", int(labels[labels.strategy_id == "S2"].label_invalid.sum())),
        ("  S3 ratings affected", int(labels[labels.strategy_id == "S3"].label_invalid.sum())),
        ("  S4 ratings affected", int(labels[labels.strategy_id == "S4"].label_invalid.sum())),
        ("Total original ratings", len(labels)),
    ]
    return pd.DataFrame(rows, columns=["check", "count"])
