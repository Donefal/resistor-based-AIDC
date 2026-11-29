"""Data models for MQTT payload and database rows."""

from pydantic import BaseModel, Field, field_validator
from typing import Annotated


class ScanPayload(BaseModel):
    """Incoming MQTT message from ESP32."""
    ms: int = Field(..., description="ESP32 millis() at scan start")
    scan_us: int = Field(..., description="Scan duration in microseconds")
    raw: Annotated[list[int], Field(min_length=16, max_length=16)]

    @field_validator("raw")
    @classmethod
    def validate_raw_values(cls, v: list[int]) -> list[int]:
        for i, val in enumerate(v):
            if not 0 <= val <= 4095:
                raise ValueError(f"raw[{i}]={val} out of range 0-4095")
        return v


class Reading(BaseModel):
    """Single database row (one channel from one scan)."""
    slot: int = Field(..., ge=0, le=15)
    analog_value: int = Field(..., ge=0, le=4095)
    scan_us: int
    device_ms: int


def payload_to_readings(payload: ScanPayload) -> list[Reading]:
    """Transform one ScanPayload into 16 Reading rows."""
    return [
        Reading(
            slot=i,
            analog_value=payload.raw[i],
            scan_us=payload.scan_us,
            device_ms=payload.ms,
        )
        for i in range(16)
    ]