"""Collect statement line items from KAP filings, by the notification IDs of the dataset.

  python tools/collect_kap_line_items.py fetch  --cache CACHE --years 2025 2024 [--sample]
  python tools/collect_kap_line_items.py build  --cache CACHE

fetch  downloads the "Excel" export of each filing once, one request at a time, and appends the
       non-empty statement rows to CACHE/rows.jsonl. It resumes after an interruption. On HTTP 429 it waits as
       long as the site asks (at least 5 minutes) and then doubles its delay; it stops after the third 429, on
       HTTP 403, or after five failures in a row. A 2025 filing also holds the 2024 column.
build  turns the cached rows into data/external/kap_line_items.csv (TL) and checks every filing against
       the totals already in the dataset. Filings that do not reconcile are kept but marked unusable.

A missing year can come from the comparative column of the next filing (FY2024 from FY2025). IAS 29 restates that
column to newer purchasing power, so it is divided by the common factor between it and the older filing. The row is accepted only
when total assets, equity, both liability totals and revenue all show the same factor (within 0.5%).

A blank cell is missing, never zero. The one exception is an arithmetic proof: when the presented lines of
a section already add up to its reported total, an absent line of that section can only be zero.
A value identical in both columns, or borrowings above their section total, is a filing error and becomes missing.
KAP content is subject to the KAP copyright notice; see docs/DATA_V4.md before redistributing it."""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finrec import config as C

URL = "https://kap.org.tr/tr/api/notification/export/excel/{}"
OUT = C.EXTERNAL / "kap_line_items.csv"
ROW = re.compile(r'<tr class="(?=[\w-]*role_\d+-row)')
NAN = float("nan")

# ---------------------------------------------------------------- parsing


def fold(s):
    """Upper-case label without Turkish diacritics, punctuation or repeated blanks."""
    s = html.unescape(s).translate(str.maketrans("ıiİşŞğĞüÜöÖçÇâÂîÎ", "IIISSGGUUOOCCAAII")).upper()
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


def parse(text) -> dict:
    """Header fields and [role, row, label, current, prior] for every row with a value."""
    head = dict(re.findall(r"(Sunum Para Birimi|Finansal Tablo Niteliği)</td>\s*<td>\s*([^<]*?)\s*<", text))
    period = re.search(r"Cari D[öo]nem[^0-9]{0,200}([\d.]{10}(?:\s*-\s*[\d.]{10})?)", re.sub(r"<[^>]+>", " ", text[:400000]))
    rows = []
    for part in ROW.split(text)[1:]:
        m = re.match(r"[\w-]*role_(\d+)-row-(\d+)", part)
        if m[1][:2] not in ("21", "22", "31", "32", "52", "51"):
            continue
        lab = re.search(r'content-tr"[^>]*>\s*([^<]*?)\s*<', part)
        v = []
        for k in "45":
            i = part.find(f"col-order-class-{k}")
            t = re.search(r'title="([^"]*)"', part[i:i + 400]) if i >= 0 else None
            v.append(t[1].strip() if t else "")
        if lab and (v[0] or v[1]):
            rows.append([m[1], int(m[2]), fold(lab[1]), *v])
    return {"unit": head.get("Sunum Para Birimi", ""), "nature": head.get("Finansal Tablo Niteliği", ""),
            "period": period[1] if period else "", "rows": rows}


def number(s):
    """Raw XBRL number. Anything that is not a plain number is missing."""
    s = s.strip()
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?(E-?\d+)?", s) else NAN


def unit(s):
    """'1.000 TL' -> (1000, 'TL')"""
    m = re.fullmatch(r"([\d.]*)\s*([A-Za-z]+)", s.strip())
    return (float(m[1].replace(".", "") or 1), m[2].upper()) if m else (NAN, s)


