"""MQTT to Database Bridge.

Subscribes to aidc/scan, batches readings, inserts into PostgreSQL.
"""

import asyncio
import logging
import signal
import sys

from config import config
from db import init_db, close_db, get_db
from mqtt_client import MQTTBridge
from models import Reading

# --- Logging setup ---

logging.basicConfig(
    level=config.log_level,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("bridge")


# --- Batch Processor ---

class BatchProcessor:
    """Accumulate readings and flush periodically."""

    def __init__(self, batch_size: int, timeout_ms: int):
        self.batch_size = batch_size
        self.timeout_ms = timeout_ms
        self._buffer: list[Reading] = []
        self._lock = asyncio.Lock()
        self._flush_task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    async def start(self) -> None:
        self._flush_task = asyncio.create_task(self._flush_loop())

    async def stop(self) -> None:
        self._stop.set()
        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
        await self._flush()  # Final flush

    async def add(self, readings: list[Reading]) -> None:
        """Add readings to buffer."""
        async with self._lock:
            self._buffer.extend(readings)
            if len(self._buffer) >= self.batch_size:
                await self._flush()

    async def _flush_loop(self) -> None:
        """Periodic flush."""
        while not self._stop.is_set():
            try:
                await asyncio.sleep(self.timeout_ms / 1000)
                await self._flush()
            except asyncio.CancelledError:
                break
            except Exception as e:
                log.error("Flush loop error: %s", e)

    async def _flush(self) -> None:
        """Flush buffer to database."""
        async with self._lock:
            if not self._buffer:
                return
            batch = self._buffer
            self._buffer = []

        try:
            db = await get_db()
            count = await db.insert_batch(batch)
            log.info("Flushed %d readings to database", count)
        except Exception as e:
            log.error("Database insert failed: %s", e)
            # Re-buffer on failure (simple retry)
            async with self._lock:
                self._buffer = batch + self._buffer


# --- Main Application ---

class BridgeApp:
    def __init__(self):
        self._processor = BatchProcessor(config.batch.size, config.batch.timeout_ms)
        self._mqtt = MQTTBridge(self._processor.add)
        self._shutdown = asyncio.Event()

    async def run(self) -> None:
        # Setup signal handlers
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, self._shutdown.set)

        log.info("Starting bridge...")
        log.info("MQTT: %s:%s/%s", config.mqtt.host, config.mqtt.port, config.mqtt.topic)
        log.info("Batch: size=%d, timeout=%dms", config.batch.size, config.batch.timeout_ms)

        # Initialize database
        await init_db()

        # Start components
        await self._processor.start()
        await self._mqtt.start()

        log.info("Bridge running. Press Ctrl+C to stop.")

        # Wait for shutdown signal
        await self._shutdown.wait()

        log.info("Shutting down...")
        await self._mqtt.stop()
        await self._processor.stop()
        await close_db()
        log.info("Stopped")


async def main() -> None:
    app = BridgeApp()
    await app.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass