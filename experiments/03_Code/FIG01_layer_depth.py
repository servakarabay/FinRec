"""FIG01 - LightGCN depth: test NDCG@3 and how alike the company embeddings are (from EXP03F, no new training)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import common

if __name__ == "__main__":
    d = pd.read_csv(common.RESULTS / "EXP03F_depth_diagnostics.csv")
    plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 2, figsize=(3.4, 1.75), dpi=300)
    for a, col, title in ((ax[0], "test_NDCG@3", "Test NDCG@3"), (ax[1], "share_of_lists_in_popularity_order", "Popularity lists (%)")):
        y = d[col] * (100 if "share" in col else 1)
        a.plot(d.layers, y, marker="o", ms=4, lw=1.4, color="#257de0")
        a.set_title(title, fontsize=8, loc="left", color="#191919")
        a.set_xlabel("Layers")
        a.set_xticks(d.layers)
        a.grid(axis="y", lw=.4, color="#d9dce0")
    ax[1].set_ylim(0, 100)
    fig.tight_layout(w_pad=1.2)
    fig.savefig(common.RESULTS / "FIG01_layer_depth.png")
