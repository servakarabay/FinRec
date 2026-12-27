
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error

# 1. LOAD DATA
df = pd.read_csv("FinRec_HW4_FM_Model_Data.csv")

train = df[df["fiscal_year"] <= 2023].copy()
val = df[df["fiscal_year"] == 2024].copy()
test = df[df["fiscal_year"] == 2025].copy()

features = ["debt_to_equity", "net_profit_margin", "roa"]

# 2. PREPROCESSING (learn only from training data)
X_train = train[features].replace([np.inf, -np.inf], np.nan)
X_val = val[features].replace([np.inf, -np.inf], np.nan)
X_test = test[features].replace([np.inf, -np.inf], np.nan)

lower = X_train.quantile(0.01)
upper = X_train.quantile(0.99)

def clip_features(x):
    return x.clip(lower=lower, upper=upper, axis=1)

X_train = clip_features(X_train)
X_val = clip_features(X_val)
X_test = clip_features(X_test)

imputer = SimpleImputer(strategy="median")
scaler = StandardScaler()

X_train = scaler.fit_transform(imputer.fit_transform(X_train))
X_val = scaler.transform(imputer.transform(X_val))
X_test = scaler.transform(imputer.transform(X_test))

# Include strategy and statement type
categories = ["strategy_id", "statement_type"]

def make_categories(frame):
    return pd.get_dummies(
        frame[categories].astype(str),
        dtype=float
    )

cat_train = make_categories(train)
cat_val = make_categories(val).reindex(
    columns=cat_train.columns, fill_value=0
)
cat_test = make_categories(test).reindex(
    columns=cat_train.columns, fill_value=0
)

X_train = np.column_stack([X_train, cat_train.to_numpy()])
X_val = np.column_stack([X_val, cat_val.to_numpy()])
X_test = np.column_stack([X_test, cat_test.to_numpy()])

y_train = train["target_rating"].to_numpy()
y_val = val["target_rating"].to_numpy()
y_test = test["target_rating"].to_numpy()

print("Train:", len(train))
print("Validation:", len(val))
print("Test:", len(test))

# 3. BASELINE: mean rating per strategy
strategy_means = train.groupby("strategy_id")["target_rating"].mean()
global_mean = train["target_rating"].mean()

baseline_pred = (
    test["strategy_id"]
    .map(strategy_means)
    .fillna(global_mean)
    .to_numpy()
)

def evaluate(y, predictions):
    predictions = np.clip(predictions, 1, 5)
    mae = mean_absolute_error(y, predictions)
    rmse = np.sqrt(mean_squared_error(y, predictions))
    return mae, rmse

# 4. MLP NEURAL NETWORK
model = MLPRegressor(
    hidden_layer_sizes=(32, 16),
    activation="relu",
    solver="adam",
    learning_rate_init=0.001,
    alpha=0.0001,
    random_state=42,
    max_iter=1
)

train_losses = []
val_maes = []
best_val = float("inf")
best_weights = None
patience = 10
wait = 0

print("\n===== NEURAL NETWORK TRAINING =====")

for epoch in range(1, 101):
    model.partial_fit(X_train, y_train)

    train_loss = model.loss_
    val_pred = model.predict(X_val)
    val_mae = evaluate(y_val, val_pred)[0]

    train_losses.append(train_loss)
    val_maes.append(val_mae)

    print(
        f"Epoch {epoch:03d} | "
        f"Training Loss: {train_loss:.6f} | "
        f"Validation MAE: {val_mae:.6f}"
    )

    if val_mae < best_val - 0.0001:
        best_val = val_mae
        best_weights = (
            [w.copy() for w in model.coefs_],
            [b.copy() for b in model.intercepts_]
        )
        wait = 0
    else:
        wait += 1

    if wait >= patience:
        print("Early stopping triggered.")
        break

# Restore best validation model
model.coefs_, model.intercepts_ = best_weights

# 5. TEST EVALUATION
nn_pred = model.predict(X_test)

baseline_mae, baseline_rmse = evaluate(y_test, baseline_pred)
nn_mae, nn_rmse = evaluate(y_test, nn_pred)

print("\n===== TEST RESULTS (2025) =====")
print(f"Baseline | MAE: {baseline_mae:.4f} | RMSE: {baseline_rmse:.4f}")
print(f"MLP      | MAE: {nn_mae:.4f} | RMSE: {nn_rmse:.4f}")

# 6. TRAINING LOSS GRAPH
plt.figure(figsize=(8, 4))
plt.plot(range(1, len(train_losses) + 1), train_losses)
plt.xlabel("Epoch")
plt.ylabel("Training Loss")
plt.title("FinRec MLP - Training Loss Curve")
plt.grid(True)
plt.tight_layout()

plt.savefig("Figure4_NN_Training_Loss.png", dpi=300)
plt.show()

# 7. FINANCIAL ERROR ANALYSIS
results = test[[
    "company_id", "fiscal_year", "strategy_id",
    "target_rating", "debt_to_equity",
    "net_profit_margin", "roa"
]].copy()

results["predicted_rating"] = np.clip(nn_pred, 1, 5)
results["absolute_error"] = abs(
    results["target_rating"] - results["predicted_rating"]
)

print("\n===== STRATEGY-WISE ERRORS =====")
print(
    results.groupby("strategy_id")["absolute_error"]
    .agg(["count", "mean", "median"])
    .round(4)
)

print("\n===== TOP 10 LARGEST ERRORS =====")
print(
    results.nlargest(10, "absolute_error")
    .round(4)
    .to_string(index=False)
)

# FIGURE 2 — MODEL PERFORMANCE

fig, ax = plt.subplots(figsize=(8, 4.5))

models = ["Baseline", "MLP", "Bayesian MF"]
mae = [1.2078, 0.9881, 1.0680]
rmse = [1.4191, 1.2005, 1.3224]

x = np.arange(len(models))
width = 0.35

bars1 = ax.bar(x - width/2, mae, width, label="MAE")
bars2 = ax.bar(x + width/2, rmse, width, label="RMSE")

ax.bar_label(bars1, fmt="%.3f", padding=3)
ax.bar_label(bars2, fmt="%.3f", padding=3)

ax.set_xticks(x, models)
ax.set_ylabel("Prediction Error (Lower is Better)")
ax.set_title("Model Performance on 2025 Test Data")
ax.legend()
ax.set_ylim(0, 1.7)

plt.tight_layout()
plt.savefig("Figure2_Model_Performance.png", dpi=300)
plt.show()