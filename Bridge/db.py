"""Database abstraction layer with PostgreSQL implementation.

Designed for easy swap to other databases (SQLite, MySQL, TimescaleDB, etc.).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol
import asyncpg
import logging

from config import config
from models import Reading

log = logging.getLogger(__name__)


# --- Abstract Interface ---

class Database(Protocol):
    """Database interface. Implement for each backend."""

    async def connect(self) -> None: ...
    async def close(self) -> None: ...
    async def init_schema(self) -> None: ...
    async def insert_batch(self, readings: list[Reading]) -> int: ...
    async def health_check(self) -> bool: ...


# --- PostgreSQL Implementation ---

@dataclass
class PostgresDB:
    """PostgreSQL implementation using asyncpg."""
    dsn: str
    _pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        self._pool = await asyncpg.create_pool(
            self.dsn,
            min_size=1,
            max_size=5,
            command_timeout=10,
        )
        log.info("PostgreSQL pool created")

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()
            self._pool = None
            log.info("PostgreSQL pool closed")

    async def init_schema(self) -> None:
        if not self._pool:
            raise RuntimeError("Not connected")
        async with self._pool.acquire() as conn:
            # ranges table (reference data for Grafana)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS ranges (
                    id          SMALLINT PRIMARY KEY CHECK (id BETWEEN 1 AND 16),
                    id_label    VARCHAR(50) NOT NULL,
                    analog_min  INTEGER NOT NULL CHECK (analog_min BETWEEN 0 AND 4095),
                    analog_max  INTEGER NOT NULL CHECK (analog_max BETWEEN 0 AND 4095),
                    CHECK (analog_min <= analog_max)
                );
            """)

            # readings table (time-series data from ESP32)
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
        log.info("Schema initialized (readings table + indexes)")

    async def insert_batch(self, readings: list[Reading]) -> int:
        if not self._pool:
            raise RuntimeError("Not connected")
        if not readings:
            return 0

        rows = [
            (r.slot, r.analog_value, r.scan_us, r.device_ms)
            for r in readings
        ]
        async with self._pool.acquire() as conn:
            await conn.executemany(
                """
                INSERT INTO readings (slot, analog_value, scan_us, device_ms)
                VALUES ($1, $2, $3, $4)
                """,
                rows,
            )
        log.debug("Inserted %d readings", len(rows))
        return len(rows)

    async def health_check(self) -> bool:
        try:
            if not self._pool:
                return False
            async with self._pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False


# --- Factory for future database backends ---

class DatabaseFactory:
    """Create database instances. Extend for new backends."""

    @staticmethod
    def create(db_type: str, **kwargs) -> Database:
        if db_type == "postgresql":
            return PostgresDB(**kwargs)
        # Future: elif db_type == "sqlite": return SQLiteDB(**kwargs)
        # Future: elif db_type == "timescaledb": return TimescaleDB(**kwargs)
        raise ValueError(f"Unknown database type: {db_type}")


# --- Default instance (PostgreSQL from config) ---

_db_instance: PostgresDB | None = None


async def get_db() -> PostgresDB:
    """Get or create the default PostgreSQL database instance."""
    global _db_instance
    if _db_instance is None:
        _db_instance = PostgresDB(dsn=config.db.dsn)
    return _db_instance


async def init_db() -> PostgresDB:
    """Initialize database connection and schema."""
    db = await get_db()
    await db.connect()
    await db.init_schema()
    return db


async def close_db() -> None:
    """Close database connection."""
    global _db_instance
    if _db_instance:
        await _db_instance.close()
        _db_instance = None