"""
Combine distribution (A2) and confusion matrix (A2) into one vertical figure.

Row (a): Distribution comparison — Expected Range vs Actual Range (P1–P99)
         + In-Range accuracy bar.
Row (b): Confusion matrix heatmap.

Labels (a) and (b) mark the two vertically aligned panels.
Output: Figures/combined/A2_combined.png
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns

# ---------------------------------------------------------------------------
# Path resolution (relative to project root, i.e. parent of src/)
# ---------------------------------------------------------------------------
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(script_dir))

DATA_DIR = os.path.join(project_root, "Data")
OUT_DIR = os.path.join(project_root, "Figures", "combined")
os.makedirs(OUT_DIR, exist_ok=True)

DIST_CSV = os.path.join(DATA_DIR, "A2_distribution_summary.csv")
CM_CSV = os.path.join(DATA_DIR, "A2_confusion_matrix.csv")
OUT_PNG = os.path.join(OUT_DIR, "A2_combined.png")

# ---------------------------------------------------------------------------
# Plotting
# ---------------------------------------------------------------------------
fig = plt.figure(figsize=(14, 16))
gs = fig.add_gridspec(2, 1, height_ratios=[1.3, 1.0], hspace=0.30)

# ===== Row (a) — Distribution (two internal sub-panels) =====================
gs_a = gs[0, 0].subgridspec(1, 2, width_ratios=[3.2, 1], wspace=0.15)
ax_dist = fig.add_subplot(gs_a[0, 0])
ax_inrange = fig.add_subplot(gs_a[0, 1])

# --- Load distribution data ---
df = pd.read_csv(DIST_CSV)
y = np.arange(len(df))[::-1]  # ONE on top, SIXTEEN on bottom

# --- Panel 1: Expected Range vs Actual Range ---
for i, row in df.iterrows():
    yi = y[i]

    # Expected range (semi-transparent blue box)
    exp_w = row["expected_max"] - row["expected_min"]
    ax_dist.barh(
        yi,
        exp_w,
        left=row["expected_min"],
        height=0.62,
        color="#3498db",
        alpha=0.22,
        edgecolor="#2980b9",
        linewidth=1.2,
        zorder=1,
    )

    # Actual Min–Max (thin line + red x markers)
    ax_dist.plot(
        [row["actual_min"], row["actual_max"]],
        [yi, yi],
        color="#95a5a6",
        linewidth=1.2,
        linestyle="-",
        zorder=2,
    )
    ax_dist.scatter(
        [row["actual_min"], row["actual_max"]],
        [yi, yi],
        color="#e74c3c",
        marker="x",
        s=22,
        zorder=3,
    )

    # Actual P1–P99 (solid orange bar)
    p_w = row["p99"] - row["p1"]
    ax_dist.barh(
        yi,
        max(p_w, 8),
        left=row["p1"],
        height=0.28,
        color="#e67e22",
        alpha=0.92,
        edgecolor="#a04000",
        linewidth=0.8,
        zorder=4,
    )

    # Actual Median (black dot with white edge)
    ax_dist.scatter(
        row["actual_median"],
        yi,
        color="#111111",
        edgecolor="white",
        linewidth=0.8,
        s=40,
        zorder=5,
    )

ax_dist.set_xlim(-80, 4175)
ax_dist.set_xticks(list(range(0, 4096, 512))[:-1] + [4095])
ax_dist.set_yticks(y)
ax_dist.set_yticklabels(df["label"], fontsize=10, fontweight="bold")
ax_dist.set_xlabel(
    "12-bit Analog ADC Value (0 – 4095)", fontsize=11, fontweight="bold", labelpad=8
)
ax_dist.set_ylabel("Class (label)", fontsize=11, fontweight="bold")
ax_dist.set_title(
    "Expected Range vs Actual Distribution (P1–P99, Median & Outlier)",
    fontsize=12,
    fontweight="bold",
    pad=10,
)
ax_dist.grid(axis="x", linestyle="--", alpha=0.45, zorder=0)

legend_handles = [
    mpatches.Patch(
        facecolor="#3498db",
        alpha=0.22,
        edgecolor="#2980b9",
        label="Expected Range (min–max)",
    ),
    mpatches.Patch(
        facecolor="#e67e22",
        alpha=0.92,
        edgecolor="#a04000",
        label="Actual P1–P99",
    ),
    plt.Line2D(
        [0], [0], marker="o", color="w",
        label="Actual Median",
        markerfacecolor="#111111",
        markeredgecolor="white",
        markersize=7,
    ),
    plt.Line2D(
        [0], [0], marker="x", color="#e74c3c",
        linestyle="-", linewidth=1.2,
        label="Actual Min–Max (Outlier)",
        markersize=6,
    ),
]
ax_dist.legend(
    handles=legend_handles, loc="lower right", fontsize=8, frameon=True
)

# --- Panel 2: In-Range (%) bar ---
bar_colors = [
    "#27ae60" if v >= 90 else ("#f39c12" if v >= 50 else "#c0392b")
    for v in df["in_range_pct"]
]
ax_inrange.barh(
    y,
    df["in_range_pct"],
    height=0.55,
    color=bar_colors,
    edgecolor="white",
    linewidth=0.6,
)
ax_inrange.set_xlim(0, 118)
ax_inrange.set_xlabel(
    "In-Range (%)", fontsize=12, fontweight="bold", labelpad=8
)
ax_inrange.set_title(
    "In-Range Accuracy (%)", fontsize=13, fontweight="bold", pad=10
)
ax_inrange.grid(axis="x", linestyle="--", alpha=0.45)

for yi, pct in zip(y, df["in_range_pct"]):
    ax_inrange.text(
        pct + 1.5,
        yi,
        f"{pct:.1f}%",
        va="center",
        ha="left",
        fontsize=9.5,
        fontweight="bold",
        color="#222222",
    )

# ===== Row (b) — Confusion Matrix ==========================================
gs_b = gs[1, 0]
ax_cm = fig.add_subplot(gs_b)

df_cm = pd.read_csv(CM_CSV, index_col="Actual")

total_samples = df_cm.values.sum()
correct_predictions = np.trace(df_cm.values)
accuracy = (correct_predictions / total_samples * 100) if total_samples > 0 else 0

sns.heatmap(
    df_cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    linewidths=0.5,
    linecolor="#e0e0e0",
    cbar_kws={"label": "Number of Samples"},
    ax=ax_cm,
)

ax_cm.set_title(
    f"Confusion Matrix — A2\n"
    f"(Total Samples: {total_samples:,} | Overall Accuracy: {accuracy:.2f}%)",
    fontsize=14,
    fontweight="bold",
    pad=14,
)
ax_cm.set_xlabel("Predicted Class", fontsize=12, fontweight="bold", labelpad=10)
ax_cm.set_ylabel("Actual Class", fontsize=12, fontweight="bold", labelpad=10)
ax_cm.set_xticklabels(
    ax_cm.get_xticklabels(), rotation=45, ha="right", fontsize=10
)
ax_cm.set_yticklabels(
    ax_cm.get_yticklabels(), rotation=0, fontsize=10
)

# ---------------------------------------------------------------------------
# (a) and (b) labels
# ---------------------------------------------------------------------------
fig.text(0.02, 0.94, "(a)", fontsize=16, fontweight="bold", va="top")
fig.text(0.02, 0.44, "(b)", fontsize=16, fontweight="bold", va="top")

fig.suptitle(
    "Analog Value Distribution and Confusion Matrix — A2",
    fontsize=16,
    fontweight="bold",
    y=0.985,
)

plt.tight_layout(rect=[0.03, 0.02, 1, 0.96])
plt.savefig(OUT_PNG, dpi=600, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {OUT_PNG}")