"""Static charts from the output tables:  python run_charts.py   (needs matplotlib)"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from finrec import FinRecAdvisor
from finrec import config as C

OUT = C.OUTPUTS / "charts"
OUT.mkdir(exist_ok=True)
S1, S2, S3, INK, SUB, GRID, MUTE = "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e6e6e6", "#c9c9c9"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": SUB, "xtick.color": SUB,
                     "ytick.color": INK, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "ytick.major.size": 0, "xtick.major.size": 0, "figure.dpi": 150})
read = lambda n: pd.read_csv(C.OUTPUTS / n, encoding="utf-8-sig")


def titles(fig, title, sub):
    fig.text(0.02, 0.975, title, fontsize=12, weight="bold", va="top")
    fig.text(0.02, 0.925, sub, fontsize=9, color=SUB, va="top")


def finish(fig, name, top=0.86):
    fig.tight_layout(rect=(0, 0, 1, top))
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)


m = read("16_all_models_common_protocol.csv").query("split == 'test'")
DROP = ["Rule v2 (quintile)", "Shrunk persistence (50% to mean)", "Lagged feature-kNN"]
m = m[~m.model.isin(DROP) & ~((m.scenario == "B_history_only") & (m.model == "Strategy mean"))]
m = m.sort_values(["scenario", "Top1_accuracy"], ascending=[False, True])

fig, axes = plt.subplots(2, 1, figsize=(8, 7.6), sharex=True, gridspec_kw={"height_ratios": [(m.scenario == s).sum() for s in ("A_current_ratios", "B_history_only")]})
for ax, s, t in zip(axes, ("A_current_ratios", "B_history_only"), ("Current-year ratios available", "Only 2020-2023 or last-year information available")):
    d = m[m.scenario == s]
    used = d.model.isin(["Rule v2 (continuous)", "Feature-kNN", "Lagged ridge"])
    ax.hlines(d.model, 0.4, d.Top1_accuracy, color=GRID, lw=2)
    ax.scatter(d.Top1_accuracy, d.model, s=60, color=[S1 if u else "#8a8a8a" for u in used], zorder=3)
    for y, v in zip(d.model, d.Top1_accuracy):
        ax.annotate(f"{v:.0%}", (v, y), xytext=(8, 0), textcoords="offset points", va="center")
    ax.set_title(t, loc="left", fontsize=9.5, color=SUB)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0%}")
    ax.set_xlim(0.4, 1)
axes[1].set_xlabel("Companies whose top strategy matches the original rating")
fig.text(0.98, 0.925, "Blue = used in the engine", fontsize=9, color=SUB, va="top", ha="right")
titles(fig, "Models that see the current ratios rank far better than ID-based models", "Top-1 accuracy, 2025 test, 602 companies")
finish(fig, "01_model_comparison.png", 0.9)

names = ["Rule v2 (continuous)", "Feature-kNN", "NeuMF hybrid (saved)", "HW4 FM (saved)", "HW3 SVD", "HW3 NMF", "Random walk with restart", "DeepWalk", "Bayesian MF (saved)"]
d = m.drop_duplicates("model").set_index("model").loc[names[::-1]]
fig, ax = plt.subplots(figsize=(8, 4.8))
left = 0
for k, c, n in (("top1_share_S2", S1, "Reduce Debt"), ("top1_share_S3", S2, "Improve Profitability"), ("top1_share_S4", S3, "Improve Asset Efficiency")):
    ax.barh(d.index, d[k], left=left, color=c, height=.6, edgecolor="white", linewidth=1.5, label=n)
    for y, (v, l) in enumerate(zip(d[k], left if hasattr(left, "__iter__") else [0] * len(d))):
        if v > 0.08:
            ax.text(l + v / 2, y, f"{v:.0%}", ha="center", va="center", color="white" if c == S1 else INK, fontsize=8.5)
    left = left + d[k]
ax.xaxis.set_visible(False)
ax.spines["bottom"].set_visible(False)
ax.legend(ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(0.42, 0.0))
titles(fig, "Two coursework models give almost every company the same strategy", "Share of companies per top-ranked strategy, 2025 test")
finish(fig, "02_strategy_distribution.png")

d = read("19_sub_strategy_status_summary.csv").set_index("name")
d = d.assign(evaluated=lambda x: x["Data needed"] < 300).query("evaluated").sort_values("Recommended")
fig, ax = plt.subplots(figsize=(8, 3.8))
ax.barh(d.index, d.Recommended, color=S1, height=.55)
for y, v in enumerate(d.Recommended):
    ax.text(v + 2, y, f"{v}", va="center")
ax.xaxis.set_visible(False)
ax.spines["bottom"].set_visible(False)
titles(fig, "Sub-strategies recommended to 2025 companies", "Number of 603 non-financial companies. Five other sub-strategies need statement lines missing from the bulk data.")
finish(fig, "03_sub_strategies.png", 0.84)

o = FinRecAdvisor().optimize(company_id="C0063", fiscal_year=2024)
f = pd.DataFrame(o["pareto_front"])
b = o["balanced_plan"]
fig, ax = plt.subplots(figsize=(8, 4.8))
levels = sorted(f.operating_effort_points.unique())
for lv, c, n in ((levels[0], MUTE, "No margin improvement"), (levels[len(levels) // 2], "#7fb2ec", None), (levels[-1], S1, None)):
    q = f[f.operating_effort_points == lv].sort_values("capital_effort")
    ax.plot(100 * q.capital_effort, q.composite_score, color=c, lw=2)
    ax.annotate(n or f"Net margin +{lv:.1f} points", (100 * q.capital_effort.iloc[-1], q.composite_score.iloc[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8.5)
ax.scatter(100 * b["capital_effort"], b["composite_score"], s=80, color=S2, edgecolor="white", linewidth=2, zorder=4)
ax.annotate("Balanced plan", (100 * b["capital_effort"], b["composite_score"]), xytext=(4, -15), textcoords="offset points")
ax.axhline(C.COMPOSITE_HIGH_CUT, color=SUB, lw=1, ls=(0, (4, 3)))
ax.text(100 * f.capital_effort.max() * 1.27, C.COMPOSITE_HIGH_CUT + 0.4, "High from 70", color=SUB, fontsize=8.5, va="bottom", ha="right")
ax.set_xlim(-0.5, 100 * f.capital_effort.max() * 1.28)
ax.grid(axis="y", color=GRID, lw=.8)
ax.tick_params(axis="y", labelcolor=SUB)
ax.set_xlabel("Capital effort, % of total assets (new equity + half of assets sold)")
ax.set_ylabel("Composite vulnerability (0-100)")
titles(fig, "Capital and margin effort are substitutes: Arena Bilgisayar, FY2024", "Efficient combinations only. Hypothetical calculation, not a forecast.")
finish(fig, "04_tradeoff_example.png")
print("4 charts written")
