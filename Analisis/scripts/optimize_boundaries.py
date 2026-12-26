#!/usr/bin/env python3
"""Optimize range boundaries for maximum classification accuracy."""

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


def compute_clean_stats(readings: pd.DataFrame, slot: int) -> dict:
    """Compute clean statistics for a slot (excluding 0 and 4095)."""
    slot_data = readings[readings["slot"] == slot]["analog_value"]
    total = len(slot_data)
    clean = slot_data[(slot_data > 0) & (slot_data < 4095)]
    clean_count = len(clean)
    
    if clean_count == 0:
        return {"slot": slot, "total": total, "clean_count": 0}
    
    return {
        "slot": slot,
        "total": total,
        "clean_count": clean_count,
        "artifact_pct": round((total - clean_count) / total * 100, 1),
        "min": int(clean.min()),
        "max": int(clean.max()),
        "median": int(np.median(clean)),
        "p1": int(np.percentile(clean, 1)),
        "p5": int(np.percentile(clean, 5)),
        "p10": int(np.percentile(clean, 10)),
        "p90": int(np.percentile(clean, 90)),
        "p95": int(np.percentile(clean, 95)),
        "p99": int(np.percentile(clean, 99)),
    }


def evaluate_accuracy(readings: pd.DataFrame, boundaries: dict) -> tuple[float, dict]:
    """Evaluate accuracy for given boundaries."""
    slot_correct = {}
    slot_total = {}
    
    for slot in range(16):
        slot_data = readings[readings["slot"] == slot]["analog_value"].values
        if len(slot_data) == 0:
            continue
        
        lower = boundaries.get(slot, (0, 4095))[0]
        upper = boundaries.get(slot, (0, 4095))[1]
        
        correct = np.sum((slot_data >= lower) & (slot_data <= upper))
        slot_correct[slot] = int(correct)
        slot_total[slot] = len(slot_data)
    
    total_correct = sum(slot_correct.values())
    total = sum(slot_total.values())
    overall = total_correct / total * 100 if total > 0 else 0
    
    per_slot = {}
    for slot in range(16):
        if slot in slot_total:
            per_slot[slot] = {
                "correct": slot_correct.get(slot, 0),
                "total": slot_total[slot],
                "accuracy": round(slot_correct.get(slot, 0) / slot_total[slot] * 100, 2)
            }
    
    return overall, per_slot


