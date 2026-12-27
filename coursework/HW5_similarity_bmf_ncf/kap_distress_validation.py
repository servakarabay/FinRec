import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

financial = pd.read_csv(
    "FinRec_HW4_Financial_Features_UNLABELED.csv"
)

ateks = financial[
    financial["Company_Name"].str.contains(
        "AKIN TEKSTİL", case=False, na=False
    )
].copy()

ateks = ateks[ateks["Fiscal_Year"] <= 2024]

columns = [
    "Company_Name",
    "Fiscal_Year",
    "Debt_to_Equity",
    "Net_Profit_Margin",
    "ROA",
    "Total_Equity_1000_TL",
    "Net_Income_1000_TL"
]

print("\n===== ATEKS PRE-EVENT FINANCIAL ANALYSIS =====")
print(
    ateks[columns]
    .sort_values("Fiscal_Year")
    .to_string(index=False)
)

ratings = pd.read_csv("FinRec_HW4_FM_Model_Data.csv")

print("\n===== AVAILABLE COMPANY IDENTIFIERS =====")
print(financial.columns.tolist())

print("\n===== ATEKS FINANCIAL SCORES =====")
print(
    ateks[[
        "Company_Name",
        "Fiscal_Year",
        "Debt_to_Equity",
        "Net_Profit_Margin",
        "ROA"
    ]].tail(2).to_string(index=False)
)

print("\n===== RATING DATA COLUMNS =====")
print(ratings.columns.tolist())

print("\n===== ATEKS STRATEGY RATINGS =====")

# Find the company ID of ATEKS in the financial file
ateks_id = ateks["Company_ID"].iloc[0]

print("ATEKS Company ID:", ateks_id)

# Select the same company in the model file
ateks_ratings = ratings[
    (ratings["company_id"] == ateks_id) &
    (ratings["fiscal_year"].isin([2023, 2024]))
].copy()

print("\n2023–2024 Strategy Ratings:")

print(
    ateks_ratings[
        ["company_id", "fiscal_year",
         "strategy_id", "target_rating"]
    ]
    .sort_values(["fiscal_year", "strategy_id"])
    .to_string(index=False)
)

import numpy as np

print("\n===== ATEKS ID MATCHING =====")

features = {
    "Debt_to_Equity": "debt_to_equity",
    "Net_Profit_Margin": "net_profit_margin",
    "ROA": "roa"
}

for year in [2023, 2024]:

    original = ateks[ateks["Fiscal_Year"] == year].iloc[0]

    candidates = ratings[
        ratings["fiscal_year"] == year
    ].drop_duplicates("user_id").copy()

    # All financial ratios must match
    mask = np.ones(len(candidates), dtype=bool)

    for source_col, rating_col in features.items():
        mask &= np.isclose(
            candidates[rating_col].to_numpy(dtype=float),
            float(original[source_col]),
            rtol=1e-5,
            atol=1e-8,
            equal_nan=False
        )

    matches = candidates.loc[mask]

    print(f"\nYear: {year}")
    print("Matching company-year records:", len(matches))

    print(
        matches[
            ["company_id", "user_id", "statement_type",
             "debt_to_equity", "net_profit_margin", "roa"]
        ].to_string(index=False)
    )

    if len(matches) == 1:
        matched_id = matches.iloc[0]["company_id"]

        print("\nStrategy ratings:")
        print(
            ratings[
                (ratings["company_id"] == matched_id) &
                (ratings["fiscal_year"] == year)
            ][["strategy_id", "target_rating"]]
            .sort_values("strategy_id")
            .to_string(index=False)
        )
    else:
        print("Unique identification not established.")

        print("\n===== ADDITIONAL KAP DISTRESS CASES =====")

companies = {
    "MEGAP": "MEGA POL",
    "BARMA": "BAREM AMBALAJ",
    "USAK": "UŞAK SERAMİK"
}

