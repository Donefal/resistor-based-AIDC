import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def plot_confusion_matrix(csv_path, title, output_path):
  # Baca CSV dengan kolom pertama ('Actual') sebagai index baris
  df = pd.read_csv(csv_path, index_col="Actual")

  # Hitung total sampel dan akurasi keseluruhan dari diagonal utama
  total_samples = df.values.sum()
  correct_predictions = np.trace(df.values)
  accuracy = (
      (correct_predictions / total_samples) * 100 if total_samples > 0 else 0
  )

  fig, ax = plt.subplots(figsize=(12, 10))

  sns.heatmap(
      df,
      annot=True,  # Tampilkan angka di dalam sel
      fmt="d",  # Format integer
      cmap="Blues",  # Skala warna biru (0 = putih, tinggi = biru tua)
      linewidths=0.5,
      linecolor="#e0e0e0",
      cbar_kws={"label": "Jumlah Sampel"},
      ax=ax,
      square=True,
  )

  ax.set_title(
      f"{title}\n(Total Sampel: {total_samples:,} | Akurasi Keseluruhan:"
      f" {accuracy:.2f}%)",
      fontsize=13,
      fontweight="bold",
      pad=14,
  )
  ax.set_xlabel("Predicted Class", fontsize=11, fontweight="bold", labelpad=10)
  ax.set_ylabel("Actual Class", fontsize=11, fontweight="bold", labelpad=10)

  ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right", fontsize=9)
  ax.set_yticklabels(ax.get_yticklabels(), rotation=0, fontsize=9)

  plt.tight_layout()
  plt.savefig(output_path, dpi=300, bbox_inches="tight")
  plt.show()


# Generate 2 figure terpisah
plot_confusion_matrix(
    "Data/A1_confusion_matrix.csv",
    "Confusion Matrix — A1",
    "Figures/confussion_matrix/A1_confusion_matrix.png",
)

plot_confusion_matrix(
    "Data/A2_confusion_matrix.csv",
    "Confusion Matrix — A2",
    "Figures/confussion_matrix/A2_confusion_matrix.png",
)