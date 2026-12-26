#!/usr/bin/env python3
"""Temperature-based accuracy analysis for scan_data1.csv."""

import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
log = logging.getLogger(__name__)

# Calibrated ranges from Analyze 2 optimization
CALIBRATED_RANGES = {
    0:  (3434, 3526, "ONE"),       # slot -> (min, max, label)
    1:  (3223, 3319, "TWO"),
    2:  (3049, 3144, "THREE"),
    3:  (2844, 2927, "FOUR"),
    4:  (2691, 2844, "FIVE"),
    5:  (2431, 2513, "SIX"),
    6:  (2161, 2242, "SEVEN"),
    7:  (1955, 2029, "EIGHT"),
    8:  (1667, 1732, "NINE"),
    9:  (1424, 1483, "TEN"),
    10: (1188, 1238, "ELEVEN"),
    11: (957,  1007, "TWELVE"),
    12: (750,  824,  "THIRTEEN"),
    13: (601,  623,  "FOURTEEN"),
    14: (566,  601,  "FIFTEEN"),
    15: (327,  366,  "SIXTEEN"),
}

# Slot number -> Val column name
SLOT_COLUMNS = {i: f"Val{i+1}" for i in range(16)}


def load_data(csv_path: Path) -> pd.DataFrame:
    """Load and validate scan data CSV."""
    df = pd.read_csv(csv_path)
    log.info(f"Loaded {len(df)} rows from {csv_path}")
    log.info(f"Temperature range: {df['Temp'].min():.2f} - {df['Temp'].max():.2f}°C")
    log.info(f"Unique temperatures: {df['Temp'].nunique()}")
    return df


