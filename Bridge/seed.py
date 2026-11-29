#!/usr/bin/env python3
"""Terminal application to seed/manage the database.

Usage:
    python seed.py ranges        # Seed ranges table (16 mock entries)
    python seed.py readings      # Seed readings table (mock time-series data)
    python seed.py all           # Seed both tables
    python seed.py show-ranges   # Display current ranges
    python seed.py clear         # Clear all data (keep schema)
"""

import asyncio
import sys
from datetime import datetime, timedelta
from typing import Optional

import asyncpg

from config import config
from db import PostgresDB, init_db, close_db


# --- Mock Data ---

MOCK_RANGES = [
    (1, "ID_1", 1800, 2200),
    (2, "ID_2", 2200, 2600),
    (3, "ID_3", 2600, 3000),
    (4, "ID_4", 3000, 3400),
    (5, "ID_5", 3400, 3800),
    (6, "ID_6", 3800, 4095),
    (7, "ID_7", 1500, 1900),
    (8, "ID_8", 1900, 2300),
    (9, "ID_9", 2300, 2700),
    (10, "ID_10", 2700, 3100),
    (11, "ID_11", 3100, 3500),
    (12, "ID_12", 3500, 3900),
    (13, "ID_13", 1000, 1400),
    (14, "ID_14", 1400, 1800),
    (15, "ID_15", 400, 800),
    (16, "EMPTY", 0, 300),
]


def generate_mock_readings(count: int = 1000, hours_back: int = 24) -> list[tuple]:
    """Generate mock readings for testing."""
    import random

    now = datetime.now()
    readings = []

    for i in range(count):
        # Random time within the window
        offset = random.randint(0, hours_back * 3600)
        ts = now - timedelta(seconds=offset)

        slot = random.randint(0, 15)
        # Base value per slot with some noise
        base_values = [
            2000, 2400, 2800, 3200, 3600, 3950,
            1700, 2100, 2500, 2900, 3300, 3700,
            1200, 1600, 600, 150
        ]
        base = base_values[slot]
        analog_value = max(0, min(4095, base + random.randint(-50, 50)))

        scan_us = random.randint(800, 1200)
        device_ms = int((ts.timestamp() * 1000)) % 1_000_000

        readings.append((slot, analog_value, scan_us, device_ms, ts))

    # Sort by time
    readings.sort(key=lambda x: x[4])
    return readings


# --- Database Operations ---

class DatabaseManager:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        self.pool = await asyncpg.create_pool(self.dsn, min_size=1, max_size=3)

    async def close(self):
        if self.pool:
            await self.pool.close()

    async def init_schema(self):
        """Create both tables if they don't exist."""
        async with self.pool.acquire() as conn:
            # ranges table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS ranges (
                    id          SMALLINT PRIMARY KEY CHECK (id BETWEEN 1 AND 16),
                    id_label    VARCHAR(50) NOT NULL,
                    analog_min  INTEGER NOT NULL CHECK (analog_min BETWEEN 0 AND 4095),
                    analog_max  INTEGER NOT NULL CHECK (analog_max BETWEEN 0 AND 4095),
                    CHECK (analog_min <= analog_max)
                );
            """)

            # readings table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS readings (
                    id              BIGSERIAL PRIMARY KEY,
                    time            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    slot            SMALLINT NOT NULL CHECK (slot BETWEEN 0 AND 15),
                    analog_value    INTEGER NOT NULL CHECK (analog_value BETWEEN 0 AND 4095),
                    scan_us         INTEGER NOT NULL,
                    device_ms       BIGINT NOT NULL
                );
            """)

            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_readings_time ON readings(time);
                CREATE INDEX IF NOT EXISTS idx_readings_slot ON readings(slot);
            """)

    async def seed_ranges(self, force: bool = False):
        """Seed ranges table with 16 mock entries. Replaces all existing."""
        async with self.pool.acquire() as conn:
            # Check existing
            existing = await conn.fetchval("SELECT COUNT(*) FROM ranges")
            if existing and not force:
                print(f"Ranges table has {existing} entries. Use --force to overwrite.")
                return

            # Delete all and insert fresh
            await conn.execute("DELETE FROM ranges")

            for id_, label, min_, max_ in MOCK_RANGES:
                await conn.execute(
                    "INSERT INTO ranges (id, id_label, analog_min, analog_max) VALUES ($1, $2, $3, $4)",
                    id_, label, min_, max_
                )

            print(f"Seeded ranges table with {len(MOCK_RANGES)} entries")

    async def seed_readings(self, count: int = 1000, hours_back: int = 24):
        """Seed readings table with mock time-series data."""
        readings = generate_mock_readings(count, hours_back)

        async with self.pool.acquire() as conn:
            # Use COPY for bulk insert (much faster)
            await conn.copy_records_to_table(
                "readings",
                records=readings,
                columns=["slot", "analog_value", "scan_us", "device_ms", "time"]
            )

        print(f"Seeded readings table with {len(readings)} entries over last {hours_back}h")

    async def show_ranges(self):
        """Display current ranges table."""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("SELECT id, id_label, analog_min, analog_max FROM ranges ORDER BY id")
            if not rows:
                print("Ranges table is empty")
                return

            print(f"\n{'ID':>3}  {'Label':<10}  {'Min':>6}  {'Max':>6}  {'Span':>6}")
            print("-" * 40)
            for r in rows:
                span = r["analog_max"] - r["analog_min"]
                print(f"{r['id']:>3}  {r['id_label']:<10}  {r['analog_min']:>6}  {r['analog_max']:>6}  {span:>6}")

    async def clear_all(self):
        """Clear all data from both tables (keep schema)."""
        async with self.pool.acquire() as conn:
            await conn.execute("DELETE FROM readings")
            await conn.execute("DELETE FROM ranges")
        print("Cleared all data from readings and ranges tables")


# --- CLI ---

async def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1].lower()
    force = "--force" in sys.argv

    mgr = DatabaseManager(config.db.dsn)
    await mgr.connect()
    await mgr.init_schema()

    try:
        if command == "ranges":
            await mgr.seed_ranges(force=force)
        elif command == "readings":
            count = 1000
            hours = 24
            if "--count" in sys.argv:
                idx = sys.argv.index("--count")
                count = int(sys.argv[idx + 1])
            if "--hours" in sys.argv:
                idx = sys.argv.index("--hours")
                hours = int(sys.argv[idx + 1])
            await mgr.seed_readings(count, hours)
        elif command == "all":
            await mgr.seed_ranges(force=force)
            await mgr.seed_readings()
        elif command == "show-ranges":
            await mgr.show_ranges()
        elif command == "clear":
            if "--yes" in sys.argv or input("Delete ALL data? (y/N): ").lower() == "y":
                await mgr.clear_all()
            else:
                print("Cancelled")
        else:
            print(f"Unknown command: {command}")
            print(__doc__)
    finally:
        await mgr.close()


if __name__ == "__main__":
    asyncio.run(main())