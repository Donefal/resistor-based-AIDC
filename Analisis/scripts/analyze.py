#!/usr/bin/env python3
"""Main entry point for reading accuracy analysis."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from db import init_db, close_db
from statistics import (
    load_ranges,
    load_readings,
    calculate_accuracy,
    export_csv,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
log = logging.getLogger(__name__)


async def main(
    hours: int | None,
    output_dir: Path,
    min_samples: int
) -> int:
    """Run the analysis pipeline."""
    try:
        # Initialize database
        db = await init_db()
        pool = db.pool

        # Load ranges and readings
        log.info("Loading ranges...")
        ranges = await load_ranges(pool)

        log.info(f"Loading readings (time window: {hours}h)...")
        readings = await load_readings(pool, time_window_hours=hours)

        if readings.empty:
            log.warning("No readings found in database")
            return 1

        # Calculate accuracy
        log.info("Calculating accuracy...")
        result = calculate_accuracy(ranges, readings, min_samples=min_samples)

        # Export to CSV
        log.info(f"Exporting results to {output_dir}...")
        export_csv(result, output_dir)

        # Print summary
        print(f"\n=== Analysis Complete ===")
        print(f"Time window: {'All data' if hours is None else f'Last {hours} hours'}")
        print(f"Slots analyzed: {len(result.per_slot)}")
        print(f"Total readings: {result.overall.total_readings}")
        print(f"Overall accuracy: {result.overall.overall_accuracy_pct:.2f}%")
        print(f"\nPer-slot breakdown:")
        for r in result.per_slot:
            print(f"  Slot {r.slot:2d} ({r.label:8s}): {r.accuracy_pct:6.2f}% ({r.correct_readings}/{r.total_readings})")
        print(f"\nResults saved to:")
        print(f"  {output_dir / 'accuracy_per_slot.csv'}")
        print(f"  {output_dir / 'accuracy_overall.csv'}")

        return 0

    except Exception as e:
        log.error(f"Analysis failed: {e}", exc_info=True)
        return 1
    finally:
        await close_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze reading accuracy from database")
    parser.add_argument(
        "--hours",
        type=int,
        default=None,
        help="Analyze last N hours (default: all data)"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Output directory for CSV files (default: current directory)"
    )
    parser.add_argument(
        "--min-samples",
        type=int,
        default=1,
        help="Minimum readings per slot to include (default: 1)"
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)"
    )

    args = parser.parse_args()

    # Set log level
    logging.getLogger().setLevel(args.log_level)

    sys.exit(asyncio.run(main(args.hours, args.output_dir, args.min_samples)))