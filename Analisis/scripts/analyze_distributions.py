#!/usr/bin/env python3
"""Analyze actual analog_value distributions per slot vs expected ranges."""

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

        # 1. Summary statistics per slot
        summary_rows = []
        for slot in range(16):
            slot_data = readings[readings["slot"] == slot]
            if slot_data.empty:
                continue

            r = ranges.get(slot)
            expected_min = r.analog_min if r else None
            expected_max = r.analog_max if r else None
            expected_label = r.label if r else "UNKNOWN"

            actual_min = int(slot_data["analog_value"].min())
            actual_max = int(slot_data["analog_value"].max())
            actual_mean = slot_data["analog_value"].mean()
            actual_median = slot_data["analog_value"].median()
            actual_std = slot_data["analog_value"].std()
            q1 = slot_data["analog_value"].quantile(0.01)
            q99 = slot_data["analog_value"].quantile(0.99)
            count = len(slot_data)

            summary_rows.append({
                "slot": slot,
                "label": expected_label,
                "count": count,
                "expected_min": expected_min,
                "expected_max": expected_max,
                "expected_width": (expected_max - expected_min) if expected_min and expected_max else None,
                "actual_min": actual_min,
                "actual_max": actual_max,
                "actual_mean": round(actual_mean, 2),
                "actual_median": round(actual_median, 2),
                "actual_std": round(actual_std, 2),
                "p1": round(q1, 2),
                "p99": round(q99, 2),
                "in_range_pct": round(
                    ((slot_data["analog_value"] >= expected_min) & 
                     (slot_data["analog_value"] <= expected_max)).sum() / count * 100, 2
                ) if expected_min and expected_max else 0,
            })

        summary_df = pd.DataFrame(summary_rows)
        summary_path = output_dir / "distribution_summary.csv"
        summary_df.to_csv(summary_path, index=False)
        log.info(f"Saved distribution summary to {summary_path}")

        # 2. Detailed percentiles per slot
        percentile_rows = []
        for slot in range(16):
            slot_data = readings[readings["slot"] == slot]
            if slot_data.empty:
                continue
            for p in [0.001, 0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99, 0.999]:
                percentile_rows.append({
                    "slot": slot,
                    "percentile": p,
                    "value": round(slot_data["analog_value"].quantile(p), 2),
                })
        percentile_df = pd.DataFrame(percentile_rows)
        percentile_path = output_dir / "distribution_percentiles.csv"
        percentile_df.to_csv(percentile_path, index=False)
        log.info(f"Saved percentiles to {percentile_path}")

        # 3. Range gap/overlap analysis
        range_rows = []
        for slot in range(16):
            r = ranges.get(slot)
            if r:
                range_rows.append({
                    "slot": slot,
                    "label": r.label,
                    "analog_min": r.analog_min,
                    "analog_max": r.analog_max,
                    "width": r.analog_max - r.analog_min,
                    "center": (r.analog_min + r.analog_max) / 2,
                })
        range_df = pd.DataFrame(range_rows)
        range_df = range_df.sort_values("slot")
        # Check gaps/overlaps
        range_df["gap_to_next"] = range_df["analog_min"].shift(-1) - range_df["analog_max"]
        range_path = output_dir / "range_analysis.csv"
        range_df.to_csv(range_path, index=False)
        log.info(f"Saved range analysis to {range_path}")

        # Print summary
        print(f"\n=== Distribution Summary ({'All data' if hours is None else f'Last {hours}h'}) ===")
        print(summary_df.to_string(index=False))
        print(f"\n=== Range Gaps/Overlaps ===")
        for _, row in range_df.iterrows():
            gap = row["gap_to_next"]
            if pd.notna(gap):
                status = "OVERLAP" if gap < 0 else ("GAP" if gap > 0 else "TOUCHING")
                print(f"  Slot {row['slot']:2d} ({row['label']:8s}) -> next: {gap:+.0f} [{status}]")
        print(f"\nResults saved to {output_dir}")

        return 0

    except Exception as e:
        log.error(f"Analysis failed: {e}", exc_info=True)
        return 1
    finally:
        await close_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze reading distributions per slot")
    parser.add_argument("--hours", type=int, default=None, help="Analyze last N hours")
    parser.add_argument("--output-dir", type=Path, default=Path("result/distributions"),
                        help="Output directory")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args()

    logging.getLogger().setLevel(args.log_level)
    sys.exit(asyncio.run(main(args.hours, args.output_dir)))