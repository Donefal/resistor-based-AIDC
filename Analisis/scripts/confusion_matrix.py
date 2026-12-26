#!/usr/bin/env python3
"""Build confusion matrix: which label does each reading actually match?"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from db import init_db, close_db
from statistics import load_ranges, load_readings

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
log = logging.getLogger(__name__)


def find_closest_range(analog_value: int, ranges: dict) -> tuple[int, str, int]:
    """Find the range whose center is closest to the analog value."""
    min_dist = float('inf')
    best_slot = -1
    best_label = "UNKNOWN"
    best_center = 0

    for slot, r in ranges.items():
        center = (r.analog_min + r.analog_max) / 2
        dist = abs(analog_value - center)
        if dist < min_dist:
            min_dist = dist
            best_slot = slot
            best_label = r.label
            best_center = center

    return best_slot, best_label, int(round(best_center))


async def main(hours: int | None, output_dir: Path) -> int:
    try:
        db = await init_db()
        pool = db.pool

        log.info("Loading ranges and readings...")
        ranges = await load_ranges(pool)
        readings = await load_readings(pool, time_window_hours=hours)

        if readings.empty:
            log.warning("No readings found")
            return 1

        output_dir.mkdir(parents=True, exist_ok=True)

        # For each reading, find which range it's closest to
        results = []
        for _, row in readings.iterrows():
            actual_slot = row["slot"]
            analog_value = row["analog_value"]
            predicted_slot, predicted_label, center = find_closest_range(analog_value, ranges)
            actual_label = ranges[actual_slot].label if actual_slot in ranges else "UNKNOWN"

            results.append({
                "time": row["time"],
                "actual_slot": actual_slot,
                "actual_label": actual_label,
                "analog_value": analog_value,
                "predicted_slot": predicted_slot,
                "predicted_label": predicted_label,
                "range_center": center,
                "distance": abs(analog_value - center),
                "correct": actual_slot == predicted_slot,
            })

        df = pd.DataFrame(results)

        # 1. Confusion matrix (actual vs predicted)
        labels = [ranges[s].label for s in range(16) if s in ranges]
        confusion = pd.crosstab(
            df["actual_label"],
            df["predicted_label"],
            rownames=["Actual"],
            colnames=["Predicted"]
        )
        # Ensure all labels present
        for lbl in labels:
            if lbl not in confusion.index:
                confusion.loc[lbl] = 0
            if lbl not in confusion.columns:
                confusion[lbl] = 0
        confusion = confusion.reindex(index=labels, columns=labels, fill_value=0)

        confusion_path = output_dir / "confusion_matrix.csv"
        confusion.to_csv(confusion_path)
        log.info(f"Saved confusion matrix to {confusion_path}")

        # 2. Per-slot prediction breakdown
        pred_breakdown = df.groupby(["actual_slot", "actual_label", "predicted_slot", "predicted_label"]).size().reset_index(name="count")
        pred_breakdown = pred_breakdown.sort_values(["actual_slot", "count"], ascending=[True, False])
        breakdown_path = output_dir / "prediction_breakdown.csv"
        pred_breakdown.to_csv(breakdown_path, index=False)
        log.info(f"Saved prediction breakdown to {breakdown_path}")

        # 3. Overall accuracy based on closest range
        overall_correct = df["correct"].sum()
        overall_total = len(df)
        overall_acc = overall_correct / overall_total * 100

        # 4. Per-slot accuracy based on closest range
        slot_acc = df.groupby(["actual_slot", "actual_label"]).agg(
            total=("correct", "count"),
            correct=("correct", "sum")
        ).reset_index()
        slot_acc["accuracy_pct"] = (slot_acc["correct"] / slot_acc["total"] * 100).round(2)

        acc_path = output_dir / "closest_range_accuracy.csv"
        slot_acc.to_csv(acc_path, index=False)
        log.info(f"Saved closest-range accuracy to {acc_path}")

        # 5. Distance statistics
        dist_stats = df.groupby(["actual_slot", "actual_label"]).agg(
            mean_dist=("distance", "mean"),
            median_dist=("distance", "median"),
            max_dist=("distance", "max"),
            std_dist=("distance", "std"),
        ).reset_index()
        dist_path = output_dir / "distance_stats.csv"
        dist_stats.to_csv(dist_path, index=False)
        log.info(f"Saved distance stats to {dist_path}")

        # Print summary
        print(f"\n=== Confusion Matrix Analysis ({'All data' if hours is None else f'Last {hours}h'}) ===")
        print(f"Total readings: {overall_total}")
        print(f"Closest-range accuracy: {overall_acc:.2f}% ({overall_correct}/{overall_total})")
        print(f"\nPer-slot closest-range accuracy:")
        print(slot_acc[["actual_slot", "actual_label", "total", "correct", "accuracy_pct"]].to_string(index=False))
        print(f"\nConfusion matrix (rows=actual, cols=predicted):")
        print(confusion.to_string())
        print(f"\nResults saved to {output_dir}")

        return 0

    except Exception as e:
        log.error(f"Analysis failed: {e}", exc_info=True)
        return 1
    finally:
        await close_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build confusion matrix for readings")
    parser.add_argument("--hours", type=int, default=None, help="Analyze last N hours")
    parser.add_argument("--output-dir", type=Path, default=Path("result/confusion"),
                        help="Output directory")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args()

    logging.getLogger().setLevel(args.log_level)
    sys.exit(asyncio.run(main(args.hours, args.output_dir)))