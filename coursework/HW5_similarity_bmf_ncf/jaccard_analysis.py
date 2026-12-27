import numpy as np
import pandas as pd

df = pd.read_csv("FinRec_HW4_FM_Model_Data.csv")

# 2025 şirket profilleri
data = (
    df[df["fiscal_year"] == 2025]
    .drop_duplicates("user_id")
    .copy()
)

# Finansal durumları binary göstergelere dönüştür
data["high_debt"] = data["debt_to_equity"] > 1
data["very_high_debt"] = data["debt_to_equity"] > 2
data["loss_margin"] = data["net_profit_margin"] < 0
data["low_margin"] = data["net_profit_margin"] < 0.05
data["negative_roa"] = data["roa"] < 0
data["low_roa"] = data["roa"] < 0.05

features = [
    "high_debt", "very_high_debt",
    "loss_margin", "low_margin",
    "negative_roa", "low_roa"
]

# Eksik oranlar yanlışlıkla False kabul edilmesin
data = data.dropna(
    subset=["debt_to_equity", "net_profit_margin", "roa"]
).copy()

reference = data[data["company_id"] == "C0002"]

if len(reference) != 1:
    raise ValueError("C0002 için tekil 2025 kaydı bulunamadı.")

ref = reference[features].iloc[0].to_numpy(dtype=bool)
matrix = data[features].to_numpy(dtype=bool)

intersection = np.logical_and(matrix, ref).sum(axis=1)
union = np.logical_or(matrix, ref).sum(axis=1)

data["jaccard_similarity"] = np.divide(
    intersection,
    union,
    out=np.full(len(data), np.nan),
    where=union != 0
)

top5 = (
    data[data["company_id"] != "C0002"]
    .sort_values("jaccard_similarity", ascending=False)
    .head(5)
)

print("\n===== JACCARD SIMILARITY =====")
print("Reference company: C0002")
print("Reference financial flags:")
print(reference[features].to_string(index=False))

print("\nTop 5 similar companies:")
print(
    top5[
        ["company_id", "jaccard_similarity",
         "debt_to_equity", "net_profit_margin", "roa"]
    ].round(4).to_string(index=False)
)

print("\nUndefined Jaccard scores:", data["jaccard_similarity"].isna().sum())

top5.to_csv("FinRec_Jaccard_Top5.csv", index=False)