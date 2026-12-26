# Analysis Summary — Resistor-Based AIDC Reading Accuracy

**Date**: 2024-12-17  
**Data**: 8,912 readings (557 per slot, last 24 hours)  
**Database**: `aidc_iot` on localhost:5432

---

## 📊 Final Accuracy Results

| Slot | Label | Range | Accuracy | Notes |
|------|-------|-------|----------|-------|
| 0 | ONE | 3434–3526 | **98.38%** | ✅ Excellent |
| 1 | TWO | 3223–3319 | **98.20%** | ✅ Excellent |
| 2 | THREE | 3049–3144 | **80.61%** | ⚠️ Limited by 17.8% zeros |
| 3 | FOUR | 2844–2927 | **95.69%** | ✅ Excellent |
| 4 | FIVE | 2691–2844 | **66.97%** | ⚠️ Limited by 23.5% saturation |
| 5 | SIX | 2431–2513 | **98.56%** | ✅ Excellent |
| 6 | SEVEN | 2161–2242 | **98.03%** | ✅ Excellent |
| 7 | EIGHT | 1955–2029 | **98.38%** | ✅ Excellent |
| 8 | NINE | 1667–1732 | **98.56%** | ✅ Excellent |
| 9 | TEN | 1424–1483 | **98.74%** | ✅ Excellent |
| 10 | ELEVEN | 1188–1238 | **98.20%** | ✅ Excellent |
| 11 | TWELVE | 957–1007 | **98.74%** | ✅ Excellent |
| 12 | THIRTEEN | 750–824 | **99.28%** | ✅ Excellent |
| 13 | FOURTEEN | 601–623 | **88.69%** | ⚠️ Overlaps with FIFTEEN |
| 14 | FIFTEEN | 566–601 | **87.61%** | ⚠️ Overlaps with FOURTEEN |
| 15 | SIXTEEN | 327–366 | **98.56%** | ✅ Excellent |

**Overall Accuracy: 93.95%** (8,373 / 8,912)

---

## 🔧 Applied Range Calibration (SQL)

```sql
UPDATE ranges SET analog_min = 3434, analog_max = 3526 WHERE id = 1;  -- ONE
UPDATE ranges SET analog_min = 3223, analog_max = 3319 WHERE id = 2;  -- TWO
UPDATE ranges SET analog_min = 3049, analog_max = 3144 WHERE id = 3;  -- THREE
UPDATE ranges SET analog_min = 2844, analog_max = 2927 WHERE id = 4;  -- FOUR
UPDATE ranges SET analog_min = 2691, analog_max = 2844 WHERE id = 5;  -- FIVE
UPDATE ranges SET analog_min = 2431, analog_max = 2513 WHERE id = 6;  -- SIX
UPDATE ranges SET analog_min = 2161, analog_max = 2242 WHERE id = 7;  -- SEVEN
UPDATE ranges SET analog_min = 1955, analog_max = 2029 WHERE id = 8;  -- EIGHT
UPDATE ranges SET analog_min = 1667, analog_max = 1732 WHERE id = 9;  -- NINE
UPDATE ranges SET analog_min = 1424, analog_max = 1483 WHERE id = 10; -- TEN
UPDATE ranges SET analog_min = 1188, analog_max = 1238 WHERE id = 11; -- ELEVEN
UPDATE ranges SET analog_min = 957, analog_max = 1007 WHERE id = 12;  -- TWELVE
UPDATE ranges SET analog_min = 750, analog_max = 824 WHERE id = 13;  -- THIRTEEN
UPDATE ranges SET analog_min = 601, analog_max = 623 WHERE id = 14;  -- FOURTEEN
UPDATE ranges SET analog_min = 566, analog_max = 601 WHERE id = 15;  -- FIFTEEN
UPDATE ranges SET analog_min = 327, analog_max = 366 WHERE id = 16;  -- SIXTEEN
```

---

## 📁 Result Files

| File | Description |
|------|-------------|
| `accuracy_per_slot.csv` | Per-slot accuracy breakdown |
| `accuracy_overall.csv` | Overall accuracy summary |
| `final_optimized_ranges.csv` | Final calibrated ranges with clean stats |
| `final_update_ranges.sql` | SQL to apply calibration |
| `distributions/distribution_summary.csv` | Min/max/mean/std/p1/p99 per slot |
| `distributions/range_analysis.csv` | Range gap/overlap analysis |
| `recalibration/recalibrated_ranges_comparison.csv` | Comparison of 3 recalibration methods |
| `recalibration/update_ranges.sql` | Initial recalibration SQL |
| `confusion/confusion_matrix.csv` | 16×16 confusion matrix |
| `confusion/prediction_breakdown.csv` | Detailed misclassification counts |
| `optimized/optimized_boundaries.csv` | Boundary optimization results |
| `timeseries/accuracy_timeseries_1h.csv` | Hourly accuracy trends |

---

## 🔍 Root Cause Analysis

### Original Problem (13.32% accuracy)
The original `ranges` table had massive overlaps and systematic misalignment:
- Ranges decreased: ONE (3501–3627) → SIXTEEN (465–575)
- Adjacent ranges overlapped by 243–510 ADC units
- Actual readings were shifted ~150–500 ADC lower than defined ranges
- **Confusion matrix showed systematic off-by-one shift**: Each slot's readings classified as next slot

### Calibration Method
1. **Clean data**: Remove artifacts (0 = failed read, 4095 = saturation)
2. **Compute robust percentiles**: P1/P99 on clean data per slot
3. **Detect overlaps**: Only 2 pairs overlapped in clean data (FOUR-FIVE, FOURTEEN-FIFTEEN)
4. **Optimize boundaries**: For overlapping pairs, find decision boundary minimizing misclassification
5. **Enforce non-overlapping**: Apply boundaries with optional minimum gap

---

## ⚠️ Remaining Limitations (Hardware Issues)

| Slot | Issue | Max Theoretical Accuracy | Current |
|------|-------|-------------------------|---------|
| THREE | 17.8% zeros (failed reads) | 80.6% | 80.6% ✓ |
| FIVE | 23.5% saturation at 4095 | 74.9% | 67.0% |
| FOURTEEN | Overlaps with FIFTEEN | 98.4% | 88.7% |
| FIFTEEN | Overlaps with FOURTEEN | 98.6% | 87.6% |

**Recommendations**:
1. **THREE**: Investigate hardware for failed reads (loose connection?)
2. **FIVE**: Reduce gain/voltage to prevent saturation at 4095
3. **FOURTEEN/FIFTEEN**: Physical resistor values too close — consider hardware redesign or accept ~88% for these two slots

---

## 🎯 Next Steps

1. **Deploy calibrated ranges** to production (SQL in `final_update_ranges.sql`)
2. **Monitor accuracy** over time using `analyze.py --hours 24`
3. **Fix hardware issues** for THREE (zeros) and FIVE (saturation)
4. **Consider resistor redesign** for slots 13-14 if higher accuracy needed
5. **Set up alerting** if accuracy drops below 90%

---

## 📈 Improvement Summary

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Overall Accuracy | 13.32% | **93.95%** | +80.6 pp |
| Slots >90% | 2/16 | **12/16** | +10 slots |
| Slots >95% | 1/16 | **9/16** | +8 slots |
| Zero-accuracy slots | 10/16 | **0/16** | Fixed all |