def temperature_bins(df: pd.DataFrame, bin_size: float = 1.0) -> pd.DataFrame:
    """Bin temperature readings into groups of bin_size degrees."""
    df = df.copy()
    df["temp_bin"] = (df["Temp"] // bin_size) * bin_size
    df["temp_bin_label"] = df["temp_bin"].apply(
        lambda x: f"{x:.1f}–{x+bin_size-0.01:.1f}°C"
    )
    return df


def calculate_accuracy_per_slot(df: pd.DataFrame) -> dict:
    """Calculate per-slot accuracy for a dataframe subset."""
    results = {}
    for slot in range(16):
        col = SLOT_COLUMNS[slot]
        values = df[col].values
        rmin, rmax, label = CALIBRATED_RANGES[slot]
        
        correct = int(np.sum((values >= rmin) & (values <= rmax)))
        total = len(values)
        accuracy = correct / total * 100 if total > 0 else 0.0
        
        results[slot] = {
            "label": label,
            "min": int(values.min()),
            "max": int(values.max()),
            "mean": round(values.mean(), 2),
            "median": round(np.median(values), 2),
            "std": round(values.std(), 2),
            "p1": round(np.percentile(values, 1), 2),
            "p99": round(np.percentile(values, 99), 2),
            "range_min": rmin,
            "range_max": rmax,
            "correct": correct,
            "total": total,
            "accuracy_pct": round(accuracy, 2),
        }
    return results


def analyze_by_temperature(df: pd.DataFrame, bin_size: float = 1.0) -> pd.DataFrame:
    """Analyze accuracy grouped by temperature bins."""
    df = temperature_bins(df, bin_size)
    
    rows = []
    for temp_bin, group in df.groupby("temp_bin"):
        slot_results = calculate_accuracy_per_slot(group)
        
        total_correct = sum(r["correct"] for r in slot_results.values())
        total_readings = sum(r["total"] for r in slot_results.values())
        overall_acc = total_correct / total_readings * 100 if total_readings > 0 else 0
        
        row = {
            "temp_bin": temp_bin,
            "temp_label": group["temp_bin_label"].iloc[0],
            "temp_min": group["Temp"].min(),
            "temp_max": group["Temp"].max(),
            "sample_count": len(group),
            "overall_accuracy_pct": round(overall_acc, 2),
            "total_correct": total_correct,
            "total_readings": total_readings,
        }
        
        # Add per-slot accuracy
        for slot in range(16):
            row[f"slot_{slot}_acc"] = slot_results[slot]["accuracy_pct"]
            row[f"slot_{slot}_mean"] = slot_results[slot]["mean"]
        
        rows.append(row)
    
    result_df = pd.DataFrame(rows).sort_values("temp_bin")
    return result_df


def analyze_drift(df: pd.DataFrame) -> pd.DataFrame:
    """Analyze reading drift per slot across temperature."""
    rows = []
    for slot in range(16):
        col = SLOT_COLUMNS[slot]
        values = df[col].values
        temps = df["Temp"].values
        
        # Sort by temperature
        order = np.argsort(temps)
        sorted_temps = temps[order]
        sorted_values = values[order]
        
        # Split into low/high temp halves
        mid = len(sorted_temps) // 2
        low_temps = sorted_temps[:mid]
        high_temps = sorted_temps[mid:]
        low_values = sorted_values[:mid]
        high_values = sorted_values[mid:]
        
        drift = high_values.mean() - low_values.mean()
        drift_pct = drift / low_values.mean() * 100 if low_values.mean() != 0 else 0
        
        rows.append({
            "slot": slot,
            "label": CALIBRATED_RANGES[slot][2],
            "low_temp_mean": round(low_temps.mean(), 2),
            "high_temp_mean": round(high_temps.mean(), 2),
            "low_value_mean": round(low_values.mean(), 2),
            "high_value_mean": round(high_values.mean(), 2),
            "drift_adc": round(drift, 2),
            "drift_pct": round(drift_pct, 2),
            "temp_range": round(temps.max() - temps.min(), 2),
        })
    
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Analyze temperature-based accuracy")
    parser.add_argument("--input", type=Path, default=Path("scan_data1.csv"),
                        help="Input CSV file")
    parser.add_argument("--output-dir", type=Path, default=Path("Analyze 3"),
                        help="Output directory")
    parser.add_argument("--bin-size", type=float, default=2.0,
                        help="Temperature bin size in degrees Celsius")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "temperature").mkdir(exist_ok=True)
    (output_dir / "drift").mkdir(exist_ok=True)
    (output_dir / "summary").mkdir(exist_ok=True)

    # Load data
    df = load_data(args.input)

    # Analyze by temperature bins
    log.info(f"Analyzing by temperature bins ({args.bin_size}°C)...")
    temp_df = analyze_by_temperature(df, args.bin_size)
    temp_path = output_dir / "temperature" / "accuracy_by_temperature.csv"
    temp_df.to_csv(temp_path, index=False)
    log.info(f"Saved temperature analysis to {temp_path}")

    # Drift analysis
    log.info("Analyzing reading drift across temperature...")
    drift_df = analyze_drift(df)
    drift_path = output_dir / "drift" / "reading_drift.csv"
    drift_df.to_csv(drift_path, index=False)
    log.info(f"Saved drift analysis to {drift_path}")

    # Per-slot summary across all temperatures
    log.info("Computing overall per-slot summary...")
    all_slots = calculate_accuracy_per_slot(df)
    summary_rows = []
    for slot in range(16):
        r = all_slots[slot]
        summary_rows.append({
            "slot": slot,
            "label": r["label"],
            "range_min": r["range_min"],
            "range_max": r["range_max"],
            "correct": r["correct"],
            "total": r["total"],
            "accuracy_pct": r["accuracy_pct"],
            "min": r["min"],
            "max": r["max"],
            "mean": r["mean"],
            "median": r["median"],
            "std": r["std"],
            "p1": r["p1"],
            "p99": r["p99"],
        })
    summary_df = pd.DataFrame(summary_rows)
    summary_path = output_dir / "summary" / "per_slot_summary.csv"
    summary_df.to_csv(summary_path, index=False)

    # Overall stats
    total_correct = sum(r["correct"] for r in all_slots.values())
    total_readings = sum(r["total"] for r in all_slots.values())
    overall_acc = total_correct / total_readings * 100

    # Temperature range summary
    temp_summary = temp_df[["temp_label", "temp_min", "temp_max", "sample_count", "overall_accuracy_pct"]].copy()
    temp_summary.columns = ["temperature_range", "min_temp", "max_temp", "samples", "accuracy_pct"]
    temp_summary_path = output_dir / "summary" / "temperature_summary.csv"
    temp_summary.to_csv(temp_summary_path, index=False)

    # Print summary
    print(f"\n{'='*60}")
    print(f"TEMPERATURE ACCURACY ANALYSIS — Analyze 3")
    print(f"{'='*60}")
    print(f"Input: {args.input}")
    print(f"Total samples: {len(df)}")
    print(f"Temperature range: {df['Temp'].min():.2f}°C - {df['Temp'].max():.2f}°C")
    print(f"Overall accuracy: {overall_acc:.2f}% ({total_correct}/{total_readings})")
    print()
    print("Per-slot accuracy:")
    print(f"{'Slot':>4} {'Label':>8} {'Range':>13} {'Min':>6} {'Max':>6} {'Mean':>7} {'Acc%':>6}")
    print("-" * 60)
    for r in summary_rows:
        print(f"{r['slot']:4d} {r['label']:>8} {r['range_min']}-{r['range_max']:>5} "
              f"{r['min']:6d} {r['max']:6d} {r['mean']:7.1f} {r['accuracy_pct']:6.2f}")
    print()
    print("Temperature extremes:")
    print(f"  Lowest temp:  {temp_df.iloc[0]['temp_label']} — {temp_df.iloc[0]['overall_accuracy_pct']:.2f}%")
    print(f"  Highest temp: {temp_df.iloc[-1]['temp_label']} — {temp_df.iloc[-1]['overall_accuracy_pct']:.2f}%")
    print()
    print("Drift summary:")
    print(f"{'Slot':>4} {'Label':>8} {'Drift ADC':>10} {'Drift %':>9} {'Temp Range':>10}")
    print("-" * 50)
    for _, r in drift_df.iterrows():
        print(f"{r['slot']:4d} {r['label']:>8} {r['drift_adc']:10.2f} {r['drift_pct']:8.2f}% {r['temp_range']:9.2f}°C")
    print()
    print(f"Results saved to: {output_dir}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()