import pandas as pd
import numpy as np

from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import (
    cosine_similarity,
    euclidean_distances
)

# 1. Load dataset
df = pd.read_csv("FinRec_HW4_FM_Model_Data.csv")

# 2. One row per company-year
data = df.drop_duplicates(subset=["user_id"]).copy()

# 3. Compare companies within the same year and statement type
data = data[
    (data["fiscal_year"] == 2025) &
    (data["statement_type"] == "general")
].copy()

features = [
    "debt_to_equity",
    "net_profit_margin",
    "roa"
]

# 4. Remove records with missing financial features
data = data.dropna(subset=features).reset_index(drop=True)

print("Companies included:", len(data))

# 5. Limit the influence of extreme values
X = data[features].copy()

for col in features:
    lower = X[col].quantile(0.01)
    upper = X[col].quantile(0.99)
    X[col] = X[col].clip(lower, upper)

# 6. Standardize financial features
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# 7. Cosine similarity
cosine_matrix = cosine_similarity(X_scaled)

# 8. Euclidean distance
euclidean_matrix = euclidean_distances(X_scaled)

# 9. Pearson correlation between company profiles
pearson_matrix = np.corrcoef(X_scaled)

# 10. Select an example company
company_index = 0
company_id = data.loc[company_index, "company_id"]

results = pd.DataFrame({
    "company_id": data["company_id"],
    "cosine_similarity": cosine_matrix[company_index],
    "pearson_correlation": pearson_matrix[company_index],
    "euclidean_distance": euclidean_matrix[company_index]
})

# Exclude the company itself
results = results[
    results["company_id"] != company_id
]

# Rank most similar companies
results = results.sort_values(
    "cosine_similarity",
    ascending=False
)

print("\n===== SIMILARITY ANALYSIS =====")
print("Reference company:", company_id)

print("\nTop 10 most similar companies:")
print(results.head(10).round(4).to_string(index=False))

print("\n===== FINANCIAL PROFILE COMPARISON =====")

top_ids = [company_id] + results.head(5)["company_id"].tolist()

comparison = data[
    data["company_id"].isin(top_ids)
][
    ["company_id", "debt_to_equity",
     "net_profit_margin", "roa"]
].copy()

comparison["order"] = comparison["company_id"].map(
    {cid: i for i, cid in enumerate(top_ids)}
)

comparison = comparison.sort_values("order").drop(
    columns="order"
)

print(comparison.round(6).to_string(index=False))
print("\n===== SIMILARITY METHOD COMPARISON =====")

methods = {
    "Cosine Similarity": (
        "cosine_similarity", False
    ),
    "Pearson Correlation": (
        "pearson_correlation", False
    ),
    "Euclidean Distance": (
        "euclidean_distance", True
    )
}

for method, (column, ascending) in methods.items():

    top5 = results.sort_values(
        column,
        ascending=ascending
    ).head(5)

    print(f"\n===== {method} =====")

    print(
        top5[["company_id", column]]
        .round(6)
        .to_string(index=False)
    )

