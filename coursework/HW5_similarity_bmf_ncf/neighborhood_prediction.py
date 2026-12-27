import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.metrics.pairwise import cosine_similarity

df = pd.read_csv("FinRec_HW4_FM_Model_Data.csv")

train = df[df["fiscal_year"] <= 2023]
test = df[df["fiscal_year"] == 2025].copy()

strategies = ["S2", "S3", "S4"]

# Historical company-strategy rating profiles
profiles = train.pivot_table(
    index="company_id",
    columns="strategy_id",
    values="target_rating",
    aggfunc="mean"
).reindex(columns=strategies)

strategy_means = train.groupby(
    "strategy_id"
)["target_rating"].mean()

complete = profiles.dropna()
companies = complete.index.to_numpy()
matrix = complete.to_numpy(dtype=float)

sim = cosine_similarity(matrix)
np.fill_diagonal(sim, -np.inf)

K = 10
neighbors = {}

for i, company in enumerate(companies):
    top = np.argsort(sim[i])[-K:][::-1]
    neighbors[company] = (
        companies[top],
        np.maximum(sim[i, top], 0)
    )

def predict(row):
    company = row["company_id"]
    strategy = row["strategy_id"]

    baseline = strategy_means[strategy]

    if company not in neighbors:
        return baseline

    ids, weights = neighbors[company]
    ratings = profiles.loc[ids, strategy].to_numpy()

    if weights.sum() == 0:
        return baseline

    return np.average(ratings, weights=weights)

test["neighborhood_prediction"] = test.apply(
    predict, axis=1
).clip(1, 5)

test["baseline_prediction"] = test["strategy_id"].map(
    strategy_means
)

print("\n===== NEIGHBORHOOD PREDICTION =====")

for name, col in [
    ("Baseline", "baseline_prediction"),
    ("Neighborhood CF", "neighborhood_prediction")
]:
    mae = mean_absolute_error(
        test["target_rating"], test[col]
    )
    rmse = np.sqrt(mean_squared_error(
        test["target_rating"], test[col]
    ))
    print(f"{name}: MAE={mae:.4f}, RMSE={rmse:.4f}")

print("\nExample predictions:")
print(
    test[[
        "company_id", "strategy_id",
        "target_rating", "neighborhood_prediction"
    ]].head(10).round(3).to_string(index=False)
)

test.to_csv("FinRec_Neighborhood_Predictions.csv", index=False)