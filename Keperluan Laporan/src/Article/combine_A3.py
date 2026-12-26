"""
Combine a3_heatmap and a3_drift into one vertical figure.

Row (a): Accuracy heatmap per class & temperature + sample count distribution.
Row (b): Reading drift plot with broken axis (normal vs outlier).

Labels (a) and (b) mark the two vertically aligned panels.
Output: Figures/combined/A3_combined.png
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# ---------------------------------------------------------------------------
# Path resolution (relative to project root, i.e. parent of src/)
# ---------------------------------------------------------------------------
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(script_dir))

DATA_DIR = os.path.join(project_root, "Data")
OUT_DIR = os.path.join(project_root, "Figures", "combined")
os.makedirs(OUT_DIR, exist_ok=True)

HEATMAP_CSV = os.path.join(DATA_DIR, "A3_accuracy_by_temperature.csv")
DRIFT_CSV = os.path.join(DATA_DIR, "A3_reading_drift.csv")
OUT_PNG = os.path.join(OUT_DIR, "A3_combined.png")

LABELS = [
    "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT",
    "NINE", "TEN", "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN",
    "FIFTEEN", "SIXTEEN",
]

# ---------------------------------------------------------------------------
# Plotting
# ---------------------------------------------------------------------------
fig = plt.figure(figsize=(14, 16))
gs = fig.add_gridspec(2, 1, height_ratios=[1.1, 1.1], hspace=0.25)

# ===== Row (a) — Heatmap + Sample Count (two internal sub-panels) ==========
gs_a = gs[0, 0].subgridspec(1, 2, width_ratios=[3.2, 1], wspace=0.08)
ax_heat = fig.add_subplot(gs_a[0, 0])
ax_samples = fig.add_subplot(gs_a[0, 1])

# --- Load heatmap data ---
df = pd.read_csv(HEATMAP_CSV).iloc[::-1].reset_index(drop=True)

slot_acc_cols = [f"slot_{i}_acc" for i in range(16)]
heatmap_df = df.set_index("temp_label")[slot_acc_cols].copy()
heatmap_df.columns = LABELS
heatmap_df["Overall"] = df.set_index("temp_label")["overall_accuracy_pct"]

total_samples = df["sample_count"].sum()
total_readings = df["total_readings"].sum()
mean_samples = df["sample_count"].mean()

# --- Panel 1: Heatmap ---
sns.heatmap(
    heatmap_df,
    annot=True,
    fmt=".1f",
    cmap="RdYlGn",
    vmin=0,
    vmax=100,
    linewidths=0.5,
    linecolor="#e0e0e0",
    cbar_kws={"label": "Accuracy (%)", "pad": 0.02, "aspect": 30},
    annot_kws={"size": 9},
    ax=ax_heat,
)

ax_heat.axvline(16, color="#111111", linewidth=2)
ax_heat.set_title(
    "Accuracy (%) per Class & Overall",
    fontsize=13,
    fontweight="bold",
    pad=10,
)
ax_heat.set_xlabel("Class (label)", fontsize=12, fontweight="bold", labelpad=8)
ax_heat.set_ylabel("Temperature Range", fontsize=12, fontweight="bold")
ax_heat.set_xticklabels(
    ax_heat.get_xticklabels(),
    rotation=45,
    ha="right",
    fontsize=10,
    fontweight="bold",
)
ax_heat.set_yticklabels(
    ax_heat.get_yticklabels(), rotation=0, fontsize=10, fontweight="bold"
)

# --- Panel 2: Sample count per temperature bin ---
y_pos = np.arange(len(df)) + 0.5
ax_samples.barh(
    y_pos,
    df["sample_count"],
    height=0.55,
    color="#3498db",
    edgecolor="#2980b9",
    linewidth=0.6,
)
ax_samples.set_xlim(0, df["sample_count"].max() * 1.24)
ax_samples.set_xlabel(
    "Number of Sets", fontsize=12, fontweight="bold", labelpad=8
)
ax_samples.set_title(
    "Set Distribution (n)", fontsize=13, fontweight="bold", pad=10
)
ax_samples.grid(axis="x", linestyle="--", alpha=0.45)
ax_samples.tick_params(axis="y", left=False)

for yi, count in zip(y_pos, df["sample_count"]):
    ax_samples.text(
        count + (df["sample_count"].max() * 0.02),
        yi,
        f"{count:,}",
        va="center",
        ha="left",
        fontsize=9.5,
        fontweight="bold",
        color="#222222",
    )

# ===== Row (b) — Reading Drift with broken axis (two internal sub-panels) ==
gs_b = gs[1, 0].subgridspec(2, 1, height_ratios=[4, 1], hspace=0.08)
ax_top = fig.add_subplot(gs_b[0, 0])
ax_bot = fig.add_subplot(gs_b[1, 0])

# --- Load drift data ---
dfd = pd.read_csv(DRIFT_CSV)

# Detect outliers using IQR on drift_adc
q1 = dfd["drift_adc"].quantile(0.25)
q3 = dfd["drift_adc"].quantile(0.75)
iqr = q3 - q1
low_iqr = q1 - 1.5 * iqr
up_iqr = q3 + 1.5 * iqr
dfd["is_outlier"] = (dfd["drift_adc"] < low_iqr) | (dfd["drift_adc"] > up_iqr)

normal_df = dfd[~dfd["is_outlier"]]
outlier_df = dfd[dfd["is_outlier"]]

colors = [
    "crimson" if flag else "#4C72B0" for flag in dfd["is_outlier"]
]

# Plot bars on both axes
ax_top.bar(
    dfd["label"], dfd["drift_adc"], color=colors,
    edgecolor="black", linewidth=0.6
)
ax_bot.bar(
    dfd["label"], dfd["drift_adc"], color=colors,
    edgecolor="black", linewidth=0.6
)

# Mean line for normal data
mean_normal = normal_df["drift_adc"].mean()
ax_top.axhline(
    mean_normal,
    color="#2E8B57",
    linestyle="--",
    linewidth=1.4,
    label=f"Normal Average: {mean_normal:.2f} ADC",
)

# Y-axis limits (broken axis)
ax_top.set_ylim(-0.3, 3.6)
ax_bot.set_ylim(-260, -230)

# Annotate normal values
for idx, row in normal_df.iterrows():
    ax_top.text(
        idx,
        row["drift_adc"] + 0.08,
        f"{row['drift_adc']:.2f}",
        ha="center",
        va="bottom",
        fontsize=8,
        color="#222222",
    )

# Annotate outliers
for idx, row in outlier_df.iterrows():
    ax_bot.text(
        idx + 0.55,
        row["drift_adc"] + 15,
        f"OUTLIER: {row['drift_adc']:.2f} ADC ({row['drift_pct']:.2f}%)",
        ha="left",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color="crimson",
        bbox=dict(
            boxstyle="round,pad=0.3",
            fc="mistyrose",
            ec="crimson",
            lw=1,
        ),
    )

# Hide split spines
ax_top.spines["bottom"].set_visible(False)
ax_bot.spines["top"].set_visible(False)
ax_top.tick_params(bottom=False, labelbottom=False)
ax_bot.xaxis.tick_bottom()

# Diagonal break marks
d = 0.012
kwargs = dict(
    transform=ax_top.transAxes, color="k", clip_on=False, linewidth=1.3
)
ax_top.plot((-d, +d), (-d, +d), **kwargs)
ax_top.plot((1 - d, 1 + d), (-d, +d), **kwargs)

kwargs.update(transform=ax_bot.transAxes)
ax_bot.plot((-d, +d), (1 - d * 4, 1 + d * 4), **kwargs)
ax_bot.plot((1 - d, 1 + d), (1 - d * 4, 1 + d * 4), **kwargs)

ax_top.set_ylabel("Drift ADC", fontsize=12, fontweight="bold")
ax_bot.set_ylabel("Outlier", fontsize=11, fontweight="bold", color="crimson")
ax_bot.set_xlabel("Slot Label", fontsize=12, fontweight="bold", labelpad=8)
ax_bot.tick_params(axis="x", rotation=45)
ax_top.legend(loc="upper left", fontsize=10)

# ---------------------------------------------------------------------------
# (a) and (b) labels
# ---------------------------------------------------------------------------
fig.text(0.02, 0.94, "(a)", fontsize=16, fontweight="bold", va="top")
fig.text(0.02, 0.46, "(b)", fontsize=16, fontweight="bold", va="top")

fig.suptitle(
    "Accuracy Heatmap and ADC Drift — A3",
    fontsize=16,
    fontweight="bold",
    y=0.985,
)

plt.tight_layout(rect=[0.03, 0.02, 1, 0.96])
plt.savefig(OUT_PNG, dpi=600, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {OUT_PNG}")