def find_optimal_boundary(clean_a: np.ndarray, clean_b: np.ndarray) -> int:
    """
    Find the boundary between two slots that minimizes total misclassification.
    Slot A has higher analog values, Slot B has lower.
    Returns the boundary value (values > boundary go to A, <= boundary go to B).
    """
    if len(clean_a) == 0 or len(clean_b) == 0:
        med_a = np.median(clean_a) if len(clean_a) > 0 else 4095
        med_b = np.median(clean_b) if len(clean_b) > 0 else 0
        return int((med_a + med_b) // 2)
    
    # For well-separated distributions, optimal boundary is between medians
    med_a = np.median(clean_a)
    med_b = np.median(clean_b)
    
    if abs(med_a - med_b) > 100:
        return int((med_a + med_b) // 2)
    
    # For close distributions, search near medians
    search_min = int(min(np.percentile(clean_a, 1), np.percentile(clean_b, 1)))
    search_max = int(max(np.percentile(clean_a, 99), np.percentile(clean_b, 99)))
    
    best_boundary = int((med_a + med_b) // 2)
    best_errors = len(clean_a) + len(clean_b)
    
    for b in range(search_min, search_max + 1):
        # Slot A (higher values): readings > b
        # Slot B (lower values): readings <= b
        errors_a = np.sum(clean_a <= b)  # A's readings that fall in B's range
        errors_b = np.sum(clean_b > b)   # B's readings that fall in A's range
        total_errors = errors_a + errors_b
        
        if total_errors < best_errors:
            best_errors = total_errors
            best_boundary = b
    
    return best_boundary


def optimize_boundaries(readings: pd.DataFrame, clean_stats: dict, min_gap: int = 0) -> dict:
    """
    Optimize boundaries for maximum accuracy.
    
    Strategy:
    1. Start with clean P1/P99 as ideal ranges for each slot
    2. Detect overlaps between adjacent slots
    3. For overlapping pairs, find optimal boundary and adjust
    4. Apply min_gap by shifting boundaries
    """
    # Get clean data for each slot
    clean_data = {}
    for slot in range(16):
        if slot in clean_stats and clean_stats[slot]["clean_count"] > 0:
            slot_data = readings[readings["slot"] == slot]["analog_value"]
            clean = slot_data[(slot_data > 0) & (slot_data < 4095)].values
            clean_data[slot] = clean
    
    # Step 1: Ideal ranges = clean P1/P99
    ideal_ranges = {}
    for slot in range(16):
        if slot in clean_stats and clean_stats[slot]["clean_count"] > 0:
            s = clean_stats[slot]
            ideal_ranges[slot] = (s["p1"], s["p99"])
    
    # Step 2: Find overlapping pairs and compute optimal boundaries
    # Slot i has HIGHER analog values than slot i+1
    # Slot i range: [min_i, max_i] where min_i < max_i
    # Slot i+1 range: [min_{i+1}, max_{i+1}] where min_{i+1} < max_{i+1}
    # They overlap if max_{i+1} >= min_i
    pair_boundaries = {}
    for slot in range(15):
        if slot in ideal_ranges and (slot + 1) in ideal_ranges:
            min_i, max_i = ideal_ranges[slot]        # slot i (higher analog)
            min_ip1, max_ip1 = ideal_ranges[slot + 1]  # slot i+1 (lower analog)
            
            # Check overlap: next slot's max >= current slot's min
            if max_ip1 >= min_i:
                # Overlap detected - find optimal boundary
                if slot in clean_data and (slot + 1) in clean_data:
                    boundary = find_optimal_boundary(clean_data[slot], clean_data[slot + 1])
                    pair_boundaries[(slot, slot + 1)] = boundary
                    log.info(f"  Overlap {slot}-{slot+1}: slot {slot}=[{min_i}-{max_i}], slot {slot+1}=[{min_ip1}-{max_ip1}], "
                            f"optimal boundary={boundary}")
                else:
                    # No clean data for optimization, use midpoint
                    boundary = (min_i + max_ip1) // 2
                    pair_boundaries[(slot, slot + 1)] = boundary
                    log.info(f"  Overlap {slot}-{slot+1}: fallback boundary={boundary}")
            else:
                # No overlap - gap exists naturally
                pair_boundaries[(slot, slot + 1)] = None
                gap = min_i - max_ip1
                log.info(f"  Gap {slot}-{slot+1}: natural gap of {gap}")
    
    # Step 3: Build final ranges using boundaries
    # For each slot, range = [lower_bound, upper_bound]
    # lower_bound comes from boundary with previous slot (higher analog)
    # upper_bound comes from boundary with next slot (lower analog)
    half_gap = min_gap // 2
    boundaries = {}
    
    for slot in range(16):
        if slot not in ideal_ranges:
            # No clean data - use fallback between neighbors
            if slot == 0:
                boundaries[slot] = (4000, 4095)
            elif slot == 15:
                boundaries[slot] = (0, 100)
            else:
                prev = boundaries[slot - 1]
                nxt = boundaries[slot + 1] if slot < 15 else (0, 100)
                boundaries[slot] = (prev[1] + 1, nxt[0] - 1)
            continue
        
        ideal_min, ideal_max = ideal_ranges[slot]
        
        # Determine lower bound (from boundary with slot-1)
        if slot == 0:
            # Top slot - no upper neighbor boundary constraint on max
            lower = ideal_min
        else:
            # Boundary with previous slot (higher analog value)
            if (slot - 1, slot) in pair_boundaries and pair_boundaries[(slot - 1, slot)] is not None:
                # Use optimal boundary + half_gap
                lower = pair_boundaries[(slot - 1, slot)] + half_gap
            else:
                # No overlap with previous - use ideal min
                lower = ideal_min
        
        # Determine upper bound (from boundary with slot+1)
        if slot == 15:
            # Bottom slot
            upper = ideal_max
        else:
            # Boundary with next slot (lower analog value)
            if (slot, slot + 1) in pair_boundaries and pair_boundaries[(slot, slot + 1)] is not None:
                upper = pair_boundaries[(slot, slot + 1)] - half_gap
            else:
                # No overlap with next - use ideal max
                upper = ideal_max
        
        # Clamp to valid range
        lower = max(0, lower)
        upper = min(4095, upper)
        
        # Ensure lower <= upper
        if lower >= upper:
            # Fallback to ideal range
            lower = ideal_min
            upper = ideal_max
        
        boundaries[slot] = (lower, upper)
    
    # Step 4: Ensure minimum width
    for slot in range(16):
        lower, upper = boundaries[slot]
        if upper - lower < 30:
            # Expand around ideal center
            if slot in ideal_ranges:
                center = (ideal_ranges[slot][0] + ideal_ranges[slot][1]) // 2
            else:
                center = (lower + upper) // 2
            lower = max(0, center - 15)
            upper = min(4095, center + 15)
        boundaries[slot] = (lower, upper)
    
    # Step 5: Fix ONLY the known overlapping pairs from ideal ranges
    # We already computed optimal boundaries for these in pair_boundaries
    half_gap = min_gap // 2
    
    for (a, b), boundary in pair_boundaries.items():
        if boundary is None:
            continue  # No overlap, natural gap
        
        # Slot a (higher values), Slot b (lower values)
        # Get ideal max for slot a, ideal min for slot b
        if a not in ideal_ranges or b not in ideal_ranges:
            continue
        
        a_max = ideal_ranges[a][1]  # ideal P99 for slot a
        b_min = ideal_ranges[b][0]  # ideal P1 for slot b
        
        # Apply boundary with gap
        # Slot a gets values > boundary: [boundary + half_gap, a_max]
        # Slot b gets values <= boundary: [b_min, boundary - half_gap]
        lower_a = max(0, boundary + half_gap)
        upper_b = min(4095, boundary - half_gap)
        
        # Ensure valid ranges
        if lower_a <= a_max:
            boundaries[a] = (lower_a, a_max)
        if upper_b >= b_min:
            boundaries[b] = (b_min, upper_b)
    
    return boundaries


def generate_sql(boundaries: dict, labels: dict) -> str:
    """Generate SQL UPDATE statements from boundaries."""
    lines = ["-- Optimized boundaries for maximum accuracy", ""]
    for slot in range(16):
        lower, upper = boundaries.get(slot, (0, 4095))
        label = labels.get(slot, f"SLOT_{slot}")
        lines.append(
            f"UPDATE ranges SET analog_min = {lower}, analog_max = {upper} "
            f"WHERE id = {slot + 1};  -- {label}"
        )
    return "\n".join(lines)


async def main(hours: int | None, output_dir: Path, min_gap: int) -> int:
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

        # Compute clean stats
        log.info("Computing clean statistics...")
        clean_stats = {}
        labels = {}
        for slot in range(16):
            r = ranges.get(slot)
            if r:
                labels[slot] = r.label
            clean_stats[slot] = compute_clean_stats(readings, slot)
            if clean_stats[slot]["clean_count"] > 0:
                s = clean_stats[slot]
                log.info(f"  Slot {slot:2d} ({labels.get(slot,'?'):8s}): "
                        f"clean={s['clean_count']}, P1={s['p1']}, P99={s['p99']}, "
                        f"artifacts={s['artifact_pct']}%")

        # Optimize boundaries
        log.info(f"Optimizing boundaries (min_gap={min_gap})...")
        boundaries = optimize_boundaries(readings, clean_stats, min_gap)

        # Evaluate
        overall, per_slot = evaluate_accuracy(readings, boundaries)
        
        # Save results
        results = []
        for slot in range(16):
            lower, upper = boundaries.get(slot, (0, 4095))
            s = clean_stats.get(slot, {})
            acc = per_slot.get(slot, {"accuracy": 0, "correct": 0, "total": 0})
            results.append({
                "slot": slot,
                "label": labels.get(slot, "UNKNOWN"),
                "optimal_min": lower,
                "optimal_max": upper,
                "optimal_width": upper - lower,
                "clean_p1": s.get("p1"),
                "clean_p99": s.get("p99"),
                "clean_median": s.get("median"),
                "accuracy_pct": acc["accuracy"],
                "correct": acc["correct"],
                "total": acc["total"],
                "clean_count": s.get("clean_count"),
                "artifact_pct": s.get("artifact_pct", 0),
            })
        
        df = pd.DataFrame(results)
        csv_path = output_dir / "optimized_boundaries.csv"
        df.to_csv(csv_path, index=False)
        log.info(f"Saved optimized boundaries to {csv_path}")

        # Validation
        val_rows = []
        for slot in range(16):
            lower, upper = boundaries.get(slot, (0, 4095))
            gap_prev = None
            gap_next = None
            if slot > 0:
                gap_prev = boundaries[slot - 1][1] - lower
            if slot < 15:
                gap_next = upper - boundaries[slot + 1][0]
            val_rows.append({
                "slot": slot,
                "label": labels.get(slot, "UNKNOWN"),
                "min": lower,
                "max": upper,
                "width": upper - lower,
                "gap_to_prev": gap_prev,
                "gap_to_next": gap_next,
                "min_gap_ok": (gap_prev is None or gap_prev >= min_gap) and (gap_next is None or gap_next >= min_gap),
            })
        val_df = pd.DataFrame(val_rows)
        val_path = output_dir / "boundary_validation.csv"
        val_df.to_csv(val_path, index=False)

        # SQL
        sql = generate_sql(boundaries, labels)
        sql_path = output_dir / "update_ranges.sql"
        sql_path.write_text(sql)
        log.info(f"Generated SQL: {sql_path}")

        # Print summary
        print(f"\n=== Optimized Boundaries (min_gap={min_gap}) ===")
        print(f"Overall accuracy: {overall:.2f}%")
        print()
        print(f"{'Slot':>4} {'Label':>8} {'Min':>6} {'Max':>6} {'Width':>6} {'Gap Prev':>8} {'Gap Next':>8} {'Acc%':>6}")
        print("-" * 70)
        for r in results:
            gap_prev = ""
            gap_next = ""
            if r["slot"] > 0:
                gap_prev = boundaries[r["slot"] - 1][1] - r["optimal_min"]
            if r["slot"] < 15:
                gap_next = r["optimal_max"] - boundaries[r["slot"] + 1][0]
            print(f"{r['slot']:4d} {r['label']:>8} {r['optimal_min']:6d} {r['optimal_max']:6d} "
                  f"{r['optimal_width']:6d} {str(gap_prev):>8} {str(gap_next):>8} {r['accuracy_pct']:6.2f}")
        
        print(f"\nResults saved to {output_dir}")
        print(f"SQL: {sql_path}")

        return 0

    except Exception as e:
        log.error(f"Optimization failed: {e}", exc_info=True)
        return 1
    finally:
        await close_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Optimize range boundaries for maximum accuracy")
    parser.add_argument("--hours", type=int, default=None, help="Analyze last N hours")
    parser.add_argument("--output-dir", type=Path, default=Path("result/optimized"),
                        help="Output directory")
    parser.add_argument("--min-gap", type=int, default=0, help="Minimum gap between ranges")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args()

    logging.getLogger().setLevel(args.log_level)
    sys.exit(asyncio.run(main(args.hours, args.output_dir, args.min_gap)))