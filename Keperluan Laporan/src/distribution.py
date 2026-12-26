import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_distribution_comparison(csv_path, title, output_path):
  df = pd.read_csv(csv_path)
  y = np.arange(len(df))[::-1]  # ONE di atas, SIXTEEN di bawah

  fig, (ax1, ax2) = plt.subplots(
      1,
      2,
      figsize=(15, 9),
      sharey=True,
      gridspec_kw={"width_ratios": [3.2, 1]},
  )

  # --- Panel Kiri: Expected Range vs Actual Range (P1–P99, Min–Max, Median) ---
  for i, row in df.iterrows():
    yi = y[i]

    # 1. Expected range (kotak biru semi-transparan di belakang)
    exp_w = row["expected_max"] - row["expected_min"]
    ax1.barh(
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

    # 2. Actual Min–Max (garis tipis + marker 'x' merah untuk outlier)
    ax1.plot(
        [row["actual_min"], row["actual_max"]],
        [yi, yi],
        color="#95a5a6",
        linewidth=1.2,
        linestyle="-",
        zorder=2,
    )
    ax1.scatter(
        [row["actual_min"], row["actual_max"]],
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
        row["actual_median"],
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
      "Expected Range vs Distribusi Aktual (P1–P99, Median & Outlier)",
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
          label="Expected Range (min–max)",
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

  # --- Panel Kanan: Persentase Masuk Rentang (in_range_pct) ---
  bar_colors = [
      "#27ae60" if v >= 90 else ("#f39c12" if v >= 50 else "#c0392b")
      for v in df["in_range_pct"]
  ]
  ax2.barh(
      y,
      df["in_range_pct"],
      height=0.55,
      color=bar_colors,
      edgecolor="white",
      linewidth=0.6,
  )
  ax2.set_xlim(0, 118)
  ax2.set_xlabel("In-Range (%)", fontsize=11, fontweight="bold", labelpad=8)
  ax2.set_title("Akurasi In-Range (%)", fontsize=12, fontweight="bold", pad=10)
  ax2.grid(axis="x", linestyle="--", alpha=0.45)

  for yi, pct in zip(y, df["in_range_pct"]):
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

  fig.suptitle(title, fontsize=14, fontweight="bold", y=0.98)
  plt.tight_layout(rect=[0, 0, 1, 0.95])
  plt.savefig(output_path, dpi=300, bbox_inches="tight")
  plt.show()


# Generate 2 figure terpisah
plot_distribution_comparison(
    "Data/A1_distribution_summary.csv",
    "Distribusi Nilai Analog Aktual vs Expected Range — A1",
    "Figures/distribution_summary/A1_distribution_summary.png",
)

plot_distribution_comparison(
    "Data/A2_distribution_summary.csv",
    "Distribusi Nilai Analog Aktual vs Expected Range — A2",
    "Figures/distribution_summary/A2_distribution_summary.png",
)