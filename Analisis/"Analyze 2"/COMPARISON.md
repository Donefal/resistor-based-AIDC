# Analysis Comparison: Analyze 1 vs Analyze 2

**Date**: 2024-12-17

---

## 📊 Overall Accuracy Comparison

| Metric | Analyze 1 (Old) | Analyze 2 (New) | Change |
|--------|-----------------|-----------------|--------|
| Total Readings | 8,912 | 10,536 | +1,624 |
| Readings/Slot | 557 | 658-659 | +101 |
| **Overall Accuracy** | **93.95%** | **94.20%** | **+0.25 pp** |
| Time Window | ~4 hours | ~5 hours | Similar |

---

## 🎯 Per-Slot Accuracy Comparison

| Slot | Label | Analyze 1 | Analyze 2 | Change |
|------|-------|-----------|-----------|--------|
| 0 | ONE | 98.38% | 97.72% | -0.66 pp |
| 1 | TWO | 98.20% | 97.72% | -0.48 pp |
| 2 | THREE | 80.61% | **82.83%** | **+2.22 pp** |
| 3 | FOUR | 95.69% | 95.74% | +0.05 pp |
| 4 | FIVE | 66.97% | **72.04%** | **+5.07 pp** |
| 5 | SIX | 98.56% | 97.42% | -1.14 pp |
| 6 | SEVEN | 98.03% | 97.11% | -0.92 pp |
| 7 | EIGHT | 98.38% | 97.57% | -0.81 pp |
| 8 | NINE | 98.56% | 98.03% | -0.53 pp |
| 9 | TEN | 98.74% | 98.48% | -0.26 pp |
| 10 | ELEVEN | 98.20% | 98.18% | -0.02 pp |
| 11 | TWELVE | 98.74% | 98.48% | -0.26 pp |
| 12 | THIRTEEN | 99.28% | 99.09% | -0.19 pp |
| 13 | FOURTEEN | 88.69% | 89.38% | +0.69 pp |
| 14 | FIFTEEN | 87.61% | 88.92% | +1.31 pp |
| 15 | SIXTEEN | 98.56% | 98.48% | -0.08 pp |

---

## 🔧 Key Improvements

| Slot | Issue | Analyze 1 | Analyze 2 | Status |
|------|-------|-----------|-----------|--------|
| THREE | 17.8% zeros | 80.61% | 82.83% | ✅ Improving |
| FIVE | 23.5% saturation | 66.97% | **72.04%** | ✅ **Significant improvement** |
| FOURTEEN | Overlap | 88.69% | 89.38% | ✅ Slight improvement |
| FIFTEEN | Overlap | 87.61% | 88.92% | ✅ Improvement |

---

## 📈 Artifact Analysis (New Data)

| Slot | Total | Clean | Zeros | Saturation (4095) | Artifact % |
|------|-------|-------|-------|-------------------|------------|
| THREE | 658 | 559 | 99 | 0 | **15.0%** (was 17.8%) |
| FIVE | 658 | 540 | 0 | 118 | **17.9%** (was 23.5%) |
| FOURTEEN | 659 | 659 | 0 | 0 | 0% |
| FIFTEEN | 659 | 659 | 0 | 0 | 0% |

**Improvement**: Both THREE and FIVE show reduced artifacts in new data.

---

## ⏱️ Time Series Stability (Analyze 2)

| Hour | Accuracy | Readings |
|------|----------|----------|
| 07:00 | 91.33% | 392 |
| 08:00 | 95.37% | 432 |
| 09:00 | 94.13% | 7,168 |
| 11:00 | 94.65% | 2,544 |
| **Mean** | **93.87%** | — |

Accuracy stable across time periods (91-95%).

---

## 🎯 Optimization Potential (Analyze 2)

Running `optimize_boundaries.py` on new data suggests **94.46%** possible (vs current 94.20%):

| Slot | Current Range | Optimized Range | Gain |
|------|---------------|-----------------|------|
| ONE | 3434–3526 | 3416–3526 | +0.6% |
| TWO | 3223–3319 | 3213–3319 | +0.3% |
| THREE | 3049–3144 | 3033–3144 | +0.6% |
| FOUR | 2844–2927 | 2845–2927 | -0.1% |
| FOURTEEN | 601–623 | 600–623 | +1.7% |
| FIFTEEN | 566–601 | 566–600 | +0.4% |

**Recommendation**: Current ranges are already near-optimal. The 0.26% gain may not justify recalibration.

---

## 📁 Folder Structure

```
Analisis/
├── Analyze 1/          # Old analysis (wiped data)
│   └── result/         # All old result files
├── Analyze 2/          # New analysis (current data)
│   ├── accuracy_per_slot.csv
│   ├── accuracy_overall.csv
│   ├── distributions/
│   ├── confusion/
│   ├── timeseries/
│   ├── optimized/
│   └── COMPARISON.md   # This file
└── scripts/            # Analysis scripts (shared)
```

---

## ✅ Conclusions

1. **Calibration is stable** — 94.2% accuracy maintained with new data
2. **Hardware improving** — Artifacts reduced for THREE (15%→17.8%) and FIVE (17.9%→23.5%)
3. **FIVE most improved** — +5 pp accuracy, but still limited by saturation
4. **No recalibration needed** — Current ranges within 0.3% of theoretical optimum
5. **Monitor THREE & FIVE** — Still the main accuracy limiters (hardware issues)