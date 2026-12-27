"""Official KAP identity of companies: sector table, member record, renames and stated line of business.

  python tools/collect_kap_members.py fetch --cache CACHE    (one request at a time; resumes; stops on HTTP 403/429)
  python tools/collect_kap_members.py build --cache CACHE    (updates data/external/company_sectors.csv, writes company_links.csv)

Why: a company keeps its KAP member ID (mkkMemberOid) when its name changes, and the page of an old filing links to
the member's current page. That links renamed companies with official evidence instead of similar names."""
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

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finrec import config as C

BASE = "https://kap.org.tr/tr/"


def get(path):
    q = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0 (academic data check)"})
    with urllib.request.urlopen(q, timeout=90) as r:
        return r.read().decode("utf-8", "replace").replace('\\"', '"').replace("\\u003c", "<").replace("\\u003e", ">")


def key(s):
    return re.sub(r"[^A-Z0-9]", "", s.translate(str.maketrans("ıiİşŞğĞüÜöÖçÇâÂîÎ", "IIISSGGUUOOCCAAII")).upper())


def official(cache):
    """KAP's sector table: one row per listed member."""
    h = (cache / "sectors.html").read_text(encoding="utf-8")
    data, _ = json.JSONDecoder().raw_decode(h[h.index('"data":[{"title":"DİĞER"') + 7:])
    rows = []
    for main in data:
        for c in (main["children"] or {}).values():
            rows += [(main["title"], c["title"], x["stockCode"], x["title"], x["mkkMemberOid"]) for x in c["content"] or []]
        rows += [(main["title"], None, x["stockCode"], x["title"], x["mkkMemberOid"]) for x in main["content"] or []]
    return pd.DataFrame(rows, columns=["main", "detail", "ticker", "title", "oid"]).sort_values("detail", na_position="last").drop_duplicates("oid")


def pending():
    """Companies whose current legal name is not in the official sector table, with their latest filing."""
    p = pd.read_csv(C.PROCESSED / "company_year_profiles.csv").sort_values("fiscal_year").drop_duplicates("company_id", keep="last")
    return p[p.peer_class.eq("corporate")][["company_id", "company_name", "kap_notification_id"]]


def fetch(a):
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    if not (cache / "sectors.html").exists():
        (cache / "sectors.html").write_text(get("Sektorler"), encoding="utf-8")
        time.sleep(a.delay)
    known = set(official(cache).title.map(key))
    f = cache / "members.jsonl"
    done = {json.loads(x)["company_id"] for x in f.open()} if f.exists() else set()
    todo = [r for r in pending().itertuples() if key(r.company_name) not in known and r.company_id not in done]
    print(f"{len(done)} cached, {len(todo)} to fetch", flush=True)
    with f.open("a") as out:
        for r in todo:
            try:
                h = get(f"Bildirim/{int(r.kap_notification_id)}")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    sys.exit(f"Stopped: HTTP {e.code}")
                print(r.company_id, e.code, flush=True)
                continue
            g = lambda k: (re.search(f'"{k}":"([^"]*)"', h) or [None, None])[1]
            link = re.search(r'/sirket-bilgileri/ozet/([^"]+)"', h)
            out.write(json.dumps({"company_id": r.company_id, "company_name": r.company_name, "nid": int(r.kap_notification_id),
                                  "oid": g("mkkMemberOid"), "ticker": g("stockCode"), "filing_title": g("companyTitle"),
                                  "current_page": link[1] if link else None}, ensure_ascii=False) + "\n")
            out.flush()
            time.sleep(a.delay)


# KAP detail sectors whose label is longer in the official table than in the directory used before
ALIAS = {"BÜRO YÖNETİMİ, BÜRO DESTEĞİ VE DİĞER ŞİRKET DESTEK FAALİYETLERİ": "Business services",
         "MİMARLIK VE MÜHENDİSLİK FAALİYETLERİ; TEKNİK MUAYENE VE ANALİZ": "Construction and engineering",
         "SEYAHAT ACENTESİ, TUR OPERATÖRÜ VE DİĞER REZERVASYON HİZMETLERİ İLE İLGİLİ FAALİYETLER": "Hotels, restaurants, sports and leisure",
         "TARIM VE HAYVANCILIK AVCILIK VE İLGİLİ HİZMET FAALİYETLERİ": "Food, beverage and agriculture"}


