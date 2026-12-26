import matplotlib.pyplot as plt
import numpy as np

# Data RANGE 1 (Kontinu / Berdempetan)
range1 = [
    ("ONE", 3501, 3627),
    ("TWO", 3357, 3501),
    ("THREE", 3192, 3357),
    ("FOUR", 3018, 3192),
    ("FIVE", 2801, 3018),
    ("SIX", 2541, 2801),
    ("SEVEN", 2291, 2541),
    ("EIGHT", 2033, 2291),
    ("NINE", 1781, 2033),
    ("TEN", 1530, 1781),
    ("ELEVEN", 1290, 1530),
    ("TWELVE", 1070, 1290),
    ("THIRTEEN", 871, 1070),
    ("FOURTEEN", 708, 871),
    ("FIFTEEN", 575, 708),
    ("SIXTEEN", 465, 575),
]

# Data RANGE 2 (Terdapat celah / gap)
range2 = [
    ("ONE", 3434, 3526),
    ("TWO", 3223, 3319),
    ("THREE", 3049, 3144),
    ("FOUR", 2844, 2927),
    ("FIVE", 2691, 2844),
    ("SIX", 2431, 2513),
    ("SEVEN", 2161, 2242),
    ("EIGHT", 1955, 2029),
    ("NINE", 1667, 1732),
    ("TEN", 1424, 1483),
    ("ELEVEN", 1188, 1238),
    ("TWELVE", 957, 1007),
    ("THIRTEEN", 750, 824),
    ("FOURTEEN", 601, 623),
    ("FIFTEEN", 566, 601),
    ("SIXTEEN", 327, 366),
]


def plot_single_bar_range(data, title, filename):
    fig, ax = plt.subplots(figsize=(14, 4.2))

    # Latar belakang abu-abu tipis untuk menunjukkan rentang penuh 0–4095 (Area kosong/unmapped)
    ax.barh(0, 4095, left=0, height=0.5, color="#eeeeee", edgecolor="#cccccc", linewidth=1, zorder=1)

    # Palet warna agar segmen yang bersebelahan kontras dan mudah dibedakan
    cmap = plt.get_cmap("tab20")
    colors = [cmap(i % 20) for i in range(len(data))]

    # Plot setiap kelas dalam satu baris y=0
    for i, (label, vmin, vmax) in enumerate(data):
        width = vmax - vmin
        mid = vmin + width / 2

        ax.barh(
            0,
            width,
            left=vmin,
            height=0.5,
            color=colors[i],
            edgecolor="white",
            linewidth=0.8,
            zorder=2,
        )

        # Label kelas di atas & rentang nilai di bawah secara selang-seling agar tidak bertumpuk
        # i genap -> di atas batang, i ganjil -> di bawah batang
        is_top = (i % 2 == 0)
        y_text = 0.36 if is_top else -0.36
        va_align = "bottom" if is_top else "top"

        ax.annotate(
            f"{label}\n({vmin}-{vmax})",
            xy=(mid, 0.25 if is_top else -0.25),
            xytext=(mid, y_text),
            ha="center",
            va=va_align,
            fontsize=7.2,
            fontweight="bold",
            color="#222222",
            arrowprops=dict(arrowstyle="-", color="#666666", lw=0.7),
            zorder=3,
        )

    # Pengaturan sumbu X untuk ADC 12-bit (0 s.d. 4095)
    ax.set_xlim(0, 4095)
    ticks = list(range(0, 4096, 512))
    if 4095 not in ticks:
        ticks[-1] = 4095  # Pastikan batas akhir persis di 4095
    ax.set_xticks(ticks)
    ax.set_xticklabels([str(t) for t in ticks], fontsize=9)

    ax.set_xlabel("Nilai Analog ADC 12-bit (0 – 4095)", fontsize=10, fontweight="bold", labelpad=8)
    ax.set_ylim(-0.95, 0.95)
    ax.set_yticks([])  # Sembunyikan sumbu Y karena hanya 1 baris

    # Hilangkan garis bingkai atas, kanan, dan kiri agar lebih bersih
    for spine in ["top", "right", "left"]:
        ax.spines[spine].set_visible(False)

    ax.grid(axis="x", linestyle="--", alpha=0.4, zorder=0)
    ax.set_title(title, fontsize=12, fontweight="bold", pad=14)

    plt.tight_layout()
    plt.savefig(filename, dpi=300, bbox_inches="tight")
    plt.show()


# Generate 2 figure terpisah
plot_single_bar_range(
    range1,
    "Distribusi Rentang Kelas — RANGE 1 (Skala ADC 12-bit: 0–4095)",
    "../Figures/range_1_single_bar.png",
)

plot_single_bar_range(
    range2,
    "Distribusi Rentang Kelas — RANGE 2 (Skala ADC 12-bit: 0–4095)",
    "../Figures/range_2_single_bar.png",
)