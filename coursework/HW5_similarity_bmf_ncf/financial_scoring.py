import pandas as pd
import numpy as np

df = pd.read_csv("FinRec_HW4_FM_Model_Data.csv")

strategies = {
    "S2": ("Reduce Debt", "debt_to_equity"),
    "S3": ("Improve Profitability", "net_profit_margin"),
    "S4": ("Improve Asset Efficiency", "roa")
}

for strategy, (name, feature) in strategies.items():
    subset = df[df["strategy_id"] == strategy]

    print(f"\n===== {strategy}: {name} =====")
    print(f"Financial indicator: {feature}")

    result = subset.groupby("target_rating")[feature].agg(
        ["count", "median", "min", "max"]
    )

    print(result.round(4).to_string())

    print("\n===== DATA QUALITY CHECK =====")

for col in ["debt_to_equity", "net_profit_margin", "roa"]:
    print(f"\n{col}")
    print("Missing values:", df[col].isna().sum())
    print("Negative values:", (df[col] < 0).sum())
    print("Minimum:", df[col].min())
    print("Maximum:", df[col].max())

    print("\n===== EXTREME FINANCIAL VALUES =====")

for col in ["net_profit_margin", "roa", "debt_to_equity"]:
    print(f"\nTop 5 highest: {col}")

    print(
        df.nlargest(5, col)[
            ["company_id", "fiscal_year", "strategy_id",
             col, "target_rating"]
        ].to_string(index=False)
    )

    print(f"\nTop 5 lowest: {col}")

    print(
        df.nsmallest(5, col)[
            ["company_id", "fiscal_year", "strategy_id",
             col, "target_rating"]
        ].to_string(index=False)
    )

    print("\n===== EXTREME COMPANY-YEAR CASES =====")

unique_df = df.drop_duplicates(
    subset=["company_id", "fiscal_year", "statement_type"]
)

for col in ["debt_to_equity", "net_profit_margin", "roa"]:
    print(f"\n===== {col.upper()} =====")

    print("\nHighest 5 values:")
    print(
        unique_df.nlargest(5, col)[
            ["company_id", "fiscal_year", col]
        ].to_string(index=False)
    )

    print("\nLowest 5 values:")
    print(
        unique_df.nsmallest(5, col)[
            ["company_id", "fiscal_year", col]
        ].to_string(index=False)
    )
    financial = pd.read_csv(
    "FinRec_HW4_Financial_Features_UNLABELED.csv"
)

print("\n===== FINANCIAL RATIO VERIFICATION =====")

cases = [
    ("TÜRKİYE SİGORTA", 2025),
    ("KIZILBÜK", 2023),
    ("EMLAK KATILIM VARLIK", 2023),
    ("DİRİTEKS", 2025)
]

for company, year in cases:
    subset = financial[
        financial["Company_Name"].str.contains(
            company, case=False, na=False, regex=False
        )
        & (financial["Fiscal_Year"] == year)
    ]

    print(f"\n===== {company} ({year}) =====")

    if subset.empty:
        print("Company not found.")
        continue

    columns = [
        "Company_Name",
        "Revenue_1000_TL",
        "Net_Income_1000_TL",
        "Total_Assets_1000_TL",
        "Total_Equity_1000_TL",
        "Net_Profit_Margin",
        "Debt_to_Equity",
        "ROA",
        "Review_Flag"
    ]

    print(subset[columns].to_string(index=False))

    print("\n===== FINANCIAL RELIABILITY CHECK =====")

# Her şirket-yıl kaydını yalnızca bir kez say
data = financial.drop_duplicates(
    subset=["Company_Name", "Fiscal_Year"]
).copy()

# Finansal oranları kontrol et
data["tiny_revenue"] = (
    data["Revenue_1000_TL"].abs()
    < 0.001 * data["Total_Assets_1000_TL"].abs()
)

data["tiny_equity"] = (
    data["Total_Equity_1000_TL"].abs()
    < 0.01 * data["Total_Assets_1000_TL"].abs()
)

data["extreme_profit_margin"] = (
    data["Net_Profit_Margin"].abs() > 1
)