def build(a):
    """sector_source after this step
      kap_official                 current legal name is in KAP's sector table
      kap_official_via_member_id   former name; KAP member ID leads to the table and the sector group agrees with the name
      kap_business_description     unlisted; the group was checked against the line of business stated on the KAP member page
      inferred_from_company_name   none of the above: read from the legal name only
      statement_type, company_name_rule, unknown   as before"""
    cache = Path(a.cache)
    o, path = official(cache), C.EXTERNAL / "company_sectors.csv"
    s = pd.read_csv(path)
    if "sector_group_name_based" in s:                       # rebuild from the state before this step
        raise SystemExit("company_sectors.csv was already updated; restore the original before running build again")
    group = {**s.dropna(subset=["kap_detail_sector"]).drop_duplicates("kap_detail_sector").set_index("kap_detail_sector").sector_group.to_dict(), **ALIAS}
    unknown = set(o.detail.dropna()) - set(group)
    print("KAP detail sectors without a group:", unknown)
    o["group"] = o.detail.map(group)
    by_name, by_oid = o.assign(k=o.title.map(key)).drop_duplicates("k").set_index("k"), o.set_index("oid")
    f = cache / "members.jsonl"
    seen = {x["company_id"]: x for x in map(json.loads, f.open())} if f.exists() else {}
    stated = pd.read_csv(C.EXTERNAL / "kap_business_lines.csv").set_index("company_id") if (C.EXTERNAL / "kap_business_lines.csv").exists() else pd.DataFrame()
    fin = s.sector_group.isin(["Financial institutions", "Sukuk vehicles"])
    s["sector_group_name_based"] = s.sector_group.where(s.sector_source.eq("inferred_from_company_name"))
    s["kap_member_id"], s["official_note"] = None, None
    for i, r in s.iterrows():
        k = key(r.company_name)
        m = seen.get(r.company_id)
        if k in by_name.index:
            x = by_name.loc[k]
            s.loc[i, "kap_member_id"] = x.oid
            if fin[i]:                                       # group follows the statement type; only the source label improves
                s.loc[i, ["ticker", "kap_main_sector", "kap_detail_sector", "sector_source"]] = [x.ticker, x.main, x.detail, "kap_official"]
                continue
            if not isinstance(x.group, str):
                continue
            if isinstance(r.sector_group, str) and r.sector_group != x.group:
                s.loc[i, "official_note"] = f"group changed from {r.sector_group}"
            s.loc[i, ["ticker", "kap_main_sector", "kap_detail_sector", "sector_group", "sector_source"]] = \
                [x.ticker, x.main, x.detail, x.group, "kap_official"]
            continue
        if m:
            s.loc[i, "kap_member_id"] = m["oid"]
            if m["oid"] in by_oid.index and not fin[i]:
                x = by_oid.loc[m["oid"]]
                if x.group == r.sector_group:
                    s.loc[i, ["kap_main_sector", "kap_detail_sector", "sector_source"]] = [x.main, x.detail, "kap_official_via_member_id"]
                else:
                    s.loc[i, "official_note"] = f"KAP now lists this member as {x.title} in {x.group}; " + (
                        f"the former name points to {r.sector_group}" if isinstance(r.sector_group, str) else "the former name gives no clear sector")
        if r.company_id in stated.index and s.loc[i, "sector_source"] in ("inferred_from_company_name", "unknown"):
            g = stated.sector_group[r.company_id]
            if isinstance(r.sector_group, str) and g != r.sector_group:
                s.loc[i, "official_note"] = f"group changed from {r.sector_group}"
            s.loc[i, ["sector_group", "sector_source"]] = [g, "kap_business_description"]
    s.to_csv(path, index=False)
    # one legal entity under several names: same member ID, non-overlapping years
    p = pd.read_csv(C.PROCESSED / "company_year_profiles.csv")
    yrs = p.groupby("company_id").fiscal_year.agg(["min", "max"])
    g = s.dropna(subset=["kap_member_id"]).merge(yrs, left_on="company_id", right_index=True).sort_values("min")
    rows = []
    for oid, q in g.groupby("kap_member_id"):
        if len(q) < 2:
            continue
        q = q.sort_values("min")
        ok = (q["min"].to_numpy()[1:] > q["max"].to_numpy()[:-1]).all()
        for r in q.itertuples():
            nid = seen.get(r.company_id, {}).get("nid")
            rows.append({"kap_member_id": oid, "company_id": r.company_id, "company_name": r.company_name, "first_year": r.min, "last_year": r.max,
                         "current_company_id": q.company_id.iloc[-1], "current_company_name": q.company_name.iloc[-1], "years_do_not_overlap": bool(ok),
                         "evidence_url": f"https://kap.org.tr/tr/Bildirim/{nid}" if nid else None})
    pd.DataFrame(rows).to_csv(C.EXTERNAL / "company_links.csv", index=False)
    print(s.sector_source.value_counts().to_string())
    print("linked entities:", len({r["kap_member_id"] for r in rows}), "records:", len(rows))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("fetch", "build"))
    ap.add_argument("--cache", default="kap_cache")
    ap.add_argument("--delay", type=float, default=25.0)
    a = ap.parse_args()
    (fetch if a.command == "fetch" else build)(a)