# ---------------------------------------------------------------- item mapping
BS = {  # item -> (section, label)
    "cash": ("CA", "NAKIT VE NAKIT BENZERLERI"), "trade_receivables": ("CA", "TICARI ALACAKLAR"),
    "inventories": ("CA", "STOKLAR"), "current_assets": ("CA", "TOPLAM DONEN VARLIKLAR"),
    "total_assets": ("NCA", "TOPLAM VARLIKLAR"), "current_borrowings": ("CL", "KISA VADELI BORCLANMALAR"),
    "current_portion_of_long_term_borrowings": ("CL", "UZUN VADELI BORCLANMALARIN KISA VADELI KISIMLARI"),
    "trade_payables": ("CL", "TICARI BORCLAR"), "short_term_liabilities": ("CL", "TOPLAM KISA VADELI YUKUMLULUKLER"),
    "long_term_borrowings": ("NCL", "UZUN VADELI BORCLANMALAR"),
    "long_term_liabilities": ("NCL", "TOPLAM UZUN VADELI YUKUMLULUKLER"), "equity": ("EQ", "TOPLAM OZKAYNAKLAR")}
CLOSE = {"TOPLAM DONEN VARLIKLAR": "NCA", "TOPLAM VARLIKLAR": "CL", "TOPLAM KISA VADELI YUKUMLULUKLER": "NCL",
         "TOPLAM UZUN VADELI YUKUMLULUKLER": "EQ"}
IS = {"revenue": "HASILAT", "cost_of_sales": "SATISLARIN MALIYETI", "gross_profit": "BRUT KAR ZARAR",
      "finance_sector_revenue": "FINANS SEKTORU FAALIYETLERI HASILATI",
      "operating_profit": "ESAS FAALIYET KARI ZARARI",
      "profit_before_finance_result": "FINANSMAN GELIRI GIDERI ONCESI FAALIYET KARI ZARARI",
      "finance_income": "FINANSMAN GELIRLERI", "finance_expense": "FINANSMAN GIDERLERI",
      "net_monetary_gain": "NET PARASAL POZISYON KAZANCLARI KAYIPLARI",
      "profit_before_tax": "SURDURULEN FAALIYETLER VERGI ONCESI KARI ZARARI", "net_income": "DONEM KARI ZARARI"}
CF = {"operating_cash_flow": "ISLETME FAALIYETLERINDEN NAKIT AKISLARI",
      "interest_expense": "FAIZ GIDERLERI ILE ILGILI DUZELTMELER",
      "depreciation": "AMORTISMAN VE ITFA GIDERI ILE ILGILI DUZELTMELER"}
