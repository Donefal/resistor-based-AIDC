"""Shared plotting utilities for resistor-based AIDC analysis graphs."""

import logging
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.lines as mlines
import numpy as np
import pandas as pd
import seaborn as sns

log = logging.getLogger(__name__)

# Slot label mapping
SLOT_LABELS = {
    0: "ONE", 1: "TWO", 2: "THREE", 3: "FOUR", 4: "FIVE",
    5: "SIX", 6: "SEVEN", 7: "EIGHT", 8: "NINE", 9: "TEN",
    10: "ELEVEN", 11: "TWELVE", 12: "THIRTEEN", 13: "FOURTEEN",
    14: "FIFTEEN", 15: "SIXTEEN",
}

SLOT_LABELS_FULL = [
    "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT",
    "NINE", "TEN", "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN",
    "FIFTEEN", "SIXTEEN",
]

PALETTE = sns.color_palette("colorblind", 16)

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    "figure.titlesize": 14,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "axes.spines.top": False,
    "axes.spines.right": False,
})

ANALYSIS_ROOT = Path(__file__).resolve().parent.parent.parent / "Analisis"


def save_fig(fig: plt.Figure, output_dir: Path, name: str, dpi: int = 300) -> None:
    """Save figure as both PNG (300 DPI) and PDF (vector)."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    png_path = output_dir / f"{name}.png"
    pdf_path = output_dir / f"{name}.pdf"

    fig.savefig(png_path, dpi=dpi, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf_path, bbox_inches="tight", facecolor="white")
    log.info(f"Saved: {png_path}")
    log.info(f"Saved: {pdf_path}")
    plt.close(fig)


def load_csv(path: Path) -> pd.DataFrame:
    """Load a CSV file with error handling."""
    path = Path(path)
    if not path.exists():
        log.warning(f"File not found: {path}")
        return pd.DataFrame()
    try:
        df = pd.read_csv(path)
        log.info(f"Loaded {len(df)} rows from {path}")
        return df
    except Exception as e:
        log.error(f"Failed to load {path}: {e}")
        return pd.DataFrame()


def plot_simple_floating_bar(
    ax: plt.Axes,
    ranges: list[dict],
    title: str,
    xlabel: str = "Analog Value (0–4095)",
) -> None:
    """
    Simple floating bar showing just the ranges table lookup values per slot.
    
    Each bar spans [analog_min, analog_max] from the ranges table.
    Y-axis: slot labels (ONE, TWO, ..., SIXTEEN)
    X-axis: analog value 0-4095
    """
    slots = [r["slot"] for r in ranges]
    labels = [r["label"] for r in ranges]
    mins = [r["min"] for r in ranges]
    maxs = [r["max"] for r in ranges]
    widths = [m2 - m1 for m1, m2 in zip(mins, maxs)]

    y_pos = np.arange(len(slots))
    colors = PALETTE[: len(slots)]

    for i, (slot, label, mn, mx, wd) in enumerate(zip(slots, labels, mins, maxs, widths)):
        ax.barh(
            y=i,
            width=wd,
            left=mn,
            height=0.5,
            color=colors[i],
            alpha=0.8,
            edgecolor="black",
            linewidth=1.0,
        )
        # Label with range values at center
        center = mn + wd / 2
        ax.text(
            center,
            i,
            f"{mn}–{mx}",
            ha="center",
            va="center",
            fontsize=7,
            color="white",
            fontweight="bold",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels([f"{lbl} (Slot {sl})" for sl, lbl in zip(slots, labels)])
    ax.set_xlabel(xlabel)
    ax.set_title(title, fontweight="bold", pad=15)
    ax.set_xlim(0, 4095)
    ax.set_ylim(-0.5, len(slots) - 0.5)
    ax.grid(True, axis="x", alpha=0.3)
    ax.invert_yaxis()  # Slot 0 (ONE) at top


def plot_confusion_matrix(
    ax: plt.Axes,
    cm_df: pd.DataFrame,
    title: str,
    cmap: str = "YlOrRd",
) -> None:
    """Plot confusion matrix as heatmap."""
    labels = cm_df.columns[1:].tolist()
    matrix = cm_df.iloc[:, 1:].values.astype(int)

    row_sums = matrix.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1
    pct_matrix = matrix / row_sums * 100

    sns.heatmap(
        pct_matrix,
        annot=matrix,
        fmt="d",
        cmap=cmap,
        cbar_kws={"label": "Count"},
        linewidths=0.5,
        linecolor="gray",
        xticklabels=labels,
        yticklabels=labels,
        ax=ax,
        annot_kws={"size": 7},
    )

    ax.set_xlabel("Predicted Label", fontweight="bold")
    ax.set_ylabel("Actual Label", fontweight="bold")
    ax.set_title(title, fontweight="bold", pad=15)
    ax.tick_params(axis="x", rotation=45, labelsize=8)
    ax.tick_params(axis="y", rotation=0, labelsize=8)


def plot_box_plot(
    ax: plt.Axes,
    readings_df: pd.DataFrame,
    ranges: dict[int, tuple[int, int]],
    title: str,
    ylabel: str = "Analog Value",
) -> None:
    """
    Simple box plot per slot with calibrated range overlay.
    
    readings_df: DataFrame with 'slot' and 'analog_value' columns
    ranges: dict mapping slot -> (min, max) calibrated range
    """
    slots = list(range(16))
    labels = [SLOT_LABELS[s] for s in slots]

    # Collect data per slot
    slot_data = []
    for s in slots:
        col_data = readings_df[readings_df["slot"] == s]["analog_value"].values
        slot_data.append(col_data if len(col_data) > 0 else [0])

    bp = ax.boxplot(
        slot_data,
        positions=np.arange(16),
        widths=0.6,
        patch_artist=True,
        showfliers=True,
        medianprops={"color": "black", "linewidth": 1.5},
        boxprops={"alpha": 0.7, "linewidth": 1},
        whiskerprops={"linewidth": 1},
        capprops={"linewidth": 1},
        flierprops={"marker": "o", "markersize": 2, "alpha": 0.3},
    )

    for i, box in enumerate(bp["boxes"]):
        box.set_facecolor(PALETTE[i % len(PALETTE)])

    # Overlay calibrated ranges as shaded regions
    for i, slot in enumerate(slots):
        if slot in ranges:
            rmin, rmax = ranges[slot]
            ax.axhspan(
                rmin,
                rmax,
                xmin=(i - 0.3) / 16,
                xmax=(i + 0.3) / 16,
                alpha=0.2,
                color="red",
            )
            ax.text(
                i,
                rmax + 30,
                f"{rmin}–{rmax}",
                ha="center",
                va="bottom",
                fontsize=6,
                color="red",
                fontweight="bold",
            )

    ax.set_xticks(np.arange(16))
    ax.set_xticklabels(labels, rotation=0)
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontweight="bold", pad=15)
    ax.set_ylim(0, 4095)
    ax.grid(True, axis="y", alpha=0.3)


def plot_bar_chart(
    ax: plt.Axes,
    slots: list[int],
    values: list[float],
    labels: list[str],
    title: str,
    ylabel: str = "Value",
    threshold: float | None = None,
    threshold_label: str | None = None,
) -> None:
    """Plot a simple bar chart."""
    colors = PALETTE[: len(slots)]
    bars = ax.bar(
        np.arange(len(slots)),
        values,
        color=colors,
        alpha=0.7,
        edgecolor="black",
        linewidth=0.5,
    )

    for bar, val in zip(bars, values):
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            height,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=7,
            fontweight="bold",
        )

    ax.set_xticks(np.arange(len(slots)))
    ax.set_xticklabels(labels, rotation=0)
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontweight="bold", pad=15)
    ax.set_ylim(0, max(values) * 1.15 if values else 100)

    if threshold is not None:
        ax.axhline(
            y=threshold,
            color="red",
            linestyle="--",
            linewidth=1.5,
            label=threshold_label or f"Threshold ({threshold})",
        )
        ax.legend(loc="lower right", fontsize=8)

    ax.grid(True, axis="y", alpha=0.3)


def plot_heatmap(
    ax: plt.Axes,
    matrix: np.ndarray,
    row_labels: list[str],
    col_labels: list[str],
    title: str,
    cmap: str = "RdYlGn",
    annotate: bool = True,
    vmin: float | None = None,
    vmax: float | None = None,
) -> None:
    """Plot a heatmap with annotations."""
    im = ax.imshow(
        matrix,
        cmap=cmap,
        aspect="auto",
        vmin=vmin,
        vmax=vmax,
    )

    ax.set_xticks(np.arange(len(col_labels)))
    ax.set_yticks(np.arange(len(row_labels)))
    ax.set_xticklabels(col_labels, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(row_labels, fontsize=9)

    if annotate:
        for i in range(len(row_labels)):
            for j in range(len(col_labels)):
                val = matrix[i, j]
                if np.isnan(val):
                    text = "N/A"
                else:
                    text = f"{val:.1f}"
                ax.text(
                    j,
                    i,
                    text,
                    ha="center",
                    va="center",
                    color="white" if val < 50 else "black",
                    fontsize=7,
                    fontweight="bold",
                )

    ax.set_title(title, fontweight="bold", pad=15)
    plt.colorbar(im, ax=ax, label="Accuracy (%)", fraction=0.046, pad=0.04)