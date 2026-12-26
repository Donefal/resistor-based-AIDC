import os
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

labels = [
    "ONE",
    "TWO",
    "THREE",
    "FOUR",
    "FIVE",
    "SIX",
    "SEVEN",
    "EIGHT",
    "NINE",
    "TEN",
    "ELEVEN",
    "TWELVE",
    "THIRTEEN",
    "FOURTEEN",
    "FIFTEEN",
    "SIXTEEN",
]


def plot_accuracy_and_samples(csv_path, title, output_path):
  # Pastikan folder output sudah ada
  output_dir = os.path.dirname(output_path)
  if output_dir:
    os.makedirs(output_dir, exist_ok=True)

  df = pd.read_csv(csv_path).iloc[::-1].reset_index(drop=True)

  # Ambil kolom asli dari CSV (slot_0_acc .. slot_15_acc), lalu ubah nama ke labels
  slot_acc_cols = [f"slot_{i}_acc" for i in range(16)]
  heatmap_df = df.set_index("temp_label")[slot_acc_cols].copy()
  heatmap_df.columns = labels
  heatmap_df["Overall"] = df.set_index("temp_label")["overall_accuracy_pct"]

  total_samples = df["sample_count"].sum()
  total_readings = df["total_readings"].sum()
  mean_samples = df["sample_count"].mean()

  fig, (ax1, ax2) = plt.subplots(
      1,
      2,
      figsize=(15, 8),
      sharey=True,
      gridspec_kw={"width_ratios": [3.2, 1]},
  )

  # --- Panel Kiri: Heatmap Akurasi (%) per Kelas & Rentang Suhu ---
  sns.heatmap(
      heatmap_df,
      annot=True,
      fmt=".1f",
      cmap="RdYlGn",
      vmin=0,
      vmax=100,
      linewidths=0.5,
      linecolor="#e0e0e0",
      cbar_kws={"label": "Akurasi (%)", "pad": 0.02, "aspect": 30},
      annot_kws={"size": 7.5},
      ax=ax1,
  )

  # Garis pemisah sebelum kolom Overall
  ax1.axvline(16, color="#111111", linewidth=2)
  ax1.set_title(
      "Akurasi (%) per Kelas & Overall",
      fontsize=12,
      fontweight="bold",
      pad=10,
  )
  ax1.set_xlabel("Kelas (label)", fontsize=11, fontweight="bold", labelpad=8)
  ax1.set_ylabel("Rentang Suhu", fontsize=11, fontweight="bold")
  ax1.set_xticklabels(
      ax1.get_xticklabels(), rotation=45, ha="right", fontsize=9, fontweight="bold"
  )
  ax1.set_yticklabels(
      ax1.get_yticklabels(), rotation=0, fontsize=9, fontweight="bold"
  )

  # --- Panel Kanan: Jumlah Sampel per Rentang Suhu ---
  y_pos = np.arange(len(df)) + 0.5  # Sejajarkan tepat di tengah baris heatmap
  ax2.barh(
      y_pos,
      df["sample_count"],
      height=0.55,
      color="#3498db",
      edgecolor="#2980b9",
      linewidth=0.6,
  )
  ax2.set_xlim(0, df["sample_count"].max() * 1.24)
  ax2.set_xlabel("Jumlah Set", fontsize=11, fontweight="bold", labelpad=8)
  ax2.set_title("Distribusi Set (n)", fontsize=12, fontweight="bold", pad=10)
  ax2.grid(axis="x", linestyle="--", alpha=0.45)
  ax2.tick_params(axis="y", left=False)

  for yi, count in zip(y_pos, df["sample_count"]):
    ax2.text(
        count + (df["sample_count"].max() * 0.02),
        yi,
        f"{count:,}",
        va="center",
        ha="left",
        fontsize=8.5,
        fontweight="bold",
        color="#222222",
    )

  fig.suptitle(
      f"{title}\n(Total Set Data: {total_samples:,} | Total Readings:"
      f" {total_readings:,} | Rata-rata per Bin: {mean_samples:.1f})",
      fontsize=13,
      fontweight="bold",
      y=0.98,
  )
  plt.tight_layout(rect=[0, 0, 1, 0.93])
  plt.savefig(output_path, dpi=300, bbox_inches="tight")
  plt.show()


plot_accuracy_and_samples(
    "Data/A3_accuracy_by_temperature.csv",
    "Heatmap Akurasi (%) per Slot & Distribusi Sampel berdasarkan Rentang Suhu",
    "Figures/A3/accuracy_and_samples_combined.png",
)