DEFERRED = "ERTELENMIS GELIRLER MUSTERI SOZLESMELERINDEN DOGAN YUKUMLULUKLERIN DISINDA KALANLAR"
# Main lines of the two current sections (sub-lines are excluded), for the zero-by-identity proof.
MAIN = {"CA": ({"NAKIT VE NAKIT BENZERLERI", "GAYRIMENKUL PROJELERI KAPSAMINDA ACILAN NAKIT HESAPLARI", "FINANSAL YATIRIMLAR",
                "TICARI ALACAKLAR", "FINANS SEKTORU FAALIYETLERINDEN ALACAKLAR", "DIGER ALACAKLAR",
                "MUSTERI SOZLESMELERINDEN DOGAN VARLIKLAR", "IMTIYAZ SOZLESMELERINE ILISKIN FINANSAL VARLIKLAR",
                "TUREV ARACLAR", "STOKLAR", "PROJE HALINDEKI STOKLAR", "CANLI VARLIKLAR", "PESIN ODENMIS GIDERLER",
                "ERTELENMIS SIGORTACILIK URETIM GIDERLERI", "CARI DONEM VERGISIYLE ILGILI VARLIKLAR",
                "NAKIT DISI SERBEST KULLANILABILIR TEMINATLAR", "DIGER DONEN VARLIKLAR"},
               ("cash", "trade_receivables", "inventories")),
        "CL": ({"KISA VADELI BORCLANMALAR", "UZUN VADELI BORCLANMALARIN KISA VADELI KISIMLARI",
                "DIGER FINANSAL YUKUMLULUKLER", "TICARI BORCLAR", "FINANS SEKTORU FAALIYETLERINDEN BORCLAR",
                DEFERRED, "CALISANLARA SAGLANAN FAYDALAR KAPSAMINDA BORCLAR", "DIGER BORCLAR",
                "MUSTERI SOZLESMELERINDEN DOGAN YUKUMLULUKLER", "OZKAYNAK YONTEMIYLE DEGERLENEN YATIRIMLARDAN YUKUMLULUKLER",
                "TUREV ARACLAR", "DEVLET TESVIK VE YARDIMLARI", "ERTELENMIS GELIRLER", "DONEM KARI VERGI YUKUMLULUGU",
                "KISA VADELI KARSILIKLAR", "DIGER KISA VADELI YUKUMLULUKLER"},
               ("current_borrowings", "current_portion_of_long_term_borrowings", "trade_payables")),
        "NCL": ({"UZUN VADELI BORCLANMALAR", "DIGER FINANSAL YUKUMLULUKLER", "TICARI BORCLAR",
                 "FINANS SEKTORU FAALIYETLERINDEN BORCLAR", DEFERRED, "CALISANLARA SAGLANAN FAYDALAR KAPSAMINDA BORCLAR", "DIGER BORCLAR",
                 "MUSTERI SOZLESMELERINDEN DOGAN YUKUMLULUKLER", "OZKAYNAK YONTEMIYLE DEGERLENEN YATIRIMLARDAN YUKUMLULUKLER",
                 "TUREV ARACLAR", "DEVLET TESVIK VE YARDIMLARI", "ERTELENMIS GELIRLER", "UZUN VADELI KARSILIKLAR",
                 "CARI DONEM VERGISIYLE ILGILI BORCLAR", "ERTELENMIS VERGI YUKUMLULUGU", "DIGER UZUN VADELI YUKUMLULUKLER"},
                ("long_term_borrowings",))}


def extract(rec, col) -> tuple[dict, list[str]]:
    """Items in presentation units for column 3 (current) or 4 (prior), plus items proven to be zero."""
    d, zero, sec, lines = {}, [], "CA", {}
    for role, _, lab, *v in rec["rows"]:
        x = number(v[col - 3])
        kind = role[:2]
        if kind in ("21", "22"):
            for item, (s, l) in BS.items():
                if s == sec and l == lab and item not in d:
                    d[item] = x
            if sec in MAIN and lab in MAIN[sec][0] and np.isfinite(x):
                lines.setdefault(sec, {}).setdefault(lab, x)
            if lab == "ARA TOPLAM" and np.isfinite(x):
                lines.setdefault(sec + "_sub", x)
            sec = CLOSE.get(lab, sec)
        else:
            for item, l in (IS if kind in ("31", "32") else CF).items():
                if l == lab and item not in d:
                    d[item] = x
            if kind in ("51", "52") and lab == "ODENEN FAIZ" and np.isfinite(x):
                d["interest_paid"] = d.get("interest_paid", 0.0) + abs(x)
    for s, total in (("CA", "current_assets"), ("CL", "short_term_liabilities"), ("NCL", "long_term_liabilities")):
        t = lines.get(s + "_sub", d.get(total, NAN))
        if s in lines and abs(sum(lines[s].values()) - t) <= max(1, len(lines[s]) / 2):      # half a unit of rounding per line
            for item in MAIN[s][1]:
                if not np.isfinite(d.get(item, NAN)):
                    d[item] = 0.0
                    zero.append(item)
    parts = [d.get("current_borrowings", NAN), d.get("current_portion_of_long_term_borrowings", NAN)]
    d["short_term_borrowings"] = sum(parts)      # stays missing unless both parts are known
    return {k: v for k, v in d.items() if np.isfinite(v)}, zero


