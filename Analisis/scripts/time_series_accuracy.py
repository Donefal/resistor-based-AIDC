#!/usr/bin/env python3
"""Analyze accuracy trends over time to detect drift."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

import pandas as pd

from db import init_db, close_db
from statistics import load_ranges, load_readings

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
log = logging.getLogger(__name__)


def calculate_accuracy_for_group(group: pd.DataFrame, ranges: dict) -> dict:
    """Calculate accuracy for a group of readings."""
    results = {}
    total_correct = 0
    total_readings = 0

    for slot in range(16):
        r = ranges.get(slot)
        if not r:
            continue
        slot_data = group[group["slot"] == slot]
        total = len(slot_data)
        if total == 0:
            continue
        correct_mask = (slot_data["analog_value"] >= r.analog_min) & \
                       (slot_data["analog_value"] <= r.analog_max)
        correct = int(correct_mask.sum())
        acc = correct / total * 100 if total > 0 else 0
        results[f"slot_{slot}_acc"] = round(acc, 2)
        results[f"slot_{slot}_total"] = total
        results[f"slot_{slot}_correct"] = correct
        total_correct += correct
        total_readings += total

    results["overall_acc"] = round(total_correct / total_readings * 100, 2) if total_readings > 0 else 0
    results["overall_total"] = total_readings
    results["overall_correct"] = total_correct
    return results


async def main(
    hours: int | None,
    output_dir: Path,
    freq: str
) -> int:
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

        # Ensure time is datetime
        readings["time"] = pd.to_datetime(readings["time"])

        # Group by time frequency
        readings["time_bin"] = readings["time"].dt.floor(freq)

        # Calculate accuracy per time bin
        time_bins = []
        for time_bin, group in readings.groupby("time_bin"):
            acc = calculate_accuracy_for_group(group, ranges)
            acc["time_bin"] = time_bin
            time_bins.append(acc)

        ts_df = pd.DataFrame(time_bins).sort_values("time_bin")
        ts_path = output_dir / f"accuracy_timeseries_{freq}.csv"
        ts_df.to_csv(ts_path, index=False)
        log.info(f"Saved time series to {ts_path}")

        # Overall accuracy trend
        overall_path = output_dir / f"overall_accuracy_{freq}.csv"
        ts_df[["time_bin", "overall_acc", "overall_total", "overall_correct"]].to_csv(overall_path, index=False)

        # Per-slot accuracy trend
        slot_cols = [c for c in ts_df.columns if c.startswith("slot_") and c.endswith("_acc")]
        slot_acc_df = ts_df[["time_bin"] + slot_cols]
        slot_acc_path = output_dir / f"per_slot_accuracy_{freq}.csv"
        slot_acc_df.to_csv(slot_acc_path, index=False)

        # Scan duration correlation
        if "scan_us" in readings.columns:
            scan_acc = []
            for scan_bin in range(0, int(readings["scan_us"].max()) + 100, 100):
                group = readings[(readings["scan_us"] >= scan_bin) & (readings["scan_us"] < scan_bin + 100)]
                if len(group) < 10:
                    continue
                acc = calculate_accuracy_for_group(group, ranges)
                acc["scan_us_bin"] = scan_bin
                scan_acc.append(acc)
            if scan_acc:
                scan_df = pd.DataFrame(scan_acc)
                scan_path = output_dir / "accuracy_vs_scan_us.csv"
                scan_df.to_csv(scan_path, index=False)
                log.info(f"Saved scan_us correlation to {scan_path}")

        # Print summary
        print(f"\n=== Time Series Accuracy ({'All data' if hours is None else f'Last {hours}h'}, freq={freq}) ===")
        print(f"Time bins: {len(ts_df)}")
        print(f"Overall accuracy range: {ts_df['overall_acc'].min():.2f}% - {ts_df['overall_acc'].max():.2f}%")
        print(f"Mean overall accuracy: {ts_df['overall_acc'].mean():.2f}%")
        print(f"\nFirst 5 bins:")
        print(ts_df.head()[["time_bin", "overall_acc", "overall_total"]].to_string(index=False))
        print(f"\nLast 5 bins:")
        print(ts_df.tail()[["time_bin", "overall_acc", "overall_total"]].to_string(index=False))
        print(f"\nResults saved to {output_dir}")

        return 0

    except Exception as e:
        log.error(f"Analysis failed: {e}", exc_info=True)
        return 1
    finally:
        await close_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze accuracy trends over time")
    parser.add_argument("--hours", type=int, default=None, help="Analyze last N hours")
    parser.add_argument("--output-dir", type=Path, default=Path("result/timeseries"),
                        help="Output directory")
    parser.add_argument("--freq", default="1H", help="Pandas frequency string (e.g., 1H, 30T, 1D)")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args()

    logging.getLogger().setLevel(args.log_level)
    sys.exit(asyncio.run(main(args.hours, args.output_dir, args.freq)))