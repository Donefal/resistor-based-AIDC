"""Core statistics analysis logic."""

import asyncpg
import pandas as pd
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import logging

log = logging.getLogger(__name__)


@dataclass
class RangeInfo:
    """Expected range for a slot."""
    slot: int
    label: str
    analog_min: int
    analog_max: int


@dataclass
class SlotAccuracy:
    """Accuracy result for a single slot."""
    slot: int
    label: str
    total_readings: int
    correct_readings: int
    accuracy_pct: float


@dataclass
class OverallAccuracy:
    """Overall accuracy across all slots."""
    total_readings: int
    correct_readings: int
    overall_accuracy_pct: float


@dataclass
class AnalysisResult:
    """Complete analysis result."""
    per_slot: list[SlotAccuracy]
    overall: OverallAccuracy


async def load_ranges(pool: asyncpg.Pool) -> dict[int, RangeInfo]:
    """Load expected ranges from the ranges table."""
    rows = await pool.fetch("""
        SELECT id, id_label, analog_min, analog_max
        FROM ranges
        ORDER BY id
    """)

    ranges = {}
    for row in rows:
        slot = row["id"] - 1  # id 1->slot 0, id 2->slot 1, etc.
        ranges[slot] = RangeInfo(
            slot=slot,
            label=row["id_label"],
            analog_min=row["analog_min"],
            analog_max=row["analog_max"],
        )

    log.info(f"Loaded {len(ranges)} ranges from database")
    return ranges


async def load_readings(
    pool: asyncpg.Pool,
    time_window_hours: Optional[int] = None
) -> pd.DataFrame:
    """Load readings from the database, optionally filtered by time window."""
    if time_window_hours:
        query = """
            SELECT slot, analog_value, time
            FROM readings
            WHERE time >= NOW() - INTERVAL '%s hours'
            ORDER BY time
        """ % time_window_hours
    else:
        query = """
            SELECT slot, analog_value, time
            FROM readings
            ORDER BY time
        """

    rows = await pool.fetch(query)
    df = pd.DataFrame(rows, columns=["slot", "analog_value", "time"])
    log.info(f"Loaded {len(df)} readings from database")
    return df


def calculate_accuracy(
    ranges: dict[int, RangeInfo],
    readings: pd.DataFrame,
    min_samples: int = 1
) -> AnalysisResult:
    """Calculate per-slot and overall accuracy."""
    per_slot_results = []

    for slot in range(16):
        if slot not in ranges:
            log.warning(f"No range defined for slot {slot}, skipping")
            continue

        range_info = ranges[slot]
        slot_readings = readings[readings["slot"] == slot]
        total = len(slot_readings)

        if total < min_samples:
            log.warning(f"Slot {slot} ({range_info.label}) has only {total} readings (< {min_samples}), skipping")
            continue

        # Count correct readings (within expected range)
        correct_mask = (slot_readings["analog_value"] >= range_info.analog_min) & \
                       (slot_readings["analog_value"] <= range_info.analog_max)
        correct = int(correct_mask.sum())

        accuracy = (correct / total * 100) if total > 0 else 0.0

        per_slot_results.append(SlotAccuracy(
            slot=slot,
            label=range_info.label,
            total_readings=total,
            correct_readings=correct,
            accuracy_pct=round(accuracy, 2)
        ))

    # Overall statistics
    total_readings = sum(r.total_readings for r in per_slot_results)
    correct_readings = sum(r.correct_readings for r in per_slot_results)
    overall_accuracy = (correct_readings / total_readings * 100) if total_readings > 0 else 0.0

    overall = OverallAccuracy(
        total_readings=total_readings,
        correct_readings=correct_readings,
        overall_accuracy_pct=round(overall_accuracy, 2)
    )

    log.info(f"Overall accuracy: {overall.overall_accuracy_pct:.2f}% ({correct_readings}/{total_readings})")

    return AnalysisResult(per_slot=per_slot_results, overall=overall)


def export_csv(result: AnalysisResult, output_dir: Path) -> None:
    """Export results to CSV files."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Per-slot CSV
    per_slot_df = pd.DataFrame([
        {
            "slot": r.slot,
            "label": r.label,
            "total_readings": r.total_readings,
            "correct_readings": r.correct_readings,
            "accuracy_pct": r.accuracy_pct,
        }
        for r in result.per_slot
    ])
    per_slot_path = output_dir / "accuracy_per_slot.csv"
    per_slot_df.to_csv(per_slot_path, index=False)
    log.info(f"Exported per-slot accuracy to {per_slot_path}")

    # Overall CSV
    overall_df = pd.DataFrame([
        {"metric": "total_readings", "value": result.overall.total_readings},
        {"metric": "correct_readings", "value": result.overall.correct_readings},
        {"metric": "overall_accuracy_pct", "value": result.overall.overall_accuracy_pct},
    ])
    overall_path = output_dir / "accuracy_overall.csv"
    overall_df.to_csv(overall_path, index=False)
    log.info(f"Exported overall accuracy to {overall_path}")