ITEMS = ["current_assets", "cash", "trade_receivables", "inventories", "trade_payables", "current_borrowings",
         "current_portion_of_long_term_borrowings", "short_term_borrowings", "long_term_borrowings", "revenue",
         "cost_of_sales", "gross_profit", "operating_profit", "profit_before_finance_result", "finance_income",
         "finance_expense", "interest_expense", "interest_paid", "net_monetary_gain", "depreciation", "profit_before_tax",
         "net_income", "operating_cash_flow", "finance_sector_revenue", "total_assets", "equity",
         "short_term_liabilities", "long_term_liabilities"]
PRIOR = ["revenue", "cost_of_sales", "trade_receivables", "inventories", "trade_payables", "operating_profit",
         "finance_expense", "operating_cash_flow", "current_assets", "short_term_liabilities"]
EXPENSE = ("cost_of_sales", "finance_expense")


def expenses_positive(d, flags, tag=""):
    """Expenses are filed as negative numbers. A positive entry is accepted only when an identity confirms it."""
    for k in EXPENSE:
        x = d.get(k, NAN)
        if not np.isfinite(x) or x <= 0:
            if np.isfinite(x):
                d[k] = -x
            continue
        ok = False
        if k == "cost_of_sales" and "revenue" in d and "gross_profit" in d and "finance_sector_revenue" not in d:
            ok = abs(d["revenue"] - x - d["gross_profit"]) <= 5
        if k == "finance_expense" and {"profit_before_finance_result", "profit_before_tax"} <= set(d):
            ok = abs(d["profit_before_finance_result"] + d.get("finance_income", 0) - x + d.get("net_monetary_gain", 0) - d["profit_before_tax"]) <= 5
        if ok:
            flags.append(f"{k}{tag}_filed_as_positive")
        else:
            d.pop(k)
            flags.append(f"{k}{tag}_sign_unclear")
    if d.get("interest_expense", 0) < 0:       # an add-back below zero is not an expense
        d.pop("interest_expense")
        flags.append(f"interest_expense{tag}_sign_unclear")


# ---------------------------------------------------------------- commands
def targets(years, sample=False):
    p = pd.read_csv(C.PROCESSED / "company_year_profiles.csv")
    p = p[p.peer_class.eq("corporate") & p.fiscal_year.isin(years)]
    if sample:
        ids = set(pd.read_csv(C.EXTERNAL / "kap_verified_filings.csv").kap_notification_id)
        full = pd.read_csv(C.PROCESSED / "company_year_profiles.csv")
        return full[full.kap_notification_id.isin(ids)]
    return p.assign(o=p.fiscal_year.map({y: i for i, y in enumerate(years)})).sort_values(["o", "company_id"])


def fetch(a):
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / "rows.jsonl"
    done = {json.loads(x)["nid"] for x in f.open()} if f.exists() else set()
    t = targets(a.years, a.sample)
    if a.missing_only and OUT.exists():
        x = pd.read_csv(OUT)
        t = t[~t.user_id.isin(x.user_id[x.usable])]
    todo = [int(n) for n in t.kap_notification_id if int(n) not in done]
    print(f"{len(done)} cached, {len(todo)} to fetch", flush=True)
    bad, limited, start = 0, 0, time.time()
    with f.open("a") as out:
        for i, n in enumerate(todo[:a.limit]):
            t0 = time.time()
            try:
                q = urllib.request.Request(URL.format(n), headers={"User-Agent": "Mozilla/5.0 (academic data check)", "Accept-Encoding": "identity"})
                with urllib.request.urlopen(q, timeout=90) as r:
                    rec = parse(r.read().decode("utf-8", "replace"))
                out.write(json.dumps({"nid": n, **rec}, ensure_ascii=False) + "\n")
                out.flush()
                bad = 0
            except urllib.error.HTTPError as e:
                bad += 1
                print(f"{n}: HTTP {e.code}", flush=True)
                if e.code == 403 or (e.code == 429 and limited >= 2):
                    sys.exit("Stopped: the site refuses or limits requests.")
                if e.code == 429:
                    limited, bad = limited + 1, 0
                    ask = e.headers.get("Retry-After", "")
                    wait = max(300, int(ask) if ask.isdigit() else 0)
                    a.delay *= 2
                    print(f"rate limited; waiting {wait}s, new delay {a.delay:g}s", flush=True)
                    time.sleep(wait)
            except (OSError, urllib.error.URLError) as e:
                bad += 1
                print(f"{n}: {e}", flush=True)
            if bad >= 5:
                sys.exit("Stopped: five failures in a row.")
            if i % 50 == 49:
                print(f"{i + 1}/{len(todo)} in {time.time() - start:.0f}s", flush=True)
            time.sleep(max(0.0, a.delay - (time.time() - t0)))