data["extreme_roa"] = (
    data["ROA"].abs() > 1
)

print("Company-year observations:", len(data))

for col in [
    "tiny_revenue",
    "tiny_equity",
    "extreme_profit_margin",
    "extreme_roa"
]:
    print(f"{col}: {data[col].sum()}")

    print("\n===== TARGET RATING PERCENTILE CHECK =====")

strategies = {
    "S2": ("debt_to_equity", True),
    "S3": ("net_profit_margin", False),
    "S4": ("roa", False)
}

for strategy, (feature, higher_is_worse) in strategies.items():

    subset = df[
        (df["strategy_id"] == strategy) &
        (df[feature].notna())
    ].copy()

    # Finansal oranları yüzdelik sıralamaya dönüştür
    subset["percentile"] = subset[feature].rank(
    pct=True,
    ascending=higher_is_worse
)

    # Yüzdeliklerden 1–5 ihtiyaç puanı oluştur
    subset["calculated_rating"] = np.ceil(
        subset["percentile"] * 5
    ).clip(1, 5).astype(int)

    accuracy = (
        subset["calculated_rating"] ==
        subset["target_rating"]
    ).mean()

    print(f"\n{strategy} - {feature}")
    print(f"Rating agreement: {accuracy:.2%}")
    print("Actual vs calculated ratings:")
    print(pd.crosstab(
        subset["target_rating"],
        subset["calculated_rating"]
    ))

    print("\n===== YEAR & STATEMENT TYPE RATING CHECK =====")

strategies = {
    "S2": ("debt_to_equity", True),
    "S3": ("net_profit_margin", False),
    "S4": ("roa", False)
}

for strategy, (feature, ascending_order) in strategies.items():

    subset = df[
        (df["strategy_id"] == strategy) &
        (df[feature].notna())
    ].copy()

    subset["percentile"] = (
        subset.groupby(["fiscal_year", "statement_type"])[feature]
        .rank(pct=True, ascending=ascending_order)
    )

    subset["calculated_rating"] = (
        np.ceil(subset["percentile"] * 5)
        .clip(1, 5)
        .astype(int)
    )

    agreement = (
        subset["calculated_rating"] ==
        subset["target_rating"]
    ).mean()

    print(f"\n{strategy}: {agreement:.2%}")

    print("\n===== SCORING SENSITIVITY ANALYSIS =====")

strategies = {
    "S2": ("debt_to_equity", True, 100),
    "S3": ("net_profit_margin", False, 1),
    "S4": ("roa", False, 1)
}

for strategy, (feature, ascending_order, limit) in strategies.items():

    subset = df[
        (df["strategy_id"] == strategy) &
        (df[feature].notna())
    ].copy()

    # Extreme values removed from comparison group
    clean = subset[subset[feature].abs() <= limit].copy()

    # Recalculate ratings using cleaner comparison groups
    clean["new_percentile"] = (
        clean.groupby(["fiscal_year", "statement_type"])[feature]
        .rank(pct=True, ascending=ascending_order)
    )

    clean["new_rating"] = (
        np.ceil(clean["new_percentile"] * 5)
        .clip(1, 5)
        .astype(int)
    )

    clean["rating_changed"] = (
        clean["new_rating"] != clean["target_rating"]
    )

    clean["rating_difference"] = (
        clean["new_rating"] - clean["target_rating"]
    ).abs()

    print(f"\n===== {strategy} =====")
    print("Original observations:", len(subset))
    print("Excluded extreme observations:", len(subset) - len(clean))
    print("Remaining observations:", len(clean))
    print("Ratings changed:", clean["rating_changed"].sum())
    print("Percentage changed:",
          f"{clean['rating_changed'].mean():.2%}")
    print("Average absolute rating difference:",
          round(clean["rating_difference"].mean(), 4))

#grafik part
import matplotlib.pyplot as plt

strategies = ["S2 - Debt", "S3 - Profitability", "S4 - Efficiency"]
changes = [7.32, 15.87, 2.14]

plt.figure(figsize=(7, 4))
bars = plt.bar(strategies, changes)

