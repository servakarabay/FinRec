
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

# 1. LOAD DATA
rng = np.random.default_rng(42)
df = pd.read_csv("FinRec_HW4_FM_Model_Data.csv")

train = df[df["fiscal_year"] <= 2023].copy()
val = df[df["fiscal_year"] == 2024].copy()
test = df[df["fiscal_year"] == 2025].copy()

# Use stable company identities across years
companies = sorted(df["company_id"].unique())
strategies = sorted(df["strategy_id"].unique())

company_map = {c: i for i, c in enumerate(companies)}
strategy_map = {s: i for i, s in enumerate(strategies)}

def encode(frame):
    u = frame["company_id"].map(company_map).to_numpy()
    s = frame["strategy_id"].map(strategy_map).to_numpy()
    y = frame["target_rating"].to_numpy(dtype=float)
    return u, s, y

train_u, train_s, train_y = encode(train)
val_u, val_s, val_y = encode(val)
test_u, test_s, test_y = encode(test)

n_users = len(companies)
n_items = len(strategies)

print("Companies:", n_users)
print("Strategies:", n_items)
print("Train:", len(train))
print("Validation:", len(val))
print("Test:", len(test))

# 2. TRAINING-ONLY STRATEGY MEAN BASELINE
global_mean = train_y.mean()
means = np.array([
    train_y[train_s == j].mean()
    if np.any(train_s == j) else global_mean
    for j in range(n_items)
])

# 3. BAYESIAN MATRIX FACTORIZATION
# rating = strategy mean + company factor dot strategy factor + noise

K = 2
sigma2 = 1.0        # Assumed observation noise variance
prior_precision = 1.0

P = rng.normal(0, 0.3, (n_users, K))
Q = rng.normal(0, 0.3, (n_items, K))

user_rows = [
    np.where(train_u == i)[0] for i in range(n_users)
]
item_rows = [
    np.where(train_s == j)[0] for j in range(n_items)
]

seen_users = np.array([
    len(rows) > 0 for rows in user_rows
])

def draw_normal(precision, rhs):
    covariance = np.linalg.inv(precision)
    mean = covariance @ rhs
    L = np.linalg.cholesky(covariance)
    return mean + L @ rng.normal(size=K)

def gibbs_step():
    identity = np.eye(K)

    # Sample company latent factors
    for i, rows in enumerate(user_rows):
        if len(rows) == 0:
            P[i] = rng.normal(
                0, 1 / np.sqrt(prior_precision), K
            )
            continue

        X = Q[train_s[rows]]
        y = train_y[rows] - means[train_s[rows]]

        precision = (
            prior_precision * identity
            + X.T @ X / sigma2
        )
        rhs = X.T @ y / sigma2
        P[i] = draw_normal(precision, rhs)

    # Sample strategy latent factors
    for j, rows in enumerate(item_rows):
        X = P[train_u[rows]]
        y = train_y[rows] - means[j]

        precision = (
            prior_precision * identity
            + X.T @ X / sigma2
        )
        rhs = X.T @ y / sigma2
        Q[j] = draw_normal(precision, rhs)

# 4. GIBBS SAMPLING
burn_in = 150
n_samples = 100
thin = 2

val_samples = []
test_samples = []

print("\n===== BAYESIAN MF TRAINING =====")

total_iterations = burn_in + n_samples * thin

for iteration in range(total_iterations):
    gibbs_step()

    if iteration >= burn_in and (
        iteration - burn_in
    ) % thin == 0:

        val_prediction = (
            means[val_s]
            + np.sum(P[val_u] * Q[val_s], axis=1)
        )

        test_prediction = (
            means[test_s]
            + np.sum(P[test_u] * Q[test_s], axis=1)
        )

        val_samples.append(val_prediction.copy())
        test_samples.append(test_prediction.copy())

    if (iteration + 1) % 50 == 0:
        print(f"Sampling iteration {iteration + 1}/{total_iterations}")

val_samples = np.array(val_samples)
test_samples = np.array(test_samples)

# 5. POSTERIOR MEAN PREDICTIONS
val_pred = np.clip(val_samples.mean(axis=0), 1, 5)
test_pred = np.clip(test_samples.mean(axis=0), 1, 5)

def evaluate(y, pred):
    mae = mean_absolute_error(y, pred)
    rmse = np.sqrt(mean_squared_error(y, pred))
    return mae, rmse

print("\n===== VALIDATION RESULTS (2024) =====")
print("BMF MAE, RMSE:", evaluate(val_y, val_pred))

print("\n===== TEST RESULTS (2025) =====")

baseline = means[test_s]
baseline_mae, baseline_rmse = evaluate(test_y, baseline)
bmf_mae, bmf_rmse = evaluate(test_y, test_pred)

print(f"Baseline | MAE: {baseline_mae:.4f} | RMSE: {baseline_rmse:.4f}")
print(f"BMF      | MAE: {bmf_mae:.4f} | RMSE: {bmf_rmse:.4f}")

# 6. POSTERIOR UNCERTAINTY
lower = np.quantile(test_samples, 0.025, axis=0)
upper = np.quantile(test_samples, 0.975, axis=0)

results = test[[
    "company_id", "fiscal_year",
    "strategy_id", "target_rating"
]].copy()

results["bmf_prediction"] = test_pred
results["posterior_lower_95"] = lower
results["posterior_upper_95"] = upper
results["posterior_width"] = upper - lower
results["company_seen_in_training"] = seen_users[test_u]
results["absolute_error"] = abs(
    results["target_rating"] - test_pred
)

print("\n===== POSTERIOR UNCERTAINTY EXAMPLES =====")
print(results.head(10).round(4).to_string(index=False))

print("\n===== STRATEGY-WISE TEST ERRORS =====")
print(
    results.groupby("strategy_id")["absolute_error"]
    .agg(["count", "mean", "median"])
    .round(4)
)

print("\n===== COLD-START ANALYSIS =====")
print(
    results.groupby("company_seen_in_training")
    ["absolute_error"].agg(["count", "mean"]).round(4)
)

print("\n===== AVERAGE POSTERIOR INTERVAL WIDTH =====")
print(round(results["posterior_width"].mean(), 4))

# ===== BAYESIAN MF POSTERIOR STABILITY =====

import matplotlib.pyplot as plt

# Posterior samples accumulated during Gibbs sampling
running_predictions = np.cumsum(val_samples, axis=0) / (
    np.arange(1, len(val_samples) + 1)[:, None]
)

running_mae = np.array([
    mean_absolute_error(val_y, np.clip(pred, 1, 5))
    for pred in running_predictions
])

fig, axes = plt.subplots(1, 2, figsize=(11, 4))

# 1. Validation MAE stability
axes[0].plot(
    np.arange(1, len(running_mae) + 1),
    running_mae
)

axes[0].set_title("Posterior Mean Validation MAE")
axes[0].set_xlabel("Number of Posterior Samples")
axes[0].set_ylabel("Validation MAE")

# 2. Posterior prediction trace
axes[1].plot(val_samples[:, 0])

axes[1].set_title("Posterior Prediction Trace (Example)")
axes[1].set_xlabel("Saved Posterior Sample")
axes[1].set_ylabel("Predicted Rating")

plt.tight_layout()

plt.savefig(
    "Figure_BMF_Posterior_Stability.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("\n===== POSTERIOR STABILITY CHECK =====")
print("Saved posterior samples:", len(val_samples))
print("First 20 sample running MAE:", round(running_mae[19], 4))
print("Final running MAE:", round(running_mae[-1], 4))
print("Last 20 MAE range:",
      round(np.ptp(running_mae[-20:]), 6))
