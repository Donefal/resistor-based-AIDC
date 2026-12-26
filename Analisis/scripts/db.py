"""Database connection for analysis."""

import asyncpg
import logging
from pathlib import Path
from dotenv import load_dotenv

log = logging.getLogger(__name__)

# Load .env from Bridge directory
BRIDGE_ENV = Path(__file__).parent.parent / "Bridge" / ".env"
load_dotenv(BRIDGE_ENV)


class AnalysisDB:
    """PostgreSQL connection pool for analysis queries."""

    def __init__(self, dsn: str):
        self.dsn = dsn
        self._pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        self._pool = await asyncpg.create_pool(
            self.dsn,
            min_size=1,
            max_size=5,
            command_timeout=30,
        )
        log.info("PostgreSQL pool created for analysis")

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()
            self._pool = None
            log.info("PostgreSQL pool closed")

    @property
    def pool(self) -> asyncpg.Pool:
        if not self._pool:
            raise RuntimeError("Not connected. Call connect() first.")
        return self._pool


_db_instance: AnalysisDB | None = None


async def get_db() -> AnalysisDB:
    """Get or create the default database instance."""
    global _db_instance
    if _db_instance is None:
        import os
        dsn = os.getenv("DB_DSN")
        if not dsn:
            raise ValueError("DB_DSN not found in environment")
        _db_instance = AnalysisDB(dsn)
    return _db_instance


async def init_db() -> AnalysisDB:
    """Initialize database connection."""
    db = await get_db()
    await db.connect()
    return db


async def close_db() -> None:
    """Close database connection."""
    global _db_instance
    if _db_instance:
        await _db_instance.close()
        _db_instance = None