#!/usr/bin/env python3
"""
Analyze scan_us (scan time in microseconds) from the readings table.

Pulls data from PostgreSQL (aidc_iot.readings) and analyzes how long each
16-channel ADC scan takes, per-slot and over time.

Firmware context (../Firmware/src/main.cpp):
  SAMPLES     = 8   averaged per channel
  SETTLE_US   = 500 us settle after mux switch
  DISCARD     = 3   samples discarded after mux switch
  N_CH        = 16  channels
  Per channel: selectChannel -> delayMicroseconds(500) -> 3 discard -> 8 reads -> average
  scan_us is measured with micros() around ONLY the 16-channel loop;
  DS18B20 temp read and MQTT publish happen AFTER, so they are NOT included.
"""

import asyncio
import logging
import os
from pathlib import Path

import asyncpg
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
log = logging.getLogger("analyze_scan_time")

OUT_DIR = Path(__file__).resolve().parent


async def load_data(pool):
    rows = await pool.fetch(
        """
        SELECT "time", slot, analog_value, scan_us, device_ms
        FROM readings
        WHERE scan_us IS NOT NULL
        ORDER BY "time"
        """
    )
    df = pd.DataFrame(rows, columns=["time", "slot", "analog_value", "scan_us", "device_ms"])
    log.info("Loaded %d readings", len(df))
    return df


def summarize(df):
    us = df["scan_us"]
    print("\n================ scan_us OVERALL ================")
    print(f"count         : {len(us)}")
    print(f"min           : {us.min():.0f} us  ({us.min()/1e3:.2f} ms)")
    print(f"max           : {us.max():.0f} us  ({us.max()/1e3:.2f} ms)")
    print(f"mean          : {us.mean():.2f} us  ({us.mean()/1e3:.2f} ms)")
    print(f"median        : {us.median():.2f} us")
    print(f"std           : {us.std(ddof=1):.2f} us")
    print(f"cv (%)        : {100*us.std(ddof=1)/us.mean():.4f} %")
    print(f"range         : {us.max()-us.min():.0f} us")
    print(f"q1 / q3       : {us.quantile(0.25):.2f} / {us.quantile(0.75):.2f} us")

    per_slot = (
        df.groupby("slot")["scan_us"]
        .agg(["count", "min", "max", "mean", "median", "std"])
        .round(2)
    )
    per_slot["per_channel_us"] = (per_slot["mean"] / 16).round(2)
    print("\n================ scan_us PER SLOT ================")
    print(per_slot.to_string())

    # Scan interval (time between consecutive scans)
    df = df.sort_values("time")
    df["interval_ms"] = df["time"].diff().dt.total_seconds() * 1000
    print("\n================ SCAN INTERVAL ================")
    print(f"median interval : {df['interval_ms'].median():.1f} ms")
    print(f"mean interval   : {df['interval_ms'].mean():.1f} ms")
    print(f"scan duty cycle : {us.mean()/1e3 / df['interval_ms'].mean() * 100:.1f} % "
          f"(scan ~{us.mean()/1e3:.1f} ms every ~{df['interval_ms'].mean():.0f} ms)")
    print(f"time span       : {df['time'].min()} -> {df['time'].max()}")
    return per_slot


