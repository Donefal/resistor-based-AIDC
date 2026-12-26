import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_per_slot_summary(csv_path, title, output_path):
  df = pd.read_csv(csv_path)
  y = np.arange(len(df))[::-1]  # ONE di atas, SIXTEEN di bawah

  total_correct = df["correct"].sum()
  total_samples = df["total"].sum()
  overall_acc = (
      (total_correct / total_samples) * 100 if total_samples > 0 else 0
  )

  fig, (ax1, ax2) = plt.subplots(
      1,
      2,
      figsize=(15, 9),
      sharey=True,
      gridspec_kw={"width_ratios": [3.2, 1]},
  )

  # --- Panel Kiri: Target Range (range_min–range_max) vs Distribusi Aktual ---
  for i, row in df.iterrows():
    yi = y[i]

    # 1. Target/Calibrated range (kotak biru semi-transparan di belakang)
    rng_w = row["range_max"] - row["range_min"]
    ax1.barh(
        yi,
        rng_w,
        left=row["range_min"],
        height=0.62,
        color="#3498db",
        alpha=0.22,
        edgecolor="#2980b9",
        linewidth=1.2,
        zorder=1,
    )

    # 2. Actual Min–Max (garis tipis + marker 'x' merah untuk outlier)
    ax1.plot(
        [row["min"], row["max"]],
        [yi, yi],
        color="#95a5a6",
        linewidth=1.2,
        linestyle="-",
        zorder=2,
    )
    ax1.scatter(
        [row["min"], row["max"]],
        [yi, yi],
        color="#e74c3c",
        marker="x",
        s=22,
        zorder=3,
    )

    # 3. Actual P1–P99 (batang oranye solid)
    p_w = row["p99"] - row["p1"]
    ax1.barh(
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

    # 4. Actual Median (titik hitam bertepi putih)
    ax1.scatter(
        row["median"],
        yi,
        color="#111111",
        edgecolor="white",
        linewidth=0.8,
        s=40,
        zorder=5,
    )

  ax1.set_xlim(-80, 4175)
  ax1.set_xticks(list(range(0, 4096, 512))[:-1] + [4095])
  ax1.set_yticks(y)
  ax1.set_yticklabels(df["label"], fontsize=10, fontweight="bold")
  ax1.set_xlabel(
      "Nilai Analog ADC 12-bit (0 – 4095)",
      fontsize=11,
      fontweight="bold",
      labelpad=8,
  )
  ax1.set_ylabel("Kelas (label)", fontsize=11, fontweight="bold")
  ax1.set_title(
      "Target Range vs Distribusi Aktual (P1–P99, Median & Outlier)",
      fontsize=12,
      fontweight="bold",
      pad=10,
  )
  ax1.grid(axis="x", linestyle="--", alpha=0.45, zorder=0)

  legend_handles = [
      mpatches.Patch(
          facecolor="#3498db",
          alpha=0.22,
          edgecolor="#2980b9",
          label="Target Range (range_min–range_max)",
      ),
      mpatches.Patch(
          facecolor="#e67e22",
          alpha=0.92,
          edgecolor="#a04000",
          label="Actual P1–P99",
      ),
      plt.Line2D(
          [0],
          [0],
          marker="o",
          color="w",
          label="Actual Median",
          markerfacecolor="#111111",
          markeredgecolor="white",
          markersize=7,
      ),
      plt.Line2D(
          [0],
          [0],
          marker="x",
          color="#e74c3c",
          linestyle="-",
          linewidth=1.2,
          label="Actual Min–Max (Outlier)",
          markersize=6,
      ),
  ]
  ax1.legend(handles=legend_handles, loc="lower right", fontsize=9, frameon=True)

  # --- Panel Kanan: Akurasi per Kelas (accuracy_pct) ---
  bar_colors = [
      "#27ae60" if v >= 90 else ("#f39c12" if v >= 50 else "#c0392b")
      for v in df["accuracy_pct"]
  ]
  ax2.barh(
      y,
      df["accuracy_pct"],
      height=0.55,
      color=bar_colors,
      edgecolor="white",
      linewidth=0.6,
  )
  ax2.set_xlim(0, 118)
  ax2.set_xlabel("Akurasi (%)", fontsize=11, fontweight="bold", labelpad=8)
  ax2.set_title("Akurasi per Kelas (%)", fontsize=12, fontweight="bold", pad=10)
  ax2.grid(axis="x", linestyle="--", alpha=0.45)

  for yi, pct in zip(y, df["accuracy_pct"]):
    ax2.text(
        pct + 1.5,
        yi,
        f"{pct:.1f}%",
        va="center",
        ha="left",
        fontsize=8.5,
        fontweight="bold",
        color="#222222",
    )

  fig.suptitle(
      f"{title}\n(Total Sampel: {total_samples:,} | Benar: {total_correct:,} |"
      f" Akurasi Keseluruhan: {overall_acc:.2f}%)",
      fontsize=13,
      fontweight="bold",
      y=0.98,
  )
  plt.tight_layout(rect=[0, 0, 1, 0.93])
  plt.savefig(output_path, dpi=300, bbox_inches="tight")
  plt.show()


plot_per_slot_summary(
    "Data/A3_per_slot_summary.csv",
    "Distribusi Nilai Analog Aktual vs Target Range pada Uji Suhu — Per Slot Summary",
    "Figures/A3/per_slot_summary.png",
)