"""Configuration loader with validation."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class MQTTConfig:
    host: str
    port: int
    topic: str
    client_id: str
    username: str | None
    password: str | None
    qos: int


@dataclass(frozen=True)
class DBConfig:
    dsn: str


@dataclass(frozen=True)
class BatchConfig:
    size: int
    timeout_ms: int


@dataclass(frozen=True)
class Config:
    mqtt: MQTTConfig
    db: DBConfig
    batch: BatchConfig
    log_level: str


def load_config() -> Config:
    """Load and validate configuration from environment."""
    # MQTT
    mqtt_host = os.getenv("MQTT_HOST", "broker.emqx.io")
    mqtt_port = int(os.getenv("MQTT_PORT", "1883"))
    mqtt_topic = os.getenv("MQTT_TOPIC", "aidc/scan")
    mqtt_client_id = os.getenv("MQTT_CLIENT_ID", "bridge-01")
    mqtt_username = os.getenv("MQTT_USERNAME") or None
    mqtt_password = os.getenv("MQTT_PASSWORD") or None
    mqtt_qos = int(os.getenv("MQTT_QOS", "0"))

    # Database
    db_dsn = os.getenv("DB_DSN")
    if not db_dsn:
        raise ValueError("DB_DSN is required (e.g., postgresql://user:pass@host:5432/db)")

    # Batch
    batch_size = int(os.getenv("BATCH_SIZE", "100"))
    batch_timeout_ms = int(os.getenv("BATCH_TIMEOUT_MS", "500"))

    # Logging
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()

    return Config(
        mqtt=MQTTConfig(
            host=mqtt_host,
            port=mqtt_port,
            topic=mqtt_topic,
            client_id=mqtt_client_id,
            username=mqtt_username,
            password=mqtt_password,
            qos=mqtt_qos,
        ),
        db=DBConfig(dsn=db_dsn),
        batch=BatchConfig(size=batch_size, timeout_ms=batch_timeout_ms),
        log_level=log_level,
    )


config = load_config()