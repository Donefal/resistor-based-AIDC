import os
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def plot_scan_us_analysis(csv_path, title, output_path):
  # Pastikan folder output sudah ada
  output_dir = os.path.dirname(output_path)
  if output_dir:
    os.makedirs(output_dir, exist_ok=True)

  # 1. Baca CSV dan ubah kolom waktu ke datetime
  df_raw = pd.read_csv(csv_path)
  df_raw["time"] = pd.to_datetime(df_raw["time"])

  # 2. Deduplikasi: 1 siklus scan = 16 baris (slot 0..15) dengan device_ms & scan_us sama
  # Gunakan device_ms sebagai kunci unik per siklus scan
  df_scan = (
      df_raw.sort_values("time")
      .drop_duplicates(subset=["device_ms"])
      .copy()
      .reset_index(drop=True)
  )

  # Konversi microsecond (us) ke millisecond (ms) agar grafik lebih rapi
  df_scan["scan_ms"] = df_scan["scan_us"] / 1000.0

  # 3. Deteksi outlier menggunakan metode IQR
  q1 = df_scan["scan_ms"].quantile(0.25)
  q3 = df_scan["scan_ms"].quantile(0.75)
  iqr = q3 - q1
  low_iqr = q1 - 1.5 * iqr
  up_iqr = q3 + 1.5 * iqr
  df_scan["is_outlier"] = (df_scan["scan_ms"] < low_iqr) | (
      df_scan["scan_ms"] > up_iqr
  )

  # 4. Hitung metrik statistik utama
  n_cycles = len(df_scan)
  mean_ms = df_scan["scan_ms"].mean()
  median_ms = df_scan["scan_ms"].median()
  std_ms = df_scan["scan_ms"].std()
  min_ms = df_scan["scan_ms"].min()
  max_ms = df_scan["scan_ms"].max()
  p95_ms = df_scan["scan_ms"].quantile(0.95)
  p99_ms = df_scan["scan_ms"].quantile(0.99)
  n_outliers = df_scan["is_outlier"].sum()

  # Cetak ringkasan ke terminal
  print(f"=== RINGKASAN ANALISIS SCAN TIME ({csv_path}) ===")
  print(f"Total baris mentah  : {len(df_raw):,}")
  print(f"Total siklus scan   : {n_cycles:,}")
  print(f"Mean / Median       : {mean_ms:.2f} ms / {median_ms:.2f} ms")
  print(f"Std Dev (Jitter)    : {std_ms:.2f} ms")
  print(f"Min / Max           : {min_ms:.2f} ms / {max_ms:.2f} ms")
  print(f"P95 / P99           : {p95_ms:.2f} ms / {p99_ms:.2f} ms")
  print(f"Batas normal IQR    : {low_iqr:.2f} ms s/d {up_iqr:.2f} ms")
  print(f"Jumlah outlier      : {n_outliers:,}\n")

  # 5. Buat visualisasi 2x2 panel
  sns.set_style("whitegrid")
  fig, axes = plt.subplots(2, 2, figsize=(15, 10))

  # --- Panel 1 (Kiri Atas): Time-Series scan_ms ---
  ax1 = axes[0, 0]
  normal = df_scan[~df_scan["is_outlier"]]
  outliers = df_scan[df_scan["is_outlier"]]

  ax1.plot(
      df_scan["time"],
      df_scan["scan_ms"],
      color="#3498db",
      linewidth=1.0,
      alpha=0.7,
      label="Scan Time",
  )
  if not outliers.empty:
    ax1.scatter(
        outliers["time"],
        outliers["scan_ms"],
        color="#c0392b",
        s=30,
        zorder=4,
        label=f"Outlier ({n_outliers})",
    )
  ax1.axhline(
      mean_ms,
      color="#27ae60",
      linestyle="--",
      linewidth=1.3,
      label=f"Mean: {mean_ms:.2f} ms",
  )
  ax1.set_title(
      "Tren Waktu Scan terhadap Waktu", fontsize=12, fontweight="bold", pad=10
  )
  ax1.set_xlabel("Waktu", fontsize=10, fontweight="bold")
  ax1.set_ylabel("Waktu Scan (ms)", fontsize=10, fontweight="bold")
  ax1.tick_params(axis="x", rotation=30)
  ax1.legend(loc="best", fontsize=8.5)

  # --- Panel 2 (Kanan Atas): Histogram + KDE ---
  ax2 = axes[0, 1]
  sns.histplot(
      df_scan["scan_ms"],
      bins=30,
      kde=True,
      color="#3498db",
      edgecolor="white",
      ax=ax2,
  )
  ax2.axvline(
      mean_ms,
      color="#27ae60",
      linestyle="--",
      linewidth=1.4,
      label=f"Mean: {mean_ms:.2f} ms",
  )
  ax2.axvline(
      median_ms,
      color="#e67e22",
      linestyle="-.",
      linewidth=1.4,
      label=f"Median: {median_ms:.2f} ms",
  )
  ax2.set_title("Distribusi Waktu Scan", fontsize=12, fontweight="bold", pad=10)
  ax2.set_xlabel("Waktu Scan (ms)", fontsize=10, fontweight="bold")
  ax2.set_ylabel("Frekuensi (Siklus)", fontsize=10, fontweight="bold")
  ax2.legend(loc="best", fontsize=8.5)

  # --- Panel 3 (Kiri Bawah): Boxplot ---
  ax3 = axes[1, 0]
  sns.boxplot(
      x=df_scan["scan_ms"],
      color="#A6C8E0",
      flierprops=dict(
          marker="o",
          markerfacecolor="#c0392b",
          markersize=5,
          markeredgecolor="black",
          linestyle="none",
      ),
      ax=ax3,
  )
  ax3.set_title(
      f"Boxplot Waktu Scan ({n_outliers} Outlier)",
      fontsize=12,
      fontweight="bold",
      pad=10,
  )
  ax3.set_xlabel("Waktu Scan (ms)", fontsize=10, fontweight="bold")

  # --- Panel 4 (Kanan Bawah): Kotak Ringkasan Statistik ---
  ax4 = axes[1, 1]
  ax4.axis("off")
  summary_text = (
      "RINGKASAN STATISTIK (per Siklus Scan)\n"
      "─────────────────────────────────────\n"
      f"Total Baris Mentah  : {len(df_raw):,} baris\n"
      f"Total Siklus Scan   : {n_cycles:,} siklus\n"
      f"Rata-rata (Mean)    : {mean_ms:.2f} ms ({mean_ms*1000:,.0f} µs)\n"
      f"Median (P50)        : {median_ms:.2f} ms ({median_ms*1000:,.0f} µs)\n"
      f"Std Dev (Jitter)    : {std_ms:.2f} ms\n"
      f"Min / Max           : {min_ms:.2f} ms / {max_ms:.2f} ms\n"
      f"Persentil P95 / P99 : {p95_ms:.2f} ms / {p99_ms:.2f} ms\n"
      f"Batas Normal (IQR)  : {low_iqr:.2f} – {up_iqr:.2f} ms\n"
      f"Jumlah Outlier      : {n_outliers:,} ({(n_outliers/n_cycles)*100:.2f}%)"
  )
  ax4.text(
      0.08,
      0.5,
      summary_text,
      fontsize=10.5,
      fontfamily="monospace",
      va="center",
      ha="left",
      bbox=dict(
          boxstyle="round,pad=0.8",
          facecolor="#f8f9fa",
          edgecolor="#2980b9",
          linewidth=1.2,
      ),
  )

  fig.suptitle(
      f"{title}\n(Total Siklus: {n_cycles:,} | Mean: {mean_ms:.2f} ms |"
      f" Std: {std_ms:.2f} ms | Outlier: {n_outliers:,})",
      fontsize=13,
      fontweight="bold",
      y=0.98,
  )
  plt.tight_layout(rect=[0, 0, 1, 0.93])
  plt.savefig(output_path, dpi=300, bbox_inches="tight")
  plt.show()


# Jalankan fungsi (ganti path sesuai file Anda)
plot_scan_us_analysis(
    "Data/A4_scan_data.csv",
    "Analisis Waktu Scan (scan_us) per Siklus",
    "Figures/A4_scan_us_analysis.png",
)