def reconcile(s, q, mult):
    """Which totals of the filing equal the dataset (thousand TL)."""
    diff = {}
    for k in TOTALS:
        ref = q[k] * 1000
        if k in s and np.isfinite(ref):
            diff[k] = bool(abs(s[k] - ref) <= max(1.5 * mult, 1e-4 * abs(ref), 1000))
    return diff


def drop_filing_errors(d, old, flags):
    """Values the filing itself gets wrong: last year's figure left in the current column, or borrowings above their section total."""
    for k in ITEMS:
        if k not in TOTALS and k in d and abs(d[k]) >= 1000 and d[k] == old.get(k):
            flags.append(f"{k}_repeats_prior_year")
            del d[k]
    if not {"current_borrowings", "current_portion_of_long_term_borrowings"} <= set(d):
        d.pop("short_term_borrowings", None)
    for k, total in (("short_term_borrowings", "short_term_liabilities"), ("long_term_borrowings", "long_term_liabilities")):
        if d.get(k, 0) > d.get(total, np.inf) * 1.0001 + 5:
            flags.append(f"{k}_exceeds_section_total")
            del d[k]


def inside_totals(s, mult):
    parts = sum(s.get(k, 0) for k in ("cash", "trade_receivables", "inventories"))
    return parts <= s.get("current_assets", np.inf) * 1.0001 + 5 * mult and s.get("current_assets", 0) <= s.get("total_assets", np.inf) + 5 * mult


def common_factor(s, q):
    """Restatement factor between a comparative column and last year's filing, or None when the totals disagree."""
    f = {k: s[k] / (q[k] * 1000) for k in TOTALS if k in s and np.isfinite(q[k]) and abs(q[k]) > 1000 and s[k] != 0}
    if not {"total_assets", "equity"} <= set(f) or len(f) < 4:
        return None
    r = f["total_assets"]
    same = [abs(x / r - 1) <= 0.005 for x in f.values()]
    return r if all(same) and 0.98 <= r <= 1.7 else None      # 1.0 without IAS 29; yearly index factors of 2022-2025 are 1.31 to 1.65


TOTALS = ("total_assets", "equity", "short_term_liabilities", "long_term_liabilities", "revenue", "net_income")


