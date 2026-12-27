"""
FinRec MF vs FM visualization script.
Run from a folder containing:
  MF_FM_Final_Comparison_Metrics.csv
  MF_FM_Final_Performance_by_Strategy.csv
Outputs PNG charts in the same folder.
"""
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
comparison = pd.read_csv(HERE / "MF_FM_Final_Comparison_Metrics.csv")
by_strategy = pd.read_csv(HERE / "MF_FM_Final_Performance_by_Strategy.csv")

#1: 2025 test MAE and RMSE: baseline, MF, bounded FM.
test = comparison[comparison["split"] == "Test"].set_index("model")
labels = ["Global Mean Baseline", "Standard MF", "FM (bounded)"]
mae = [test.loc[k, "MAE"] for k in labels]
rmse = [test.loc[k, "RMSE"] for k in labels]
x = np.arange(len(labels))
width = 0.36
fig, ax = plt.subplots(figsize=(9, 5))
ax.bar(x - width/2, mae, width, label="MAE")
ax.bar(x + width/2, rmse, width, label="RMSE")
ax.set_xticks(x, labels, rotation=10, ha="right")
ax.set_ylabel("Error (lower is better)")
ax.set_title("2025 Test Performance: Baseline vs MF vs Bounded FM")
ax.legend()
ax.grid(axis="y", alpha=0.25)
fig.tight_layout()
fig.savefig(HERE / "Final_Test_Performance.png", dpi=180)
plt.close(fig)

#2: Raw vs bounded FM: show why the output constraint matters.
labels2 = ["Standard MF", "FM raw", "FM bounded"]
raw_fm = test.loc["FM (raw diagnostic)"]
mf = test.loc["Standard MF"]
bounded_fm = test.loc["FM (bounded)"]
mae2 = [mf["MAE"], raw_fm["MAE"], bounded_fm["MAE"]]
rmse2 = [mf["RMSE"], raw_fm["RMSE"], bounded_fm["RMSE"]]
x = np.arange(len(labels2))
fig, ax = plt.subplots(figsize=(8.5, 5))
ax.bar(x - width/2, mae2, width, label="MAE")
ax.bar(x + width/2, rmse2, width, label="RMSE")
ax.set_xticks(x, labels2)
ax.set_ylabel("Error (lower is better)")
ax.set_title("2025 Test: Effect of FM Rating-Range Constraint")
ax.legend()
ax.grid(axis="y", alpha=0.25)
fig.tight_layout()
fig.savefig(HERE / "FM_Rating_Constraint_Impact.png", dpi=180)
plt.close(fig)

#3: Strategy-wise MAE: MF vs raw FM vs bounded FM.
labels3 = by_strategy["strategy_id"].astype(str).tolist()
x = np.arange(len(labels3))
w = 0.25
fig, ax = plt.subplots(figsize=(8.5, 5))
ax.bar(x - w, by_strategy["MF_MAE"], w, label="Standard MF")
ax.bar(x, by_strategy["FM_raw_MAE"], w, label="FM raw")
ax.bar(x + w, by_strategy["FM_bounded_MAE"], w, label="FM bounded")
ax.set_xticks(x, labels3)
ax.set_xlabel("Strategy")
ax.set_ylabel("MAE (lower is better)")
ax.set_title("2025 Test MAE by Strategy")
ax.legend()
ax.grid(axis="y", alpha=0.25)
fig.tight_layout()
fig.savefig(HERE / "Strategy_Wise_MAE.png", dpi=180)
plt.close(fig)