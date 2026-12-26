"""Generate graphs for Analyze 2 (new database data).

Graphs:
  B1: Floating bar — ranges table lookup values (expected_min to expected_max)
  B2: Confusion matrix heatmap
  B3: Box plot — reading distributions per slot
  B4: Bar chart — Accuracy per slot
"""

import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from utils import (
    ANALYSIS_ROOT,
    PALETTE,
    SLOT_LABELS,
    load_csv,
    plot_bar_chart,
    plot_box_plot,
    plot_confusion_matrix,
    plot_simple_floating_bar,
    save_fig,
)

log = logging.getLogger(__name__)

ANALYZE2_DIR = ANALYSIS_ROOT / "Analyze 2"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "figures" / "analyze2"


def build_ranges_from_summary(df: pd.DataFrame) -> list[dict]:
    """Build ranges from distribution_summary.csv using expected_min/expected_max."""
    ranges = []
    for _, row in df.iterrows():
        slot = int(row["slot"])
        ranges.append({
            "slot": slot,
            "label": row["label"],
            "min": int(row["expected_min"]),
            "max": int(row["expected_max"]),
        })
    return sorted(ranges, key=lambda x: x["slot"])


def graph_b1_floating_bar_db_ranges() -> None:
    """B1: Simple floating bar — ranges table lookup values."""
    df = load_csv(ANALYZE2_DIR / "distributions" / "distribution_summary.csv")
    if df.empty:
        return

    ranges = build_ranges_from_summary(df)

    fig, ax = plt.subplots(figsize=(10, 6))
    plot_simple_floating_bar(
        ax,
        ranges,
        title="Analyze 2 — Ranges Table Lookup Values per Slot",
        xlabel="Analog Value (0–4095)",
    )
    save_fig(fig, OUTPUT_DIR, "B1_floating_bar_db_ranges")


def graph_b2_confusion_matrix() -> None:
    """B2: Confusion matrix heatmap."""
    df = load_csv(ANALYZE2_DIR / "confusion" / "confusion_matrix.csv")
    if df.empty:
        return

    fig, ax = plt.subplots(figsize=(12, 10))
    plot_confusion_matrix(
        ax,
        df,
        title="Analyze 2 — Confusion Matrix (Actual vs Predicted)",
        cmap="YlOrRd",
    )
    save_fig(fig, OUTPUT_DIR, "B2_confusion_matrix")


def graph_b3_box_plot_distributions() -> None:
    """B3: Box plot — reading distributions per slot with calibrated range overlay."""
    df = load_csv(ANALYZE2_DIR / "distributions" / "distribution_summary.csv")
    if df.empty:
        return

    # Build synthetic readings data from summary statistics
    np.random.seed(42)
    slot_data = {}
    ranges_dict = {}

    for _, row in df.iterrows():
        slot = int(row["slot"])
        actual_min = row["actual_min"]
        actual_max = row["actual_max"]
        p1 = row["p1"]
        median = row["actual_median"]
        p99 = row["p99"]
        expected_min = row["expected_min"]
        expected_max = row["expected_max"]

        ranges_dict[slot] = (int(expected_min), int(expected_max))

        n = int(row["count"])
        data = np.random.normal(median, (p99 - p1) / 4, n)
        data = np.clip(data, actual_min, actual_max)
        slot_data[slot] = data

    fig, ax = plt.subplots(figsize=(12, 6))
    plot_box_plot(
        ax,
        pd.DataFrame({
            "slot": np.repeat(range(16), [len(slot_data.get(s, [0])) for s in range(16)]),
            "analog_value": np.concatenate([slot_data.get(s, [0]) for s in range(16)]),
        }),
        ranges_dict,
        title="Analyze 2 — Reading Distributions per Slot (Box Plot)",
        ylabel="Analog Value",
    )
    save_fig(fig, OUTPUT_DIR, "B3_box_plot_distributions")


def graph_b4_bar_accuracy() -> None:
    """B4: Bar chart - Accuracy per slot."""
    df = load_csv(ANALYZE2_DIR / "accuracy_per_slot.csv")
    if df.empty:
        return

    slots = sorted(df["slot"].unique())
    accuracies = []
    labels = []
    for s in slots:
        row = df[df["slot"] == s].iloc[0]
        accuracies.append(row["accuracy_pct"])
        labels.append(f"{row['label']}\n(S{s})")

    fig, ax = plt.subplots(figsize=(12, 6))
    plot_bar_chart(
        ax,
        slots,
        accuracies,
        labels,
        title="Analyze 2 — Reading Accuracy per Slot",
        ylabel="Accuracy (%)",
        threshold=90.0,
        threshold_label="90% Target",
    )
    save_fig(fig, OUTPUT_DIR, "B4_bar_accuracy_per_slot")


def run_all() -> None:
    """Run all Analyze 2 graphs."""
    log.info("=== Generating Analyze 2 Graphs ===")
    graph_b1_floating_bar_db_ranges()
    graph_b2_confusion_matrix()
    graph_b3_box_plot_distributions()
    graph_b4_bar_accuracy()
    log.info("=== Analyze 2 Graphs Complete ===")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    run_all()