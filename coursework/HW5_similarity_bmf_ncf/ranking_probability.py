import pandas as pd
import numpy as np

ranking = pd.read_csv("FinRec_Strategy_Ranking.csv")

# ===== SOFTMAX PROBABILITY-LIKE SCORING =====

scores = ranking[["S2", "S3", "S4"]].to_numpy(dtype=float)

temperature = 1.0

scaled = scores / temperature
scaled -= scaled.max(axis=1, keepdims=True)

exp_scores = np.exp(scaled)
weights = exp_scores / exp_scores.sum(axis=1, keepdims=True)

for i, strategy in enumerate(["S2", "S3", "S4"]):
    ranking[f"{strategy}_weight"] = weights[:, i]

print("\n===== PROBABILITY-LIKE STRATEGY SCORING =====")

print(
    ranking[
        ["company_id", "fiscal_year",
         "S2", "S3", "S4",
         "S2_weight", "S3_weight", "S4_weight"]
    ].head(10).round(3).to_string(index=False)
)

print(
    "\nWeight sums valid:",
    np.allclose(weights.sum(axis=1), 1.0)
)

ranking.to_csv(
    "FinRec_Strategy_Ranking_ProbabilityWeights.csv",
    index=False
)

print("\nSaved successfully!")