def build(a):
    prof = pd.read_csv(C.PROCESSED / "company_year_profiles.csv")
    p, u = prof.set_index("kap_notification_id"), prof.set_index("user_id")
    b = pd.read_csv(C.EXTERNAL / "kap_balance_structure.csv").set_index("user_id")
    out, derived, tried, factors = [], [], 0, []
    for line in (Path(a.cache) / "rows.jsonl").open():
        rec = json.loads(line)
        if rec["nid"] not in p.index:
            continue
        q, flags, pflags = p.loc[rec["nid"]], [], []
        mult, ccy = unit(rec["unit"])
        d, zero = extract(rec, 3)
        old, old_zero = extract(rec, 4)
        expenses_positive(d, flags)
        expenses_positive(old, pflags)
        drop_filing_errors(d, old, flags)
        drop_filing_errors(old, {}, pflags)
        s = {k: d[k] * mult for k in ITEMS if k in d}
        diff = reconcile(s, q, mult)
        core = diff.get("total_assets") is True and diff.get("equity") is True
        if not inside_totals(s, mult):
            flags.append("parts_exceed_current_assets")
        flags += [f"{k}_differs_from_dataset" for k, ok in diff.items() if not ok]
        cons = rec["nature"].strip().lower() == "konsolide"
        if cons != bool(b.consolidated.get(q.user_id, cons)):
            flags.append("consolidation_differs_from_dataset")
        meta = {"currency": ccy, "unit_multiplier": mult, "consolidated": cons,
                "mixed_finance_sector": abs(d.get("finance_sector_revenue", 0)) > 0, "source_url": f"https://kap.org.tr/tr/Bildirim/{rec['nid']}"}
        out.append({"user_id": q.user_id, "kap_notification_id": rec["nid"], "company_id": q.company_id, "fiscal_year": int(q.fiscal_year),
                    "basis": "own_filing", "period": rec["period"], "restatement_factor": 1.0,
                    "usable": bool(core and inside_totals(s, mult) and ccy in ("TL", "TRY")), "flags": "; ".join(flags), "zero_by_identity": "; ".join(zero),
                    **meta, **{k: s.get(k, NAN) for k in ITEMS}, **{f"prior_{k}": old[k] * mult if k in old else NAN for k in PRIOR}})
        last = f"{q.company_id}_{int(q.fiscal_year) - 1}"
        if last in u.index and ccy in ("TL", "TRY"):
            tried += 1
            o = {k: old[k] * mult for k in ITEMS if k in old}
            r = common_factor(o, u.loc[last])
            if r and inside_totals(o, mult):
                factors.append(r)
                derived.append({"user_id": last, "kap_notification_id": rec["nid"], "company_id": q.company_id, "fiscal_year": int(q.fiscal_year) - 1,
                                "basis": "comparative_column_of_next_filing", "period": "", "restatement_factor": r, "usable": True,
                                "flags": "; ".join(pflags), "zero_by_identity": "; ".join(old_zero), **meta,
                                **{k: o[k] / r if k in o else NAN for k in ITEMS}, **{f"prior_{k}": NAN for k in PRIOR}})
    t = pd.DataFrame(out).drop_duplicates("user_id", keep="last")
    d = pd.DataFrame(derived)
    own = t[t.usable].set_index("user_id")
    if len(d):                                   # check derived rows against own filings where both exist
        both = d[d.user_id.isin(own.index)].set_index("user_id")
        x, y = both[ITEMS].to_numpy(float), own.loc[both.index, ITEMS].to_numpy(float)
        ok = np.isfinite(x) & np.isfinite(y) & (np.abs(y) > 1e5)
        e = np.abs(x[ok] / y[ok] - 1)
        print(f"previous year from comparatives: {len(d)} of {tried} accepted; factor median {np.median(factors):.4f}; "
              f"{len(both)} also have their own filing: {ok.sum()} items, {np.mean(e <= .01):.1%} within 1%, median error {np.median(e) if len(e) else NAN:.2e}")
        t = pd.concat([t, d[~d.user_id.isin(own.index)]])
    t = t.sort_values("user_id")
    t.to_csv(OUT, index=False, float_format="%.12g")
    q = t[t.usable]
    print(t.groupby(["fiscal_year", "basis"]).usable.agg(["sum", "size"]))
    print(t["flags"].str.split("; ").explode().value_counts().head(20))
    print(t.currency.value_counts().to_dict(), t.unit_multiplier.value_counts().to_dict())
    print(pd.DataFrame({y: (g[ITEMS].notna().mean() * 100).round(1) for y, g in q.groupby("fiscal_year")}).to_string())
    print("rejected:", t[~t.usable][["user_id", "flags"]].to_dict("records")[:20])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("fetch", "build"))
    ap.add_argument("--cache", default="kap_cache")
    ap.add_argument("--years", type=int, nargs="+", default=[2025, 2024])
    ap.add_argument("--sample", action="store_true", help="only the 29 hand-verified filings")
    ap.add_argument("--missing-only", action="store_true", help="skip company-years that already have usable lines, e.g. from comparatives")
    ap.add_argument("--delay", type=float, default=6.0, help="minimum seconds between requests")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    (fetch if a.command == "fetch" else build)(a)