plt.ylabel("Changed Ratings (%)")
plt.title("Financial Scoring Sensitivity Analysis")
plt.ylim(0, 20)

for bar, value in zip(bars, changes):
    plt.text(
        bar.get_x() + bar.get_width()/2,
        value + 0.4,
        f"{value:.2f}%",
        ha="center"
    )

plt.tight_layout()
plt.savefig("Figure1_Scoring_Sensitivity.png", dpi=300)
plt.show()

# IMPROVED FINANCIAL SCORING — EXPERIMENTAL VERSION

financial = pd.read_csv("FinRec_HW4_Financial_Features_UNLABELED.csv")

financial["Debt_to_Assets"] = (
    financial["Current_Liabilities_1000_TL"] +
    financial["Noncurrent_Liabilities_1000_TL"]
) / financial["Total_Assets_1000_TL"].where(
    financial["Total_Assets_1000_TL"] > 0
)

financial["Asset_Turnover"] = (
    financial["Revenue_1000_TL"] /
    financial["Total_Assets_1000_TL"].where(
        financial["Total_Assets_1000_TL"] > 0
    )
)

# Extreme denominator values: treat affected ratios as missing
financial.loc[
    financial["Total_Equity_1000_TL"] <= 0,
    "Debt_to_Equity"
] = np.nan

financial.loc[
    financial["Revenue_1000_TL"].abs()
    < 0.001 * financial["Total_Assets_1000_TL"].abs(),
    "Net_Profit_Margin"
] = np.nan

groups = ["Fiscal_Year", "Consolidated_Flag"]

def risk_percentile(column, higher_is_worse=True):
    values = financial[column].replace(
        [np.inf, -np.inf], np.nan
    )

    # Clip extreme values within peer groups
    grouped = values.groupby(
        [financial[c] for c in groups]
    )

    low = grouped.transform(lambda x: x.quantile(0.01))
    high = grouped.transform(lambda x: x.quantile(0.99))

    clipped = values.clip(lower=low, upper=high)

    ranks = clipped.groupby(
        [financial[c] for c in groups]
    ).rank(pct=True)

    if not higher_is_worse:
        ranks = 1 - ranks

    return ranks

financial["S2_risk"] = (
    risk_percentile("Debt_to_Equity", True) +
    risk_percentile("Debt_to_Assets", True)
) / 2

financial["S3_risk"] = (
    risk_percentile("Net_Profit_Margin", False) +
    risk_percentile("ROA", False)
) / 2

financial["S4_risk"] = (
    risk_percentile("ROA", False) +
    risk_percentile("Asset_Turnover", False)
) / 2

for strategy in ["S2", "S3", "S4"]:
    risk = financial[f"{strategy}_risk"]

    financial[f"{strategy}_improved_rating"] = (
        np.ceil(risk * 5).clip(1, 5)
    ).astype("Int64")

# Absolute financial safeguards
# Loss-making companies should not receive a low S3 rating
loss_mask = financial["Net_Income_1000_TL"] < 0

financial.loc[
    loss_mask & financial["S3_improved_rating"].notna(),
    "S3_improved_rating"
] = financial.loc[
    loss_mask & financial["S3_improved_rating"].notna(),
    "S3_improved_rating"
].clip(lower=4)

# Negative equity is treated as a severe leverage warning
negative_equity = financial["Total_Equity_1000_TL"] < 0

financial.loc[
    negative_equity,
    "S2_improved_rating"
] = 5

print("\n===== IMPROVED SCORING SUMMARY =====")

for strategy in ["S2", "S3", "S4"]:
    col = f"{strategy}_improved_rating"
    print(f"\n{strategy}")
    print(financial[col].value_counts(dropna=False).sort_index())

financial.to_csv(
    "FinRec_Improved_Financial_Scoring_EXPERIMENTAL.csv",
    index=False
)

print("\nExperimental improved scoring file saved.")

# OLD VS IMPROVED SCORING — CASE STUDY

cases = {
    "ATEKS": ("AKIN TEKSTİL", 2023),
    "MEGAP": ("MEGA POL", 2023),
    "BARMA": ("BAREM AMBALAJ", 2025),
    "USAK": ("UŞAK SERAMİK", 2025)
}

