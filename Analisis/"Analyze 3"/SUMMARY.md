# Analyze 3 — Temperature-Based Accuracy Analysis

**Source**: `scan_data1.csv`  
**Temperature Range**: 24.69°C – 44.94°C  
**Total Samples**: 1,793 scans (28,688 slot readings)  
**Temperature Bins**: 2.0°C  
**Calibrated Ranges**: From Analyze 2 optimization

---

## 📊 Overall Results

| Metric | Value |
|--------|-------|
| Overall Accuracy | **90.83%** (26,056 / 28,688) |
| Temperature Span | 20.25°C |
| Temperature Bins | 11 |

---

## 🌡️ Accuracy by Temperature

| Temp Range | Samples | Accuracy | Status |
|------------|---------|----------|--------|
| 24.0–26.0°C | 690 | 91.37% | Good |
| 26.0–28.0°C | 436 | 92.43% | Good |
| 28.0–30.0°C | 211 | **98.19%** | ✅ Best |
| 30.0–32.0°C | 132 | 97.11% | Good |
| 32.0–34.0°C | 88 | 96.16% | Good |
| 34.0–36.0°C | 65 | 90.29% | ⚠️ Declining |
| 36.0–38.0°C | 49 | 75.38% | ❌ Poor |
| 38.0–40.0°C | 40 | 48.28% | ❌ Very Poor |
| 40.0–42.0°C | 34 | 79.96% | ⚠️ Poor |
| 42.0–44.0°C | 27 | 75.46% | ❌ Poor |
| 44.0–46.0°C | 21 | 59.82% | ❌ Very Poor |

**Key Finding**: Accuracy peaks at 28–30°C (98.19%) and degrades significantly above 36°C, dropping to 48–60% at extreme temperatures.

---

## 📈 Per-Slot Accuracy (All Temperatures)

| Slot | Label | Range | Accuracy | Min | Max | Mean | Status |
|------|-------|-------|----------|-----|-----|------|--------|
| 0 | ONE | 3434–3526 | 89.07% | 3116 | 3536 | 3487.5 | ⚠️ Degraded |
| 1 | TWO | 3223–3319 | 92.53% | 2967 | 3326 | 3285.8 | Good |
| 2 | THREE | 3049–3144 | 91.91% | 2835 | 3154 | 3116.7 | ⚠️ Degraded |
| 3 | FOUR | 2844–2927 | 89.35% | 2660 | 2938 | 2901.2 | ⚠️ Degraded |
| 4 | FIVE | 2691–2844 | 38.76% | 2528 | 4095 | 2967.0 | ❌ Failed |
| 5 | SIX | 2431–2513 | 96.65% | 2290 | 2521 | 2490.9 | ✅ Good |
| 6 | SEVEN | 2161–2242 | 94.98% | 2044 | 2258 | 2223.1 | Good |
| 7 | EIGHT | 1955–2029 | 97.38% | 1845 | 2032 | 2007.9 | ✅ Good |
| 8 | NINE | 1667–1732 | 95.09% | 1577 | 1747 | 1712.8 | Good |
| 9 | TEN | 1424–1483 | 95.82% | 1349 | 1495 | 1466.6 | Good |
| 10 | ELEVEN | 1188–1238 | 96.26% | 1123 | 1249 | 1223.5 | Good |
| 11 | TWELVE | 957–1007 | 97.82% | 906 | 1017 | 989.9 | ✅ Good |
| 12 | THIRTEEN | 750–824 | 98.83% | 710 | 805 | 778.0 | ✅ Good |
| 13 | FOURTEEN | 601–623 | 87.90% | 557 | 636 | 608.0 | ⚠️ Degraded |
| 14 | FIFTEEN | 566–601 | 91.75% | 539 | 620 | 593.2 | Good |
| 15 | SIXTEEN | 327–366 | 99.11% | 305 | 369 | 348.8 | ✅ Best |

