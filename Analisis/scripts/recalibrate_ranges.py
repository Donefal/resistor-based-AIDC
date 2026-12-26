#!/usr/bin/env python3
"""Suggest recalibrated ranges based on actual reading distributions."""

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


def suggest_ranges(
    readings: pd.DataFrame,
    ranges: dict,
    method: str = "percentile",
    p_low: float = 0.005,
    p_high: float = 0.995,
    margin_pct: float = 5.0
) -> pd.DataFrame:
    """Suggest new ranges based on actual data."""
    rows = []
    for slot in range(16):
        slot_data = readings[readings["slot"] == slot]
        if slot_data.empty:
            continue

        r = ranges.get(slot)
        old_label = r.label if r else f"SLOT_{slot}"
        old_min = r.analog_min if r else None
        old_max = r.analog_max if r else None

        values = slot_data["analog_value"]

        if method == "percentile":
            new_min = values.quantile(p_low)
            new_max = values.quantile(p_high)
        elif method == "mean_std":
            mean = values.mean()
            std = values.std()
            new_min = mean - 3 * std
            new_max = mean + 3 * std
        elif method == "iqr":
            q1 = values.quantile(0.25)
            q3 = values.quantile(0.75)
            iqr = q3 - q1
            new_min = q1 - 1.5 * iqr
            new_max = q3 + 1.5 * iqr
        else:
            raise ValueError(f"Unknown method: {method}")

        # Add margin
        width = new_max - new_min
        margin = width * margin_pct / 100
        new_min = max(0, new_min - margin)
        new_max = min(4095, new_max + margin)

        new_min = int(round(new_min))
        new_max = int(round(new_max))

        rows.append({
            "slot": slot,
            "label": old_label,
            "old_min": old_min,
            "old_max": old_max,
            "old_width": (old_max - old_min) if old_min and old_max else None,
            "new_min": new_min,
            "new_max": new_max,
            "new_width": new_max - new_min,
            "sample_count": len(slot_data),
            "actual_min": int(values.min()),
            "actual_max": int(values.max()),
            "mean": round(values.mean(), 2),
            "std": round(values.std(), 2),
            "method": method,
        })

    return pd.DataFrame(rows)


def generate_sql_update(df: pd.DataFrame) -> str:
    """Generate SQL UPDATE statements for the ranges table."""
    lines = ["-- Recalibrated ranges based on actual data", ""]
    for _, row in df.iterrows():
        lines.append(
            f"UPDATE ranges SET analog_min = {row['new_min']}, analog_max = {row['new_max']} "
            f"WHERE id = {row['slot'] + 1};  -- {row['label']}"
        )
    return "\n".join(lines)


async def main(
    hours: int | None,
    output_dir: Path,
    method: str,
    p_low: float,
    p_high: float,
    margin_pct: float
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

        # Generate suggestions with multiple methods
        methods = ["percentile", "mean_std", "iqr"]
        all_results = {}

        for m in methods:
            if m == "percentile":
                df = suggest_ranges(readings, ranges, method=m, p_low=p_low, p_high=p_high, margin_pct=margin_pct)
            else:
                df = suggest_ranges(readings, ranges, method=m, margin_pct=margin_pct)
            all_results[m] = df
            path = output_dir / f"recalibrated_ranges_{m}.csv"
            df.to_csv(path, index=False)
            log.info(f"Saved {m} suggestions to {path}")

        # Combined comparison
        combined_rows = []
        for slot in range(16):
            row_data = {"slot": slot, "label": ranges.get(slot).label if ranges.get(slot) else "UNKNOWN"}
            for m in methods:
                df = all_results[m]
                slot_row = df[df["slot"] == slot]
                if not slot_row.empty:
                    row_data[f"{m}_min"] = int(slot_row.iloc[0]["new_min"])
                    row_data[f"{m}_max"] = int(slot_row.iloc[0]["new_max"])
                    row_data[f"{m}_width"] = int(slot_row.iloc[0]["new_width"])
            combined_rows.append(row_data)

        combined_df = pd.DataFrame(combined_rows)
        combined_path = output_dir / "recalibrated_ranges_comparison.csv"
        combined_df.to_csv(combined_path, index=False)
        log.info(f"Saved comparison to {combined_path}")

        # Generate SQL for percentile method (recommended)
        sql = generate_sql_update(all_results["percentile"])
        sql_path = output_dir / "update_ranges.sql"
        sql_path.write_text(sql)
        log.info(f"Generated SQL update script: {sql_path}")

        # Print summary
        print(f"\n=== Recalibration Suggestions ({'All data' if hours is None else f'Last {hours}h'}) ===")
        print(f"Method: percentile (p_low={p_low}, p_high={p_high}, margin={margin_pct}%)")
        print()
        df = all_results["percentile"]
        print(df[["slot", "label", "old_min", "old_max", "new_min", "new_max", "sample_count"]].to_string(index=False))
        print(f"\nResults saved to {output_dir}")
        print(f"SQL update script: {sql_path}")

        return 0

    except Exception as e:
        log.error(f"Analysis failed: {e}", exc_info=True)
        return 1
    finally:
        await close_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Suggest recalibrated ranges from actual data")
    parser.add_argument("--hours", type=int, default=None, help="Analyze last N hours")
    parser.add_argument("--output-dir", type=Path, default=Path("result/recalibration"),
                        help="Output directory")
    parser.add_argument("--method", default="percentile",
                        choices=["percentile", "mean_std", "iqr", "all"],
                        help="Method for range calculation")
    parser.add_argument("--p-low", type=float, default=0.005, help="Lower percentile (default: 0.005)")
    parser.add_argument("--p-high", type=float, default=0.995, help="Upper percentile (default: 0.995)")
    parser.add_argument("--margin", type=float, default=5.0, help="Margin percentage (default: 5)")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args()

    logging.getLogger().setLevel(args.log_level)
    sys.exit(asyncio.run(main(args.hours, args.output_dir, args.method, args.p_low, args.p_high, args.margin)))