for ticker, search_name in companies.items():

    subset = financial[
        financial["Company_Name"].str.contains(
            search_name, case=False, na=False, regex=False
        )
    ].copy()

    print(f"\n===== {ticker} =====")

    if subset.empty:
        print("Company not found in financial dataset.")
        continue

    subset = subset[subset["Fiscal_Year"] <= 2025]

    columns = [
        "Company_Name",
        "Fiscal_Year",
        "Debt_to_Equity",
        "Net_Profit_Margin",
        "ROA",
        "Total_Equity_1000_TL",
        "Net_Income_1000_TL"
    ]

    print(
        subset[columns]
        .sort_values("Fiscal_Year")
        .tail(4)
        .round(4)
        .to_string(index=False)
    )
    print("\n===== MULTIPLE COMPANY RATING VALIDATION =====")

cases = {
    "MEGAP": ("MEGA POL", 2023),
    "BARMA": ("BAREM AMBALAJ", 2025),
    "USAK": ("UŞAK SERAMİK", 2025)
}

for ticker, (name, year) in cases.items():

    source = financial[
        financial["Company_Name"].str.contains(
            name, case=False, na=False, regex=False
        ) &
        (financial["Fiscal_Year"] == year)
    ]

    candidates = ratings[
        ratings["fiscal_year"] == year
    ].drop_duplicates("user_id").copy()

    print(f"\n===== {ticker} ({year}) =====")

    if len(source) != 1:
        print("Unique source record not found.")
        continue

    row = source.iloc[0]

    mask = np.ones(len(candidates), dtype=bool)

    for original, model_col in [
        ("Debt_to_Equity", "debt_to_equity"),
        ("Net_Profit_Margin", "net_profit_margin"),
        ("ROA", "roa")
    ]:
        mask &= np.isclose(
            candidates[model_col].to_numpy(dtype=float),
            float(row[original]),
            rtol=1e-5,
            atol=1e-8
        )

    matches = candidates.loc[mask]

    if len(matches) != 1:
        print("Unique rating match not established.")
        print("Matches:", len(matches))
        continue

    company_id = matches.iloc[0]["company_id"]

    print("Matched company:", company_id)

    scores = ratings[
        (ratings["company_id"] == company_id) &
        (ratings["fiscal_year"] == year)
    ][["strategy_id", "target_rating"]]

    print(scores.sort_values("strategy_id").to_string(index=False))

    print("\n===== HIGH-RATING PREVALENCE CHECK =====")

for year in [2023, 2025]:
    subset = ratings[ratings["fiscal_year"] == year]

    print(f"\n===== {year} =====")

    for strategy in ["S2", "S3", "S4"]:
        s = subset[subset["strategy_id"] == strategy]

        high = (s["target_rating"] >= 4).sum()
        total = len(s)

        print(
            f"{strategy}: {high}/{total} companies "
            f"({high / total:.2%}) have rating >= 4"
        )
        # FIGURE 3 — ATEKS FINANCIAL TRENDS

ateks_plot = ateks.sort_values("Fiscal_Year")

fig, ax = plt.subplots(figsize=(8, 4.5))

ax.plot(
    ateks_plot["Fiscal_Year"],
    ateks_plot["Net_Profit_Margin"] * 100,
    marker="o",
    linewidth=2,
    label="Net Profit Margin"
)

ax.plot(
    ateks_plot["Fiscal_Year"],
    ateks_plot["ROA"] * 100,
    marker="s",
    linewidth=2,
    label="Return on Assets (ROA)"
)

ax.axhline(0, color="gray", linestyle="--", linewidth=1)

ax.set_title("ATEKS Financial Performance (2020–2024)")
ax.set_xlabel("Fiscal Year")
ax.set_ylabel("Percentage (%)")
ax.set_xticks(ateks_plot["Fiscal_Year"])
ax.legend()

plt.tight_layout()
plt.savefig("Figure3_ATEKS_Financial_Trends.png", dpi=300)
plt.show()