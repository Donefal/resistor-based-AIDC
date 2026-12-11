#!/usr/bin/env python3
"""
CLI script to import CSV data into the PostgreSQL `ranges` table.

Usage:
    python csv_import.py --csv data.csv
    python csv_import.py --csv data.csv --batch-size 500
    python csv_import.py --csv data.csv --dry-run
"""

import argparse
import asyncio
import csv
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import asyncpg
from dotenv import load_dotenv

# Load .env before importing config
load_dotenv()

_config = None

def get_config():
    """Lazily load config to allow dry-run without DB_DSN."""
    global _config
    if _config is None:
        from config import config as cfg
        _config = cfg
    return _config

log = logging.getLogger(__name__)


@dataclass
class CSVRange:
    """A single range entry from CSV."""
    id_label: str
    analog_min: int
    analog_max: int


def parse_csv(filepath: Path) -> list[CSVRange]:
    """Parse CSV file into list of range entries."""
    ranges = []
    required_columns = {"id_label", "analog_min", "analog_max"}

    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError("CSV file is empty or has no headers")

        # Normalize column names (strip whitespace, lowercase)
        fieldnames = [name.strip().lower() for name in reader.fieldnames]
        reader.fieldnames = fieldnames

        missing = required_columns - set(fieldnames)
        if missing:
            raise ValueError(f"CSV missing required columns: {missing}")

        for row_num, row in enumerate(reader, start=2):  # start=2 accounts for header
            try:
                range_entry = CSVRange(
                    id_label=row["id_label"].strip(),
                    analog_min=int(row["analog_min"]),
                    analog_max=int(row["analog_max"]),
                )
                ranges.append(range_entry)
            except (ValueError, KeyError) as e:
                log.warning("Skipping row %d: %s", row_num, e)

    return ranges


def validate_ranges(ranges: list[CSVRange]) -> list[CSVRange]:
    """Validate ranges against database constraints."""
    valid = []
    for r in ranges:
        if not r.id_label:
            log.warning("Empty id_label, skipping")
            continue
        if len(r.id_label) > 50:
            log.warning("id_label too long (max 50 chars): %s, skipping", r.id_label)
            continue
        if not 0 <= r.analog_min <= 4095:
            log.warning("Invalid analog_min %d (must be 0-4095), skipping", r.analog_min)
            continue
        if not 0 <= r.analog_max <= 4095:
            log.warning("Invalid analog_max %d (must be 0-4095), skipping", r.analog_max)
            continue
        if r.analog_min > r.analog_max:
            log.warning("analog_min (%d) > analog_max (%d), skipping", r.analog_min, r.analog_max)
            continue
        valid.append(r)
    return valid


async def insert_batch(pool: asyncpg.Pool, ranges: list[CSVRange]) -> int:
    """Insert a batch of ranges into the database."""
    if not ranges:
        return 0

    rows = [
        (r.id_label, r.analog_min, r.analog_max)
        for r in ranges
    ]

    async with pool.acquire() as conn:
        await conn.executemany(
            """
            INSERT INTO ranges (id_label, analog_min, analog_max)
            VALUES ($1, $2, $3)
            """,
            rows,
        )
    return len(rows)


async def import_csv(
    csv_path: Path,
    batch_size: int = 100,
    dry_run: bool = False,
) -> int:
    """Import CSV data into the database."""
    # Parse and validate
    log.info("Parsing CSV: %s", csv_path)
    ranges = parse_csv(csv_path)
    log.info("Parsed %d rows from CSV", len(ranges))

    ranges = validate_ranges(ranges)
    log.info("Valid rows after validation: %d", len(ranges))

    if dry_run:
        log.info("DRY RUN: Would insert %d rows", len(ranges))
        return len(ranges)

    if not ranges:
        log.warning("No valid rows to insert")
        return 0

    # Connect to database
    log.info("Connecting to database...")
    pool = await asyncpg.create_pool(
        get_config().db.dsn,
        min_size=1,
        max_size=5,
        command_timeout=30,
    )

    try:
        # Truncate table to rewrite entire content
        log.info("Truncating ranges table...")
        async with pool.acquire() as conn:
            await conn.execute("TRUNCATE TABLE ranges RESTART IDENTITY")
        log.info("Table truncated")

        total_inserted = 0
        for i in range(0, len(ranges), batch_size):
            batch = ranges[i : i + batch_size]
            inserted = await insert_batch(pool, batch)
            total_inserted += inserted
            log.info("Inserted batch %d/%d (%d rows)",
                     i // batch_size + 1,
                     (len(ranges) + batch_size - 1) // batch_size,
                     inserted)

        log.info("Successfully inserted %d rows total", total_inserted)
        return total_inserted
    finally:
        await pool.close()
        log.info("Database connection closed")


def setup_logging(level: str):
    """Configure logging."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main():
    parser = argparse.ArgumentParser(
        description="Import CSV data into the PostgreSQL `ranges` table",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--csv",
        "-c",
        type=Path,
        required=True,
        help="Path to CSV file to import",
    )
    parser.add_argument(
        "--batch-size",
        "-b",
        type=int,
        default=100,
        help="Number of rows per batch insert",
    )
    parser.add_argument(
        "--dry-run",
        "-n",
        action="store_true",
        help="Parse and validate only, do not insert into database",
    )
    parser.add_argument(
        "--log-level",
        "-l",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level",
    )

    args = parser.parse_args()

    setup_logging(args.log_level)

    if not args.csv.exists():
        log.error("CSV file not found: %s", args.csv)
        sys.exit(1)

    if not args.csv.is_file():
        log.error("Path is not a file: %s", args.csv)
        sys.exit(1)

    try:
        total = asyncio.run(import_csv(args.csv, args.batch_size, args.dry_run))
        if args.dry_run:
            log.info("Dry run complete. Valid rows: %d", total)
        else:
            log.info("Import complete. Rows inserted: %d", total)
    except Exception as e:
        log.exception("Import failed: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()