#!/usr/bin/env python3
"""Compute final non-overlapping ranges from actual reading data."""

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


def clean_and_compute_percentiles(
    readings: pd.DataFrame,
    slot: int,
    p_low: float = 0.01,
    p_high: float = 0.99
) -> dict:
    """Clean data and compute robust percentiles for a slot."""
    slot_data = readings[readings["slot"] == slot]["analog_value"]
    total_count = len(slot_data)
    
    # Remove known artifacts: 0 (failed read) and 4095 (saturation)
    clean = slot_data[(slot_data > 0) & (slot_data < 4095)]
    clean_count = len(clean)
    artifact_pct = (total_count - clean_count) / total_count * 100 if total_count > 0 else 0
    
    if clean_count == 0:
        log.warning(f"Slot {slot}: No clean data after artifact removal!")
        return {
            "slot": slot,
            "clean_count": 0,
            "total_count": total_count,
            "artifact_pct": artifact_pct,
            "p1": None,
            "median": None,
            "p99": None,
        }
    
    p1 = clean.quantile(p_low)
    median = clean.median()
    p99 = clean.quantile(p_high)
    
    return {
        "slot": slot,
        "clean_count": clean_count,
        "total_count": total_count,
        "artifact_pct": round(artifact_pct, 1),
        "p1": round(p1),
        "median": round(median),
        "p99": round(p99),
    }