---

## 📉 Temperature Drift Analysis

| Slot | Label | Drift (ADC) | Drift (%) | Temp Range |
|------|-------|-------------|-----------|------------|
| 0 | ONE | 0.97 | 0.03% | 20.25°C |
| 1 | TWO | 0.89 | 0.03% | 20.25°C |
| 2 | THREE | 1.14 | 0.04% | 20.25°C |
| 3 | FOUR | 2.09 | 0.07% | 20.25°C |
| 4 | FIVE | **-243.01** | **-7.87%** | 20.25°C |
| 5 | SIX | 0.32 | 0.01% | 20.25°C |
| 6 | SEVEN | 2.71 | 0.12% | 20.25°C |
| 7 | EIGHT | 1.10 | 0.05% | 20.25°C |
| 8 | NINE | 2.90 | 0.17% | 20.25°C |
| 9 | TEN | 1.61 | 0.11% | 20.25°C |
| 10 | ELEVEN | 2.01 | 0.16% | 20.25°C |
| 11 | TWELVE | 2.55 | 0.26% | 20.25°C |
| 12 | THIRTEEN | 2.37 | 0.31% | 20.25°C |
| 13 | FOURTEEN | 2.63 | 0.43% | 20.25°C |
| 14 | FIFTEEN | 2.93 | 0.50% | 20.25°C |
| 15 | SIXTEEN | 2.13 | 0.61% | 20.25°C |

---

## 🔍 Key Findings

### 1. Temperature Sensitivity
- **Optimal temperature**: 28–30°C (98.19% accuracy)
- **Critical threshold**: Accuracy drops sharply above 36°C
- **Worst temperature**: 44–46°C (59.82% accuracy)
- **Total degradation**: From 98% → 60% across 20°C span

### 2. Slot FIVE (Slot 4) — Catastrophic Failure
- **Accuracy**: 38.76% (worst performing slot)
- **Drift**: **-243 ADC units (-7.87%)** — largest drift by far
- **Max value**: Hits 4095 (saturation) at high temperatures
- **Root cause**: Likely resistor temperature coefficient too high, or voltage divider unstable

### 3. Low-Drift Slots (Temperature Stable)
Slots 0, 1, 2, 5 show drift < 0.05% — these are temperature-stable.

### 4. High-Drift Slots (Temperature Sensitive)
Slots 13, 14, 15 show drift > 0.4% — lower-value resistors are more temperature-sensitive.

---

## 📁 Output Files

| File | Description |
|------|-------------|
| `summary/per_slot_summary.csv` | Per-slot stats across all temps |
| `summary/temperature_summary.csv` | Accuracy per temperature bin |
| `temperature/accuracy_by_temperature.csv` | Full per-slot accuracy per bin |
| `drift/reading_drift.csv` | Drift per slot across temperature |

---

## 🔧 Recommendations

1. **Operate at 28–30°C** for best accuracy (98.19%)
2. **Avoid operation above 36°C** — accuracy degrades rapidly
3. **Replace/fix Slot 5 (FIVE)** resistor — saturated at high temp
4. **Consider temperature compensation** in firmware for slots 13–15
5. **Add thermal management** if operating in >35°C environments

---

## 📊 Comparison with Previous Analyses

| Metric | Analyze 1 | Analyze 2 | Analyze 3 |
|--------|-----------|-----------|-----------|
| Data Source | Database (24h) | Database (24h) | scan_data1.csv (temp sweep) |
| Total Readings | 8,192 | 8,912 | 28,688 |
| Overall Accuracy | 13.32% | 93.95% | 90.83% |
| Best Accuracy | — | — | 98.19% (28–30°C) |
| Worst Slot | 10 slots at 0% | THREE/FIVE | FIVE (38.76%) |

**Note**: Analyze 3 uses real temperature sweep data, showing that calibrated ranges work well at room temperature but degrade at extremes.