old_scores = {
    "ATEKS": [3, 5, 4],
    "MEGAP": [5, 3, 3],
    "BARMA": [5, 3, 3],
    "USAK": [4, 3, 3]
}

print("\n===== OLD VS IMPROVED SCORING =====")

for ticker, (name, year) in cases.items():

    company = financial[
        financial["Company_Name"].str.contains(
            name, case=False, na=False, regex=False
        ) &
        (financial["Fiscal_Year"] == year)
    ]

    print(f"\n{ticker} ({year})")

    if len(company) != 1:
        print("Unique company record not found.")
        continue

    row = company.iloc[0]

    for i, strategy in enumerate(["S2", "S3", "S4"]):
        new = row[f"{strategy}_improved_rating"]
        old = old_scores[ticker][i]

        print(f"{strategy}: Old = {old}, Improved = {new}")

        # ===== OLD VS IMPROVED SCORING — FULL DATASET =====

original = pd.read_csv(
    "FinRec_HW4_Financial_Features_UNLABELED.csv"
)

improved = pd.read_csv(
    "FinRec_Improved_Financial_Scoring_EXPERIMENTAL.csv"
)

ratings_data = pd.read_csv(
    "FinRec_HW4_FM_Model_Data.csv"
)

model_profiles = ratings_data.drop_duplicates("user_id")

strategies = ["S2", "S3", "S4"]
results = []
matched = 0
unmatched = 0
ambiguous = 0

# Match the original company profiles using all 3 financial ratios
for idx, row in original.iterrows():

    year = row["Fiscal_Year"]

    candidates = model_profiles[
        model_profiles["fiscal_year"] == year
    ]

    mask = np.ones(len(candidates), dtype=bool)

    for source_col, model_col in [
        ("Debt_to_Equity", "debt_to_equity"),
        ("Net_Profit_Margin", "net_profit_margin"),
        ("ROA", "roa")
    ]:
        value = row[source_col]

        if pd.isna(value):
            mask &= candidates[model_col].isna().to_numpy()
        else:
            mask &= np.isclose(
                candidates[model_col].to_numpy(dtype=float),
                float(value),
                rtol=1e-5,
                atol=1e-8,
                equal_nan=False
            )

    matches = candidates.loc[mask]

    if len(matches) == 0:
        unmatched += 1
        continue

    if len(matches) > 1:
        ambiguous += 1
        continue

    matched += 1
    company_year_id = matches.iloc[0]["user_id"]

    company_ratings = ratings_data[
        ratings_data["user_id"] == company_year_id
    ]

    for strategy in strategies:

        old = company_ratings[
            company_ratings["strategy_id"] == strategy
        ]["target_rating"]

        if old.empty:
            continue

        new = improved.loc[
            idx, f"{strategy}_improved_rating"
        ]

        results.append({
            "Company_Name": row["Company_Name"],
            "Year": year,
            "Strategy": strategy,
            "Old_Rating": old.iloc[0],
            "Improved_Rating": new
        })

comparison = pd.DataFrame(results)

comparison["Old_Rating"] = pd.to_numeric(
    comparison["Old_Rating"], errors="coerce"
)

comparison["Improved_Rating"] = pd.to_numeric(
    comparison["Improved_Rating"], errors="coerce"
)

print("\n===== FULL DATASET SCORING COMPARISON =====")
print("Matched company-years:", matched)
print("Unmatched company-years:", unmatched)
print("Ambiguous company-years:", ambiguous)

for strategy in strategies:

    subset = comparison[
        comparison["Strategy"] == strategy
    ]

    valid = subset.dropna(
        subset=["Old_Rating", "Improved_Rating"]
    )

    changed = (
        valid["Old_Rating"] != valid["Improved_Rating"]
    ).sum()

    print(f"\n{strategy}")
    print("Valid comparisons:", len(valid))
    print("Changed ratings:", changed)
    print(
        "Changed percentage:",
        round(100 * changed / len(valid), 2)
        if len(valid) else "N/A"
    )
    print(
        "Missing improved ratings:",
        subset["Improved_Rating"].isna().sum()
    )

