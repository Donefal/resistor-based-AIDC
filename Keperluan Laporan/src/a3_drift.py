import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


def plot_reading_drift_focused(csv_path, title, output_path):
  # Baca CSV
  df = pd.read_csv(csv_path)

  # Deteksi outlier menggunakan metode IQR pada kolom drift_adc
  q1 = df["drift_adc"].quantile(0.25)
  q3 = df["drift_adc"].quantile(0.75)
  iqr = q3 - q1
  low_iqr = q1 - 1.5 * iqr
  up_iqr = q3 + 1.5 * iqr
  df["is_outlier"] = (df["drift_adc"] < low_iqr) | (df["drift_adc"] > up_iqr)

  normal_df = df[~df["is_outlier"]]
  outlier_df = df[df["is_outlier"]]

  sns.set_style("whitegrid")
  fig, (ax_top, ax_bot) = plt.subplots(
      2,
      1,
      sharex=True,
      figsize=(12, 6.5),
      gridspec_kw={"height_ratios": [4, 1], "hspace": 0.08},
  )

  colors = ["crimson" if flag else "#4C72B0" for flag in df["is_outlier"]]

  # Plot data pada kedua bagian sumbu Y
  ax_top.bar(
      df["label"], df["drift_adc"], color=colors, edgecolor="black", linewidth=0.6
  )
  ax_bot.bar(
      df["label"], df["drift_adc"], color=colors, edgecolor="black", linewidth=0.6
  )

  # Garis rata-rata data normal (tanpa outlier)
  mean_normal = normal_df["drift_adc"].mean()
  ax_top.axhline(
      mean_normal,
      color="#2E8B57",
      linestyle="--",
      linewidth=1.4,
      label=f"Rata-rata Normal (tanpa FIVE): {mean_normal:.2f} ADC",
  )

  # Atur batas Y agar data normal mendominasi dan terbaca tajam
  ax_top.set_ylim(-0.3, 3.6)
  ax_bot.set_ylim(-260, -230)

  # Tampilkan nilai di atas setiap batang normal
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

  # Anotasi nilai outlier di bagian bawah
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
        bbox=dict(boxstyle="round,pad=0.3", fc="mistyrose", ec="crimson", lw=1),
    )

  # Sembunyikan garis pemisah di area patahan sumbu Y
  ax_top.spines["bottom"].set_visible(False)
  ax_bot.spines["top"].set_visible(False)
  ax_top.tick_params(bottom=False)
  ax_bot.xaxis.tick_bottom()

  # Tambahkan tanda garis potong diagonal (//)
  d = 0.012
  kwargs = dict(transform=ax_top.transAxes, color="k", clip_on=False, linewidth=1.3)
  ax_top.plot((-d, +d), (-d, +d), **kwargs)
  ax_top.plot((1 - d, 1 + d), (-d, +d), **kwargs)

  kwargs.update(transform=ax_bot.transAxes)
  ax_bot.plot((-d, +d), (1 - d * 4, 1 + d * 4), **kwargs)
  ax_bot.plot((1 - d, 1 + d), (1 - d * 4, 1 + d * 4), **kwargs)

  fig.suptitle(
      f"{title}\nSelisih Pembacaan antara Suhu 25.47°C dan 31.74°C",
      fontsize=13,
      fontweight="bold",
      y=0.97,
  )
  ax_top.set_ylabel("Drift ADC", fontsize=11, fontweight="bold")
  ax_bot.set_ylabel("Outlier", fontsize=10, fontweight="bold", color="crimson")
  ax_bot.set_xlabel("Label Slot", fontsize=11, fontweight="bold", labelpad=8)
  ax_bot.tick_params(axis="x", rotation=45)
  ax_top.legend(loc="upper left", fontsize=9)

  plt.subplots_adjust(top=0.86, bottom=0.14, left=0.08, right=0.97)
  plt.savefig(output_path, dpi=300, bbox_inches="tight")
  plt.show()


# Jalankan fungsi
plot_reading_drift_focused(
    "Data/A3_reading_drift.csv",
    "Drift ADC per Slot pada Uji Suhu rata-rata bawah (25.47°C) dan atas (31.74°C)",
    "Figures/A3/reading_drift_focused_broken_axis.png",
)