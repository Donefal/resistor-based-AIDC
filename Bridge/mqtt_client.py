"""MQTT client with auto-reconnect and message handling."""

import asyncio
import json
import logging
from typing import Callable, Awaitable

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

from config import config
from models import ScanPayload, payload_to_readings

log = logging.getLogger(__name__)

MessageHandler = Callable[[list], Awaitable[None]]


class MQTTBridge:
    """MQTT subscriber with automatic reconnection."""

    def __init__(self, handler: MessageHandler):
        self._handler = handler
        self._client: mqtt.Client | None = None
        self._connected = asyncio.Event()
        self._stop = asyncio.Event()
        self._reconnect_task: asyncio.Task | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    async def start(self) -> None:
        """Start MQTT client and connect."""
        self._loop = asyncio.get_running_loop()
        self._client = mqtt.Client(
            client_id=config.mqtt.client_id,
            callback_api_version=CallbackAPIVersion.VERSION2,
            clean_session=True,
        )
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

        if config.mqtt.username:
            self._client.username_pw_set(config.mqtt.username, config.mqtt.password)

        await self._connect_with_retry()
        self._reconnect_task = asyncio.create_task(self._reconnect_loop())

    async def stop(self) -> None:
        """Stop MQTT client."""
        self._stop.set()
        if self._reconnect_task:
            self._reconnect_task.cancel()
            try:
                await self._reconnect_task
            except asyncio.CancelledError:
                pass
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()

    async def _connect_with_retry(self) -> None:
        """Connect with exponential backoff."""
        delay = 1
        max_delay = 30
        while not self._stop.is_set():
            try:
                log.info("Connecting to MQTT %s:%d...", config.mqtt.host, config.mqtt.port)
                self._client.connect_async(config.mqtt.host, config.mqtt.port)
                self._client.loop_start()
                # Wait for connection
                await asyncio.wait_for(self._connected.wait(), timeout=10)
                log.info("MQTT connected")
                self._client.subscribe(config.mqtt.topic, qos=config.mqtt.qos)
                log.info("Subscribed to %s (QoS %d)", config.mqtt.topic, config.mqtt.qos)
                return
            except asyncio.TimeoutError:
                log.warning("MQTT connection timeout, retrying in %ds", delay)
            except Exception as e:
                log.warning("MQTT connection failed: %s, retrying in %ds", e, delay)

            await asyncio.sleep(delay)
            delay = min(delay * 2, max_delay)

    async def _reconnect_loop(self) -> None:
        """Monitor connection and reconnect if needed."""
        while not self._stop.is_set():
            await asyncio.sleep(5)
            if self._client and not self._client.is_connected():
                log.warning("MQTT disconnected, reconnecting...")
                self._connected.clear()
                await self._connect_with_retry()

    # --- Callbacks ---

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            self._connected.set()
        else:
            log.error("MQTT connect failed: %s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self._connected.clear()
        if reason_code != 0:
            log.warning("MQTT unexpected disconnect: %s", reason_code)

    def _on_message(self, client, userdata, msg):
        """Handle incoming MQTT message."""
        try:
            payload = json.loads(msg.payload.decode())
            scan = ScanPayload.model_validate(payload)
            readings = payload_to_readings(scan)
            # Schedule handler on main event loop (thread-safe)
            if self._loop and self._loop.is_running():
                self._loop.call_soon_threadsafe(
                    asyncio.create_task, self._handler(readings)
                )
            else:
                log.warning("No running event loop to schedule message handler")
        except json.JSONDecodeError as e:
            log.warning("Invalid JSON on %s: %s", msg.topic, e)
        except Exception as e:
            log.warning("Failed to process message on %s: %s", msg.topic, e)