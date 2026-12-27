"""Build the external evidence tables from hand-collected sources (run once).

inputs  : filings list, sector directory list, merged KAP workbook extract (paths as arguments)
outputs : data/external/kap_verified_filings.csv      line items read from original KAP filings, TL
          data/external/company_sectors.csv           sector per company with provenance
          data/external/kap_balance_structure.csv     short/long-term liabilities, thousand TL
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finrec import config as C
from finrec.data_preprocessing import build_profiles

ITEMS = ["revenue", "cost_of_sales", "gross_profit", "operating_profit", "finance_expense",
         "net_income", "current_assets", "cash", "trade_receivables", "inventories",
         "short_term_borrowings", "long_term_borrowings", "trade_payables", "operating_cash_flow"]
STATUS = {"V": "revenue_verified", "F": "revenue_verified_finance_sector_turnover",
          "N": "no_current_period_revenue_in_filing"}
A, M = "MALİ KURULUŞLAR", "İMALAT"
# index in the directory extract -> (KAP main sector, KAP detail sector)
KAP = [(A, "HOLDİNGLER VE YATIRIM ŞİRKETLERİ"), (M, "GIDA, İÇECEK VE TÜTÜN"), (A, "ARACI KURUMLAR"),
       ("ELEKTRİK GAZ VE SU", "ELEKTRİK GAZ VE BUHAR"), (M, "KİMYA İLAÇ PETROL LASTİK VE PLASTİK ÜRÜNLER"),
       (M, "DİĞER İMALAT SANAYİİ"), ("GAYRİMENKUL FAALİYETLERİ", "GAYRİMENKUL FAALİYETLERİ"),
       (A, "GAYRİMENKUL YATIRIM ORTAKLIKLARI"), (M, "TAŞ VE TOPRAĞA DAYALI"), (A, "SİGORTA ŞİRKETLERİ"),
       ("TARIM, ORMANCILIK VE BALIKÇILIK", "TARIM VE HAYVANCILIK"), (A, "BANKALAR"),
       ("İNŞAAT VE BAYINDIRLIK", "İNŞAAT VE BAYINDIRLIK İŞLERİ"), (M, "TEKSTİL, GİYİM EŞYASI VE DERİ"),
       (M, "METAL EŞYA MAKİNE ELEKTRİKLİ CİHAZLAR VE ULAŞIM ARAÇLARI"), ("TEKNOLOJİ", "BİLİŞİM"),
       (M, "KAĞIT VE KAĞIT ÜRÜNLERİ BASIM"), ("OTELLER VE LOKANTALAR", "KONAKLAMA"), ("TEKNOLOJİ", "SAVUNMA"),
       ("TOPTAN VE PERAKENDE TİCARET", "TOPTAN TİCARET"), (A, "MENKUL KIYMET YATIRIM ORTAKLIKLARI"),
       (M, "ANA METAL SANAYİ"), ("OTELLER VE LOKANTALAR", "YİYECEK VE İÇECEK HİZMETLERİ"),
       ("ULAŞTIRMA VE DEPOLAMA", "ULAŞTIRMA VE DEPOLAMA"),
       ("EĞİTİM SAĞLIK SPOR VE EĞLENCE HİZMETLERİ", "SPOR FAALİYETLERİ EĞLENCE VE OYUN FAALİYETLERİ"),
       ("İDARİ VE DESTEK HİZMET FAALİYETLERİ", "KİRALAMA VE LEASING FAALİYETLERİ"),
       (A, "GİRİŞİM SERMAYESİ YATIRIM ORTAKLIKLARI"), ("BİLGİ VE İLETİŞİM", "YAYIMCILIK"),
       ("TOPTAN VE PERAKENDE TİCARET", "PERAKENDE TİCARET"), (A, "VARLIK YÖNETİM ŞİRKETLERİ"),
       ("İDARİ VE DESTEK HİZMET FAALİYETLERİ", "BÜRO YÖNETİMİ VE DİĞER ŞİRKET DESTEK FAALİYETLERİ"),
       (A, "FİNANSAL KİRALAMA VE FAKTORİNG ŞİRKETLERİ"), ("MADENCİLİK VE TAŞ OCAKÇILIĞI", "METAL CEVHERİ MADENCİLİĞİ"),
       (M, "ORMAN ÜRÜNLERİ VE MOBİLYA"),
       ("EĞİTİM SAĞLIK SPOR VE EĞLENCE HİZMETLERİ", "YARATICI SANATLAR GÖSTERİ SANATLARI VE EĞLENCE FAALİYETLERİ"),
       ("İDARİ VE DESTEK HİZMET FAALİYETLERİ", "SEYAHAT ACENTESİ VE TUR OPERATÖRÜ FAALİYETLERİ"),
       (A, "FİNANSMAN ŞİRKETLERİ"), ("MESLEKİ, BİLİMSEL VE TEKNİK FAALİYETLER", "MİMARLIK VE MÜHENDİSLİK FAALİYETLERİ"),
       ("EĞİTİM SAĞLIK SPOR VE EĞLENCE HİZMETLERİ", "İNSAN SAĞLIĞI VE SOSYAL HİZMETLER"),
       ("EĞİTİM SAĞLIK SPOR VE EĞLENCE HİZMETLERİ", "SPOR EĞLENCE BOŞ ZAMANLARI DEĞERLENDİRME HİZMETLERİ"),
       ("MADENCİLİK VE TAŞ OCAKÇILIĞI", "KÖMÜR VE LİNYİT MADENCİLİĞİ"),
       ("MESLEKİ, BİLİMSEL VE TEKNİK FAALİYETLER", "REKLAMCILIK VE PAZAR ARAŞTIRMASI"),
       ("MESLEKİ, BİLİMSEL VE TEKNİK FAALİYETLER", "HUKUK VE MUHASEBE FAALİYETLERİ"),
       ("MADENCİLİK VE TAŞ OCAKÇILIĞI", "HAM PETROL VE DOĞAL GAZ ÇIKARTILMASI"), ("BİLGİ VE İLETİŞİM", "TELEKOMÜNİKASYON"),
       ("MADENCİLİK VE TAŞ OCAKÇILIĞI", "DİĞER MADENCİLİK VE TAŞ OCAKÇILIĞI"),
       ("TARIM, ORMANCILIK VE BALIKÇILIK", "BALIKÇILIK VE SU ÜRÜNLERİ"), ("BİLGİ VE İLETİŞİM", "BİLGİ HİZMET FAALİYETLERİ")]
# KAP detail sectors merged only where they are too small to benchmark
GROUP = {"Holdings and investment companies": [0], "Food, beverage and agriculture": [1, 10, 46],
         "Brokerage houses": [2], "Electricity and gas": [3],
         "Chemicals, pharmaceuticals, petroleum and plastics": [4], "Real estate": [6, 7],
         "Cement, ceramics and glass": [8], "Construction and engineering": [12, 37],
         "Textiles, apparel and leather": [13], "Machinery, electrical equipment and vehicles": [14],
         "Technology and defence": [15, 18], "Paper, wood and other manufacturing": [5, 16, 33],
         "Hotels, restaurants, sports and leisure": [17, 22, 24, 34, 35, 39],
         "Wholesale and retail trade": [19, 28], "Investment trusts": [20, 26], "Basic metals": [21],
         "Transport and rental": [23, 25], "Mining and quarrying": [32, 40, 43, 45],
         "Media and telecommunications": [27, 44, 47], "Business services": [30, 41, 42],
         "Health services": [38], "Financial institutions": [9, 11, 29, 31, 36]}
GROUP_OF = {i: g for g, ids in GROUP.items() for i in ids}
# Companies not found in the directory (unlisted, delisted or renamed). The sector is read
# from the legal name only; ambiguous names are left out on purpose.
NAME_BASED = {2: "C0003 C0020 C0049 C0081 C0138 C0295 C0328 C0351 C0352 C0354 C0356 C0440 C0457 C0481 C0583 C0622 C0653 C0715",
              28: "C0008 C0160", 15: "C0067 C0087 C0148 C0407 C0448 C0526 C0532 C0597 C0598 C0764",
              13: "C0070 C0185 C0249 C0255 C0396 C0719", 14: "C0105 C0217 C0277 C0283 C0455 C0589",
              1: "C0108 C0224 C0231 C0380 C0388 C0549 C0596 C0630 C0631 C0643 C0684", 8: "C0111 C0112 C0206",
              21: "C0130 C0252", 4: "C0135 C0586 C0693 C0758", 0: "C0173 C0273 C0442 C0543 C0557 C0657 C0783",
              27: "C0198 C0665", 19: "C0199 C0271 C0290 C0483 C0505 C0515 C0747 C0774", 33: "C0203 C0508 C0608 C0740",
              25: "C0259 C0294 C0333 C0375 C0703", 10: "C0311 C0784", 6: "C0365 C0413", 3: "C0370 C0522",
              32: "C0398 C0399", 17: "C0416 C0465 C0692", 38: "C0427", 16: "C0478", 7: "C0542 C0714",
              26: "C0574", 34: "C0600", 44: "C0663", 30: "C0765", 43: "C0779"}


def name_hash(s):
    h = 7
    for ch in s.strip():
        h = (h * 31 + ord(ch)) % 1_000_000
    return h


def filings(path):
    f = pd.read_csv(path, sep="|", header=None, names=["user_id", "kap_notification_id", "status", *ITEMS])
    f["status"] = f.status.map(STATUS)
    f["currency_unit"] = "TL"
    f["source_url"] = "https://kap.org.tr/en/api/BildirimPdf/" + f.kap_notification_id.astype(str)
    f["accessed"] = "2026-12-22"
    return f


def sectors(path, profiles):
    c = (profiles.sort_values("fiscal_year").groupby("company_id")
         .agg(company_name=("company_name", "last"), peer_class=("peer_class", "last")).reset_index())
    d = pd.DataFrame([x.split() for x in Path(path).read_text().strip().split(";")], columns=["ticker", "h", "i"])
    c["h"] = c.company_name.map(name_hash)
    c = c.merge(d.astype({"h": int, "i": int}), on="h", how="left", validate="one_to_one")
    c["sector_source"] = np.where(c.i.notna(), "kap_sector_via_public_directory", "")
    for i, ids in NAME_BASED.items():
        m = c.company_id.isin(ids.split())
        assert c.loc[m, "i"].isna().all() and m.sum() == len(ids.split())
        c.loc[m, "i"], c.loc[m, "sector_source"] = i, "inferred_from_company_name"
    fin = c.peer_class.isin(["bank", "finance", "insurance"]) & c.i.isna()
    c.loc[fin, "sector_source"] = "statement_type"
    c["kap_main_sector"] = [KAP[int(i)][0] if i == i else None for i in c.i]
    c["kap_detail_sector"] = [KAP[int(i)][1] if i == i else None for i in c.i]
    c["sector_group"] = [GROUP_OF[int(i)] if i == i else None for i in c.i]
    c.loc[c.peer_class.isin(["bank", "finance", "insurance"]), "sector_group"] = "Financial institutions"
    c.loc[c.peer_class == "spv", ["sector_group", "sector_source"]] = "Sukuk vehicles", "company_name_rule"
    c["sector_source"] = c.sector_source.replace("", "unknown")
    return c.drop(columns=["h", "i", "peer_class"])


def structure(path, profiles):
    """Short/long-term liabilities rescaled to thousand TL with the exact equity ratio per row."""
    k = pd.read_pickle(path)
    k["kap_notification_id"] = k.nid.astype(int)
    m = profiles[["user_id", "kap_notification_id", "equity", "total_assets", "net_income"]].merge(
        k[["kap_notification_id", "cons", "ccy", "stl_n", "ltl_n", "eq_n", "ta_n"]], on="kap_notification_id",
        how="left", validate="one_to_one")
    scale = m.eq_n / m.equity
    snapped = 10.0 ** np.round(np.log10(scale.abs()))
    assert (np.abs(scale / snapped - 1)[m.equity != 0].dropna() < 1e-6).all()
    st, lt, ta = m.stl_n / snapped, m.ltl_n / snapped, m.ta_n / snapped
    ok = (np.abs(st + lt + m.equity - ta) <= 0.001 * ta) & (st >= 0) & (lt >= 0)
    return pd.DataFrame({"user_id": m.user_id, "consolidated": m.cons.eq("Konsolide"),
                         "presentation_unit": m.ccy, "short_term_liabilities": st.where(ok),
                         "long_term_liabilities": lt.where(ok), "balance_identity_holds": ok})


if __name__ == "__main__":
    f_path, s_path, k_path = sys.argv[1:4]
    out = C.ROOT / "data" / "external"
    out.mkdir(parents=True, exist_ok=True)
    p = build_profiles(apply_external=False)
    filings(f_path).to_csv(out / "kap_verified_filings.csv", index=False)
    s = sectors(s_path, p)
    s.to_csv(out / "company_sectors.csv", index=False)
    b = structure(k_path, p)
    b.to_csv(out / "kap_balance_structure.csv", index=False)
    print(s.sector_source.value_counts(), s.sector_group.value_counts(dropna=False), sep="\n")
    print("structure rows valid:", int(b.balance_identity_holds.sum()), "of", len(b))
    print(b.assign(c=p.peer_class.values).groupby("c").balance_identity_holds.agg(["sum", "size"]))