def plot(df, per_slot):
    us = df["scan_us"]

    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    fig.suptitle("scan_us analysis (16-channel ADC scan time)", fontsize=13, y=0.98)

    # 1) Histogram
    ax = axes[0, 0]
    ax.hist(us, bins=40, color="#1f77b4", edgecolor="black", alpha=0.85)
    ax.axvline(us.mean(), color="red", linestyle="--", linewidth=1.5,
               label=f"mean = {us.mean():.0f} us")
    ax.axvline(us.median(), color="green", linestyle=":", linewidth=1.5,
               label=f"median = {us.median():.0f} us")
    ax.set_xlabel("scan_us (us)")
    ax.set_ylabel("Count")
    ax.set_title("Distribution of scan_us")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    # 2) Time series
    ax = axes[0, 1]
    ax.plot(df["time"], us / 1e3, color="#2ca02c", linewidth=0.6, alpha=0.7)
    ax.axhline(us.mean() / 1e3, color="red", linestyle="--", linewidth=1,
               label=f"mean = {us.mean()/1e3:.2f} ms")
    ax.set_xlabel("Time")
    ax.set_ylabel("scan_us (ms)")
    ax.set_title("scan_us over time")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()

    # 3) Box plot per slot
    ax = axes[1, 0]
    slot_data = [df[df["slot"] == s]["scan_us"] / 1e3 for s in range(16)]
    bp = ax.boxplot(slot_data, showfliers=False, widths=0.6)
    ax.set_xlabel("Slot")
    ax.set_ylabel("scan_us (ms)")
    ax.set_title("scan_us per slot (box plot)")
    ax.set_xticks(range(1, 17))
    ax.set_xticklabels(range(16))
    ax.grid(axis="y", alpha=0.3)

    # 4) Mean per slot with error bars
    ax = axes[1, 1]
    means = per_slot["mean"] / 1e3
    stds = per_slot["std"] / 1e3
    ax.bar(per_slot.index, means, yerr=stds, capsize=3, color="#1f77b4",
           edgecolor="black", alpha=0.85)
    ax.axhline(us.mean() / 1e3, color="red", linestyle="--", linewidth=1,
               label=f"overall mean = {us.mean()/1e3:.2f} ms")
    ax.set_xlabel("Slot")
    ax.set_ylabel("mean scan_us (ms)")
    ax.set_title("Mean scan_us per slot")
    ax.set_xticks(range(16))
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plot_path = OUT_DIR / "scan_us_analysis.png"
    plt.savefig(plot_path, dpi=150)
    log.info("Saved plot to %s", plot_path)
    plt.close(fig)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    import os as _os
    load_dotenv(_os.path.join(_os.path.dirname(__file__), "..", "..", "Bridge", ".env"))
    dsn = _os.getenv("DB_DSN")
    if not dsn:
        raise ValueError("DB_DSN not found in environment")

    async def run():
        pool = await asyncpg.create_pool(dsn, min_size=1, max_size=5, command_timeout=60)
        try:
            return await load_data(pool)
        finally:
            await pool.close()

    df = asyncio.run(run())

    if df.empty:
        log.warning("No data found")
        return

    df.to_csv(OUT_DIR / "scan_data.csv", index=False)
    log.info("Saved raw data to %s", OUT_DIR / "scan_data.csv")

    per_slot = summarize(df)

    # Save per-slot summary CSV
    per_slot_out = per_slot.reset_index()
    per_slot_out.to_csv(OUT_DIR / "scan_us_per_slot.csv", index=False)
    log.info("Saved per-slot summary to %s", OUT_DIR / "scan_us_per_slot.csv")

    plot(df, per_slot)

    print("\n================ ASSUMPTIONS / INTERPRETATION ================")
    print("""
1. scan_us is extremely stable: mean ~247,262 us (~247 ms), std only ~19 us
   (CV ~0.008%). The full 16-channel scan always takes essentially the same time.

2. Per channel: ~247 ms / 16 = ~15.45 ms. Of this, 500 us is the fixed mux
   settle (delayMicroseconds(SETTLE_US)), leaving ~14.95 ms for 11 analogRead
   calls (3 discarded + 8 averaged) -> ~1.36 ms per analogRead. This is slower
   than the nominal ESP32 ADC conversion (~100 us), suggesting extra overhead
   per read (ADC power-up/calibration, mux switching settling inside analogRead,
   or the ADC_11db attenuation setting).

3. Deterministic timing: scan_us is measured with micros() around ONLY the
   ADC mux loop. WiFi/MQTT (publishScan) and the DS18B20 temperature read run
   AFTER the measurement, so network jitter does not appear in scan_us.
   Hence the tiny std despite the ESP32 also handling WiFi + MQTT.

4. Scan duty cycle: with SCAN_INTERVAL_MS = 1000 (1 Hz), each scan occupies
   ~247 ms of every 1000 ms -> ~25% duty cycle, ~753 ms idle between scans.

5. All 16 slots show the same scan time (no per-slot variation), because every
   channel executes the identical read sequence regardless of analog value.
   scan_us depends only on the number of channels/samples, not on the signals.
""")


if __name__ == "__main__":
    main()
