import pandas as pd

df = pd.read_csv(
    "FinRec_Improved_Financial_Scoring_EXPERIMENTAL.csv"
)

print("\n===== FINAL FINANCIAL SCORING AUDIT =====")

# 1. Loss-making companies
loss = df[df["Net_Income_1000_TL"] < 0]

print("\nLoss-making company-years:", len(loss))
print("S3 rating distribution:")
print(
    loss["S3_improved_rating"]
    .value_counts(dropna=False)
    .sort_index()
)

# 2. Companies with negative ROA
negative_roa = df[df["ROA"] < 0]

print("\nNegative ROA company-years:", len(negative_roa))
print("S4 rating distribution:")
print(
    negative_roa["S4_improved_rating"]
    .value_counts(dropna=False)
    .sort_index()
)

# 3. Negative equity
negative_equity = df[df["Total_Equity_1000_TL"] < 0]

print("\nNegative equity company-years:", len(negative_equity))
print("S2 rating distribution:")
print(
    negative_equity["S2_improved_rating"]
    .value_counts(dropna=False)
    .sort_index()
)

# 4. Rating availability
print("\n===== SCORING COVERAGE =====")

for strategy in ["S2", "S3", "S4"]:
    col = f"{strategy}_improved_rating"

    print(
        strategy,
        "Available:", df[col].notna().sum(),
        "Missing:", df[col].isna().sum()
    )