comparison.to_csv(
    "FinRec_Old_vs_Improved_Comparison.csv",
    index=False
)

print("\nComparison saved.")

# ===== SCORING COMPARISON VALIDATION =====

print("\n===== SCORING COMPARISON VALIDATION =====")

same_order = (
    original["Company_ID"].fillna("").astype(str).reset_index(drop=True)
    == improved["Company_ID"].fillna("").astype(str).reset_index(drop=True)
) & (
    original["Fiscal_Year"].reset_index(drop=True)
    == improved["Fiscal_Year"].reset_index(drop=True)
)

print("Rows in same order:", same_order.sum(), "/", len(same_order))

print("\nMissing improved ratings in full dataset:")
for strategy in ["S2", "S3", "S4"]:
    col = f"{strategy}_improved_rating"

    print(
        strategy,
        improved[col].isna().sum()
    )

print("\nMissing improved ratings in matched comparisons:")
for strategy in ["S2", "S3", "S4"]:
    s = comparison[comparison["Strategy"] == strategy]

    print(
        strategy,
        "Matched rows:", len(s),
        "Missing:", s["Improved_Rating"].isna().sum()
    )

print("\nRating changes by direction:")
for strategy in ["S2", "S3", "S4"]:
    s = comparison[
        comparison["Strategy"] == strategy
    ].dropna(subset=["Old_Rating", "Improved_Rating"])

    difference = s["Improved_Rating"] - s["Old_Rating"]

    print(
        strategy,
        "Increased:", (difference > 0).sum(),
        "Decreased:", (difference < 0).sum(),
        "Unchanged:", (difference == 0).sum()
    )

    # ===== STRATEGY RANKING ANALYSIS =====

ranking = ratings_data.pivot_table(
    index=["user_id", "company_id", "fiscal_year"],
    columns="strategy_id",
    values="target_rating",
    aggfunc="first"
).reset_index()

ranking = ranking.dropna(subset=["S2", "S3", "S4"]).copy()

strategies = ["S2", "S3", "S4"]

ranking["Top_Strategy"] = ranking[strategies].idxmax(axis=1)

ranking["Top_Rating"] = ranking[strategies].max(axis=1)

ranking["Has_Tie"] = (
    ranking[strategies].eq(ranking["Top_Rating"], axis=0).sum(axis=1) > 1
)

print("\n===== STRATEGY RANKING ANALYSIS =====")

print("Company-year profiles ranked:", len(ranking))

print("\nTop strategy distribution (ties assigned to first strategy):")
print(ranking["Top_Strategy"].value_counts())

print("\nProfiles with tied top ratings:")
print(ranking["Has_Tie"].sum())

print("\nExample rankings:")
print(
    ranking[
        ["company_id", "fiscal_year", "S2", "S3", "S4",
         "Top_Strategy", "Has_Tie"]
    ].head(10).to_string(index=False)
)

ranking.to_csv("FinRec_Strategy_Ranking.csv", index=False)

# ===== TIE-AWARE STRATEGY RANKING =====

top_scores = ranking[["S2", "S3", "S4"]]

top_mask = top_scores.eq(top_scores.max(axis=1), axis=0)

ranking["Number_of_Top_Strategies"] = top_mask.sum(axis=1)

ranking["Top_Strategies"] = top_mask.apply(
    lambda row: ", ".join(row.index[row]),
    axis=1
)

print("\n===== TIE-AWARE RANKING =====")

print("Unique top strategy distribution:")
unique = ranking[ranking["Number_of_Top_Strategies"] == 1]
print(unique["Top_Strategies"].value_counts())

print("\nTwo-way ties:",
      (ranking["Number_of_Top_Strategies"] == 2).sum())

print("Three-way ties:",
      (ranking["Number_of_Top_Strategies"] == 3).sum())

print("\nExample recommendations:")
print(
    ranking[
        ["company_id", "fiscal_year", "S2", "S3", "S4",
         "Top_Strategies"]
    ].head(10).to_string(index=False)
)

ranking.to_csv("FinRec_Strategy_Ranking.csv", index=False)