def enforce_non_overlapping(
    slot_stats: list[dict],
    min_gap: int = 50,
    min_width: int = 30
) -> list[dict]:
    """
    Compute optimal non-overlapping ranges using decision boundaries.
    Place boundaries at midpoints between medians, then expand to P1/P99 where possible.
    """
    # Sort by slot (0 to 15)
    slot_stats = sorted(slot_stats, key=lambda x: x["slot"])
    
    # Extract medians for clean slots
    medians = {}  # slot -> median
    for stat in slot_stats:
        if stat["clean_count"] > 0:
            medians[stat["slot"]] = stat["median"]
    
    # Step 1: Compute decision boundaries between adjacent slots
    # Boundary between slot i and i+1 = midpoint of their medians
    boundaries = {}  # slot -> (lower_bound, upper_bound)
    
    for i in range(16):
        if i not in medians:
            continue
        
        # Upper boundary (between i and i-1)
        if i == 0:
            upper = 4095  # Top of range
        elif (i - 1) in medians:
            upper = (medians[i] + medians[i - 1]) // 2
        else:
            upper = 4095
        
        # Lower boundary (between i and i+1)
        if i == 15:
            lower = 0  # Bottom of range
        elif (i + 1) in medians:
            lower = (medians[i] + medians[i + 1]) // 2
        else:
            lower = 0
        
        boundaries[i] = (lower, upper)
    
    # Step 2: For each slot, expand from boundary to P1/P99 where possible
    # But don't cross boundaries
    final = []
    for i in range(16):
        if i not in medians:
            # Fallback
            if i == 0:
                final.append({"slot": i, "min": 4000, "max": 4095, "width": 95})
            elif i == 15:
                final.append({"slot": i, "min": 0, "max": 100, "width": 100})
            else:
                # Place between neighbors
                upper = final[-1]["min"] - min_gap if final else 4095
                lower = max(0, upper - min_width)
                final.append({"slot": i, "min": lower, "max": upper, "width": upper - lower})
            continue
        
        lower_bound, upper_bound = boundaries[i]
        stat = next(s for s in slot_stats if s["slot"] == i)
        p1 = stat["p1"]
        p99 = stat["p99"]
        
        # Expand from median to boundaries, but clamp to P1/P99
        final_min = max(lower_bound, p1)
        final_max = min(upper_bound, p99)
        
        # Ensure minimum width - if too narrow, expand toward median
        if final_max - final_min < min_width:
            # Try to expand symmetrically from median
            median = stat["median"]
            half = min_width / 2
            final_min = median - half
            final_max = median + half
            # Clamp to boundaries
            final_min = max(lower_bound, final_min)
            final_max = min(upper_bound, final_max)
            # If still too narrow, just use what we have
            if final_max - final_min < min_width:
                final_min = max(lower_bound, min(median - min_width, final_min))
                final_max = min(upper_bound, max(median + min_width, final_max))
        
        final.append({
            "slot": i,
            "min": int(round(final_min)),
            "max": int(round(final_max)),
            "width": int(round(final_max - final_min)),
        })
    
    # Step 3: Validate and fix any remaining issues
    # Ensure monotonic decreasing and minimum gaps
    for i in range(1, 16):
        if final[i]["max"] >= final[i-1]["min"]:
            # Overlap - adjust boundary to midpoint
            mid = (final[i-1]["min"] + final[i]["max"]) // 2
            final[i-1]["min"] = mid + min_gap // 2
            final[i]["max"] = mid - min_gap // 2
            final[i-1]["width"] = final[i-1]["max"] - final[i-1]["min"]
            final[i]["width"] = final[i]["max"] - final[i]["min"]
    
    # Ensure minimum width
    for r in final:
        if r["width"] < min_width:
            # Expand around center
            center = (r["min"] + r["max"]) // 2
            r["min"] = max(0, center - min_width // 2)
            r["max"] = min(4095, center + min_width // 2)
            r["width"] = r["max"] - r["min"]
    
    # Final clamp
    for r in final:
        r["min"] = max(0, min(4095, r["min"]))
        r["max"] = max(0, min(4095, r["max"]))
        if r["min"] >= r["max"]:
            r["max"] = r["min"] + min_width
        r["width"] = r["max"] - r["min"]
    
    # Merge back with original stats
    results = []
    for i, stat in enumerate(slot_stats):
        if i < len(final):
            results.append({
                **stat,
                "final_min": final[i]["min"],
                "final_max": final[i]["max"],
                "final_width": final[i]["width"],
            })
        else:
            results.append(stat)
    
    return results


def generate_sql(results: list[dict], min_gap: int, min_width: int) -> str:
    """Generate SQL UPDATE statements."""
    lines = [
        f"-- Final non-overlapping ranges (MIN_GAP={min_gap}, MIN_WIDTH={min_width})",
        f"-- Computed from clean P1/P99 percentiles (artifacts removed)",
        "",
    ]
    for r in results:
        if r.get("final_min") is not None:
            lines.append(
                f"UPDATE ranges SET analog_min = {r['final_min']}, analog_max = {r['final_max']} "
                f"WHERE id = {r['slot'] + 1};  -- {r.get('label', 'UNKNOWN')}"
            )
    return "\n".join(lines)


def generate_validation_csv(results: list[dict], min_gap: int, min_width: int, ranges: dict) -> pd.DataFrame:
    """Generate validation data for the computed ranges."""
    rows = []
    for i, r in enumerate(results):
        slot = r["slot"]
        label = r.get("label", ranges.get(slot, {}).label if slot in ranges else "UNKNOWN")
        
        gap_to_prev = None
        gap_to_next = None
        
        if i > 0:
            gap_to_prev = results[i - 1]["final_min"] - r["final_max"]
        if i < len(results) - 1:
            gap_to_next = r["final_min"] - results[i + 1]["final_max"]
        
        rows.append({
            "slot": slot,
            "label": label,
            "clean_p1": r.get("p1"),
            "clean_median": r.get("median"),
            "clean_p99": r.get("p99"),
            "final_min": r.get("final_min"),
            "final_max": r.get("final_max"),
            "final_width": r.get("final_width"),
            "gap_to_prev": gap_to_prev,
            "gap_to_next": gap_to_next,
            "clean_count": r.get("clean_count"),
            "total_count": r.get("total_count"),
            "artifact_pct": r.get("artifact_pct"),
            "min_gap_ok": (gap_to_prev is None or gap_to_prev >= min_gap) and (gap_to_next is None or gap_to_next >= min_gap),
            "width_ok": r.get("final_width", 0) >= min_width,
            "bounds_ok": 0 <= r.get("final_min", 0) < r.get("final_max", 0) <= 4095,
        })
    return pd.DataFrame(rows)


async def main(
    hours: int | None,
    output_dir: Path,
    min_gap: int,
    min_width: int,
    p_low: float,
    p_high: float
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

        # Step 1: Compute clean percentiles per slot
        log.info("Computing clean percentiles...")
        slot_stats = []
        for slot in range(16):
            r = ranges.get(slot)
            stat = clean_and_compute_percentiles(readings, slot, p_low, p_high)
            if r:
                stat["label"] = r.label
            slot_stats.append(stat)
            if stat["clean_count"] > 0:
                log.info(f"  Slot {slot:2d} ({stat.get('label','?'):8s}): "
                        f"P1={stat['p1']}, Med={stat['median']}, P99={stat['p99']}, "
                        f"artifacts={stat['artifact_pct']:.1f}%")

        # Step 2: Enforce non-overlapping
        log.info(f"Enforcing non-overlapping (min_gap={min_gap}, min_width={min_width})...")
        final_results = enforce_non_overlapping(slot_stats, min_gap, min_width)

        # Step 3: Generate outputs
        # Final ranges CSV
        final_rows = []
        for r in final_results:
            final_rows.append({
                "slot": r["slot"],
                "label": r.get("label", "UNKNOWN"),
                "clean_p1": r.get("p1"),
                "clean_median": r.get("median"),
                "clean_p99": r.get("p99"),
                "final_min": r.get("final_min"),
                "final_max": r.get("final_max"),
                "final_width": r.get("final_width"),
                "clean_count": r.get("clean_count"),
                "total_count": r.get("total_count"),
                "artifact_pct": r.get("artifact_pct"),
            })
        final_df = pd.DataFrame(final_rows)
        final_path = output_dir / "final_ranges.csv"
        final_df.to_csv(final_path, index=False)
        log.info(f"Saved final ranges to {final_path}")

        # Validation CSV
        val_df = generate_validation_csv(final_results, min_gap, min_width, ranges)
        val_path = output_dir / "range_validation.csv"
        val_df.to_csv(val_path, index=False)
        log.info(f"Saved validation to {val_path}")

        # SQL
        sql = generate_sql(final_results, min_gap, min_width)
        sql_path = output_dir / "update_ranges.sql"
        sql_path.write_text(sql)
        log.info(f"Generated SQL: {sql_path}")

        # Print summary
        print(f"\n=== Final Non-Overlapping Ranges ===")
        print(f"Parameters: min_gap={min_gap}, min_width={min_width}, P{p_low:.0%}/P{p_high:.0%}")
        print()
        print(f"{'Slot':>4} {'Label':>8} {'Clean P1':>8} {'Median':>8} {'Clean P99':>8} "
              f"{'Final Min':>10} {'Final Max':>10} {'Width':>6} {'Gap Prev':>8} {'Gap Next':>8} {'Artifacts':>8}")
        print("-" * 100)
        for i, r in enumerate(final_results):
            gap_prev = ""
            gap_next = ""
            if i > 0:
                gap_prev = final_results[i-1]["final_min"] - r["final_max"]
            if i < len(final_results) - 1:
                gap_next = r["final_min"] - final_results[i+1]["final_max"]
            print(f"{r['slot']:4d} {r.get('label','?'):>8} "
                  f"{r.get('p1', 'N/A'):>8} {r.get('median', 'N/A'):>8} {r.get('p99', 'N/A'):>8} "
                  f"{r.get('final_min', 'N/A'):>10} {r.get('final_max', 'N/A'):>10} "
                  f"{r.get('final_width', 'N/A'):>6} "
                  f"{str(gap_prev):>8} {str(gap_next):>8} {r.get('artifact_pct', 0):>7.1f}%")
        
        # Validation summary
        print(f"\n=== Validation ===")
        all_gaps_ok = all(
            (val_df.iloc[i]["gap_to_prev"] is None or val_df.iloc[i]["gap_to_prev"] >= min_gap) and
            (val_df.iloc[i]["gap_to_next"] is None or val_df.iloc[i]["gap_to_next"] >= min_gap)
            for i in range(len(val_df))
        )
        all_width_ok = all(val_df["width_ok"])
        all_bounds_ok = all(val_df["bounds_ok"])
        print(f"  Min gap ({min_gap}) respected: {'✅' if all_gaps_ok else '❌'}")
        print(f"  Min width ({min_width}) respected: {'✅' if all_width_ok else '❌'}")
        print(f"  Bounds [0,4095] respected: {'✅' if all_bounds_ok else '❌'}")
        print(f"\nResults saved to {output_dir}")

        return 0

    except Exception as e:
        log.error(f"Analysis failed: {e}", exc_info=True)
        return 1
    finally:
        await close_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compute final non-overlapping ranges")
    parser.add_argument("--hours", type=int, default=None, help="Analyze last N hours")
    parser.add_argument("--output-dir", type=Path, default=Path("result/final_ranges"),
                        help="Output directory")
    parser.add_argument("--min-gap", type=int, default=50, help="Minimum gap between adjacent ranges")
    parser.add_argument("--min-width", type=int, default=30, help="Minimum range width")
    parser.add_argument("--p-low", type=float, default=0.01, help="Lower percentile (default: 0.01)")
    parser.add_argument("--p-high", type=float, default=0.99, help="Upper percentile (default: 0.99)")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args()

    logging.getLogger().setLevel(args.log_level)
    sys.exit(asyncio.run(main(args.hours, args.output_dir, args.min_gap, args.min_width, args.p_low, args.p_high)))