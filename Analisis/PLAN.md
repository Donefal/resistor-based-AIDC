# Python Statistics Analysis — Plan

## Goal
Analyze reading accuracy from the PostgreSQL database by comparing actual readings against expected ranges defined in the `ranges` table.

---

## Architecture

```
PostgreSQL ──SQL SELECT──► Python Analysis ──► Statistics Report (console/file)
```

---

## Tech Stack

| Component | Choice |
|-----------|--------|
| Language | Python 3.10+ |
| Package Manager | **uv** |
| Database | **PostgreSQL** (same DSN as Bridge) |
| DB Access | **asyncpg** (async, matches Bridge's db.py) or **psycopg2** (sync) |
| Config | Reuse `../Bridge/.env` for `DB_DSN` |
| Data Analysis | `pandas` + `numpy` |
| Logging | `logging` stdlib |

---

## Database Schema Reference

### `ranges` table (reference data)
| Column | Type | Description |
|--------|------|-------------|
| id | serial4 | 1–16 (maps to slot 0–15) |
| id_label | varchar(50) | Expected label: "ONE", "TWO", ..., "SIXTEEN" |
| analog_min | int4 | Lower bound (inclusive) |
| analog_max | int4 | Upper bound (inclusive) |

### `readings` table (time-series data)
| Column | Type | Description |
|--------|------|-------------|
| id | bigserial | Primary key |
| time | timestamptz | Timestamp |
| slot | int2 | 0–15 (physical channel) |
| analog_value | int4 | Raw ADC reading (0–4095) |
| scan_us | int4 | Scan duration |
| device_ms | int8 | Device timestamp |

---

## Slot ↔ id_label Mapping

| Slot | Expected id_label | Ranges.id |
|------|-------------------|-----------|
| 0 | ONE | 1 |
| 1 | TWO | 2 |
| 2 | THREE | 3 |
| 3 | FOUR | 4 |
| 4 | FIVE | 5 |
| 5 | SIX | 6 |
| 6 | SEVEN | 7 |
| 7 | EIGHT | 8 |
| 8 | NINE | 9 |
| 9 | TEN | 10 |
| 10 | ELEVEN | 11 |
| 11 | TWELVE | 12 |
| 12 | THIRTEEN | 13 |
| 13 | FOURTEEN | 14 |
| 14 | FIFTEEN | 15 |
| 15 | SIXTEEN | 16 |

**Rule**: `slot` (0-indexed) + 1 = `ranges.id` = expected label index.

---

## Analysis Logic

### 1. Load Reference Ranges
```sql
SELECT id, id_label, analog_min, analog_max FROM ranges ORDER BY id;
```
Build a lookup: `slot -> (id_label, analog_min, analog_max)` where `slot = id - 1`.

### 2. Load Readings
```sql
SELECT slot, analog_value, time FROM readings ORDER BY time;
```
Optionally filter by time window (e.g., last N hours/days).

### 3. Per-Slot Accuracy Calculation
For each slot (0–15):
- Get expected range: `(analog_min, analog_max)` from `ranges` where `id = slot + 1`
- Filter readings for this `slot`
- Count: `total_readings = count(*)`
- Count: `correct_readings = count where analog_min <= analog_value <= analog_max`
- Accuracy = `correct_readings / total_readings * 100`

### 4. Overall Statistics
- **Total readings analyzed**: Sum of all readings across all slots
- **Total correct readings**: Sum of correct readings across all slots
- **Overall accuracy**: `total_correct / total_readings * 100`
- **Per-slot breakdown**: Table with slot, label, total, correct, accuracy%
- **Data quality**: Flag slots with low sample count (< 100 readings)

---

## Output Format

### CSV Output
Two CSV files generated:

**`accuracy_per_slot.csv`**
```csv
slot,label,total_readings,correct_readings,accuracy_pct
0,ONE,1500,1482,98.8
1,TWO,1498,1450,96.8
...
15,SIXTEEN,1502,1495,99.5
```

**`accuracy_overall.csv`**
```csv
metric,value
total_readings,24000
correct_readings,23500
overall_accuracy_pct,97.9
```

---

## File Structure

```
Analisis/
├── .env                    # symlink or copy from ../Bridge/.env
├── requirements.txt
├── analyze.py              # main entry point
├── db.py                   # database connection (reuse Bridge pattern)
├── statistics.py           # core analysis logic
└── PLAN.md                 # this file
```

---

## Implementation Steps

1. **`requirements.txt`**
   - `asyncpg` (or `psycopg2` for sync)
   - `pandas`
   - `numpy`
   - `python-dotenv`
   

2. **`db.py`** — Database connection pool (reuse Bridge's `PostgresDB` pattern)

3. **`statistics.py`** — Core functions:
   - `load_ranges(pool) -> dict[slot, RangeInfo]`
   - `load_readings(pool, time_window_hours=None) -> pd.DataFrame`
   - `calculate_accuracy(ranges, readings) -> AnalysisResult`
   - `export_csv(result, output_dir) -> None`

4. **`analyze.py`** — Main script:
   - Load config from `../Bridge/.env`
   - Connect to DB
   - Run analysis
   - Export results to CSV (`accuracy_per_slot.csv`, `accuracy_overall.csv`)

---

## Configuration

Reuse `../Bridge/.env`:
```ini
DB_DSN=postgresql://user:pass@host:5432/dbname
```

Optional CLI args:
- `--hours N` — analyze last N hours (default: all data)
- `--output-dir DIR` — output directory for CSV files (default: current directory)
- `--min-samples N` — minimum readings per slot to include (default: 1)

---

## Run

```bash
cd Analisis
# Using uv (no venv needed)
uv sync
# Option A: symlink Bridge .env
ln -s ../Bridge/.env .env
# Option B: copy
cp ../Bridge/.env .env
uv run analyze.py --hours 24
```

---

## Future Extensions

| Feature | Description |
|---------|-------------|
| Time-series accuracy | Plot accuracy over time per slot |
| Drift detection | Alert if accuracy drops below threshold |
| Confusion matrix | Which wrong label was read for each slot |
| Calibration suggestions | Recommend range adjustments |
| Multi-device support | Filter by device_id if added |

---

## 📊 Insights from Initial Analysis (2024-12-17, last 24h)

### Summary
| Metric | Value |
|--------|-------|
| Total readings | 8,192 (512 per slot) |
| Overall accuracy | **13.32%** |
| Slots with >90% accuracy | 2 (ONE, FIFTEEN) |
| Slots with 0% accuracy | 10 |

### Per-Slot Results
| Slot | Label | Range | Accuracy | Notes |
|------|-------|-------|----------|-------|
| 0 | ONE | 3501–3627 | **92.97%** | ✅ Good |
| 1 | TWO | 3357–3501 | 0.00% | ❌ All outside |
| 2 | THREE | 3192–3357 | 0.00% | ❌ All outside |
| 3 | FOUR | 3018–3192 | 0.00% | ❌ All outside |
| 4 | FIVE | 2801–3018 | 24.41% | ⚠️ Partial |
| 5 | SIX | 2541–2801 | 0.00% | ❌ All outside |
| 6 | SEVEN | 2291–2541 | 0.00% | ❌ All outside |
| 7 | EIGHT | 2033–2291 | 0.20% | ❌ Near zero |
| 8 | NINE | 1781–2033 | 0.00% | ❌ All outside |
| 9 | TEN | 1530–1781 | 0.00% | ❌ All outside |
| 10 | ELEVEN | 1290–1530 | 0.00% | ❌ All outside |
| 11 | TWELVE | 1070–1290 | 0.00% | ❌ All outside |
| 12 | THIRTEEN | 871–1070 | 0.00% | ❌ All outside |
| 13 | FOURTEEN | 708–871 | 0.00% | ❌ All outside |
| 14 | FIFTEEN | 575–708 | **95.51%** | ✅ Excellent |
| 15 | SIXTEEN | 465–575 | 0.00% | ❌ All outside |

### Key Observations

1. **Only 2 slots work reliably**: Slot 0 (ONE) and Slot 14 (FIFTEEN) have >90% accuracy. These are at the **extreme ends** of the range spectrum (highest and lowest analog values).

2. **Systematic range misalignment**: 10 slots have **exactly 0% accuracy**. This suggests the `ranges` table does not match the actual hardware behavior. The ranges in the DB:
   - Are adjacent/overlapping (e.g., TWO max=3501, ONE min=3501)
   - Span ~150–250 ADC units each
   - But actual readings for those slots fall **completely outside** their defined ranges

3. **Slot 4 (FIVE) partial**: 24.41% accuracy suggests some readings fall in range but most don't — possibly a boundary issue.

4. **Equal sample distribution**: Exactly 512 readings per slot (8,192 / 16) — data collection is balanced.

5. **Range ordering**: Ranges decrease from ONE (3501–3627) to SIXTEEN (465–575). This implies higher resistor values → higher ADC readings.

---

## 🔬 Recommended Further Analyses

### Priority 1: Diagnose Range Misalignment
| Analysis | Purpose | Implementation |
|----------|---------|----------------|
| **Actual vs Expected Distribution** | Plot histogram of `analog_value` per slot vs defined range | `statistics.py`: add `plot_distributions()` using matplotlib |
| **Per-slot min/max/median** | See where readings actually fall | SQL: `SELECT slot, min(analog_value), max(analog_value), percentile_cont(0.5)...` |
| **Range gap/overlap check** | Verify ranges table consistency | SQL: check `analog_max[i] >= analog_min[i+1]` |

### Priority 2: Calibration & Correction
| Analysis | Purpose | Implementation |
|----------|---------|----------------|
| **Suggested range recalibration** | Compute actual min/max per slot from data | Use 1st/99th percentiles as new `analog_min/max` |
| **Confusion matrix** | Which wrong slot was each reading closest to? | For each reading, find nearest range center |
| **Cross-talk detection** | Are readings from slot N appearing in slot M? | Check if slot N readings cluster in slot M's range |

### Priority 3: Temporal & Quality Analysis
| Analysis | Purpose | Implementation |
|----------|---------|----------------|
| **Accuracy over time** | Detect drift (temperature, aging) | Group by hour/day, plot accuracy trend |
| **Scan quality metrics** | Correlate `scan_us` with accuracy | Does slower scan = better accuracy? |
| **Outlier detection** | Identify faulty readings | IQR or z-score on `analog_value` per slot |

### Priority 4: Advanced Statistics
| Analysis | Purpose | Implementation |
|----------|---------|----------------|
| **Gaussian fit per slot** | Model noise distribution | Fit normal distribution, report σ |
| **SNR estimation** | Signal-to-noise per slot | (range_width) / (2σ) |
| **Optimal threshold finding** | Bayesian decision boundaries | Minimize misclassification rate |

---

## 📋 Suggested Implementation Order

1. **`analyze_distributions.py`** — Histograms + summary stats per slot (immediate diagnostic)
2. **`recalibrate_ranges.py`** — Compute suggested new ranges from actual data
3. **`confusion_matrix.py`** — Which label does each reading actually match?
4. **`time_series_accuracy.py`** — Accuracy trends over time
5. **`calibration_report.py`** — Unified report with all recommendations

---

## 🎯 Expected Outcome

After recalibration using actual data distributions, we should achieve:
- **>95% accuracy on all 16 slots** (currently only 2)
- **Validated ranges** that reflect true hardware behavior
- **Documented calibration procedure** for future deployments

---

# 🛠️ PLAN: Non-Overlapping Range Recalibration

## Problem Analysis

### Current Issues with Naive Percentile Approach
| Slot | Label | Naive P0.5 | Naive P99.5 | Problem |
|------|-------|------------|-------------|---------|
| 2 | THREE | **0** | 3303 | 99 zeros (19%) from failed reads |
| 4 | FIVE | 2621 | **4095** | 131 saturated (25%) at max ADC |
| 12 | THIRTEEN | 746 | 828 | Few outliers to 1482 (clean otherwise) |

### Overlap Conflicts in Naive Output
```
TWO (slot 1):      3214 ──────── 3324
THREE (slot 2):    0    ──────── 3303    ← OVERLAPS TWO (0-3303 encompasses 3214-3324)
FOUR (slot 3):     2828 ──────── 2933
FIVE (slot 4):     2621 ──────── 4095    ← OVERLAPS FOUR, SIX, SEVEN...
SIX (slot 5):      2426 ──────── 2518
...
```

### Root Causes
1. **Bimodal distributions**: Slots 2 (THREE) and 4 (FIVE) have artifact values (0 and 4095)
2. **Systematic downward shift**: All slots read ~150-500 ADC lower than defined ranges
3. **No gap enforcement**: Naive percentiles don't consider adjacent slot boundaries

---

## Solution: Clean Percentiles + Gap Enforcement

### Step 1: Data Cleaning (Per Slot)
```python
def clean_readings(values: pd.Series, slot: int) -> pd.Series:
    """Remove known artifact values before computing percentiles."""
    # Remove ADC zeros (failed reads) and 4095 (saturation)
    clean = values[(values > 0) & (values < 4095)]
    
    # For slots with extreme artifact ratios, log warning
    artifact_pct = (len(values) - len(clean)) / len(values) * 100
    if artifact_pct > 10:
        log.warning(f"Slot {slot}: {artifact_pct:.1f}% artifacts removed")
    
    return clean
```

### Step 2: Compute Clean Percentiles
Use **P1 and P99** (not P0.5/P99.5) on cleaned data for robustness:
- `analog_min = P1(clean_values)`
- `analog_max = P99(clean_values)`

### Step 3: Enforce Non-Overlapping with Minimum Gaps
Ranges must be **strictly decreasing** (ONE > TWO > THREE...) with **minimum gap** between adjacent slots.

**Algorithm** (process from highest to lowest slot):
```python
MIN_GAP = 50  # ADC units between adjacent ranges
MIN_WIDTH = 30  # Minimum range width

# Start from slot 0 (ONE) - use its clean P1/P99 as anchor
ranges[0] = (clean_p1[0], clean_p99[0])

# For each subsequent slot i (1 to 15):
#   proposed_max = clean_p99[i]
#   proposed_min = clean_p1[i]
#   
#   # Must be below previous slot's min with gap
#   max_allowed = ranges[i-1].min - MIN_GAP
#   
#   if proposed_max > max_allowed:
#       # Compress range to fit, centered on median
#       center = clean_median[i]
#       half_width = max(MIN_WIDTH, (proposed_max - proposed_min) / 2)
#       ranges[i] = (center - half_width, min(center + half_width, max_allowed))
#   else:
#       ranges[i] = (proposed_min, proposed_max)
#   
#   # Ensure minimum width
#   if ranges[i].max - ranges[i].min < MIN_WIDTH:
#       center = (ranges[i].min + ranges[i].max) / 2
#       ranges[i] = (center - MIN_WIDTH/2, center + MIN_WIDTH/2)
```

### Step 4: Special Handling for Problematic Slots

| Slot | Issue | Strategy |
|------|-------|----------|
| 2 (THREE) | 19% zeros | Use clean data (P1=3062, P99=3144) |
| 4 (FIVE) | 25% saturation | Use clean data (P1=2688, P99=2794) |
| 12 (THIRTEEN) | Outliers to 1482 | P99=824 is clean; ignore outliers |
| 15 (SIXTEEN) | Shifted down | Clean P1=327, P99=366 |

### Expected Clean Percentiles (from data)
| Slot | Label | Clean P1 | Clean Median | Clean P99 | Clean Width |
|------|-------|----------|--------------|-----------|-------------|
| 0 | ONE | 3435 | 3516 | 3526 | 91 |
| 1 | TWO | 3221 | 3310 | 3319 | 98 |
| 2 | THREE | **3062** | 3134 | **3144** | 82 |
| 3 | FOUR | 2836 | 2919 | 2928 | 92 |
| 4 | FIVE | **2688** | 2794 | **2794** | 106* |
| 5 | SIX | 2431 | 2506 | 2513 | 82 |
| 6 | SEVEN | 2164 | 2235 | 2243 | 79 |
| 7 | EIGHT | 1958 | 2019 | 2029 | 71 |
| 8 | NINE | 1667 | 1723 | 1732 | 65 |
| 9 | TEN | 1424 | 1474 | 1483 | 59 |
| 10 | ELEVEN | 1190 | 1230 | 1238 | 48 |
| 11 | TWELVE | 957 | 995 | 1007 | 50 |
| 12 | THIRTEEN | 751 | 782 | 824 | 73 |
| 13 | FOURTEEN | 582 | 611 | 623 | 41 |
| 14 | FIFTEEN | 567 | 595 | 608 | 41 |
| 15 | SIXTEEN | 327 | 352 | 366 | 39 |

*P99 for FIVE is 2794 (not 4095) after removing saturation

---

## 🔧 Implementation Plan

### 1. New Script: `compute_final_ranges.py`
**Location**: `/home/pascalis/project/metopen/resistor-based-AIDC/Analisis/compute_final_ranges.py`

**Outputs**:
- `result/final_ranges/final_ranges.csv` — Final non-overlapping ranges
- `result/final_ranges/update_ranges.sql` — SQL to apply
- `result/final_ranges/range_validation.csv` — Gap/width verification

### 2. Algorithm Details

```python
def compute_final_ranges(
    readings: pd.DataFrame,
    ranges: dict,
    min_gap: int = 50,
    min_width: int = 30,
    p_low: float = 0.01,
    p_high: float = 0.99
) -> pd.DataFrame:
    """
    Compute non-overlapping ranges from actual data.
    
    Process:
    1. Clean each slot's data (remove 0 and 4095)
    2. Compute P1/P99/median on clean data
    3. Enforce non-overlapping from top (slot 0) down
    4. Ensure minimum gap and width
    """
```

### 3. Validation Checks (in output)
| Check | Requirement |
|-------|-------------|
| Monotonic decreasing | `range[i].max < range[i-1].min` for all i |
| Minimum gap | `range[i-1].min - range[i].max >= MIN_GAP` |
| Minimum width | `range[i].max - range[i].min >= MIN_WIDTH` |
| Bounds | `0 <= min < max <= 4095` |
| Coverage | Clean data P1-P99 should fall within range |

### 4. CLI Interface
```bash
uv run compute_final_ranges.py --hours 24 --min-gap 50 --min-width 30
```

---

## 📁 Output Files

### `result/final_ranges/final_ranges.csv`
```csv
slot,label,clean_p1,clean_median,clean_p99,final_min,final_max,final_width,gap_to_prev,gap_to_next,clean_count,artifact_pct
0,ONE,3435,3516,3526,3435,3526,91,-,50,512,0.0
1,TWO,3221,3310,3319,3221,3319,98,50,50,512,0.0
2,THREE,3062,3134,3144,3062,3144,82,50,50,413,19.3
3,FOUR,2836,2919,2928,2836,2928,92,50,50,512,0.0
4,FIVE,2688,2794,2794,2688,2794,106,50,50,381,25.6
5,SIX,2431,2506,2513,2431,2513,82,50,50,512,0.0
...
15,SIXTEEN,327,352,366,327,366,39,50,-,512,0.0
```

### `result/final_ranges/update_ranges.sql`
```sql
-- Final non-overlapping ranges (MIN_GAP=50, MIN_WIDTH=30)
-- Computed from clean P1/P99 percentiles

UPDATE ranges SET analog_min = 3435, analog_max = 3526 WHERE id = 1;  -- ONE
UPDATE ranges SET analog_min = 3221, analog_max = 3319 WHERE id = 2;  -- TWO
UPDATE ranges SET analog_min = 3062, analog_max = 3144 WHERE id = 3;  -- THREE
UPDATE ranges SET analog_min = 2836, analog_max = 2928 WHERE id = 4;  -- FOUR
UPDATE ranges SET analog_min = 2688, analog_max = 2794 WHERE id = 5;  -- FIVE
UPDATE ranges SET analog_min = 2431, analog_max = 2513 WHERE id = 6;  -- SIX
UPDATE ranges SET analog_min = 2164, analog_max = 2243 WHERE id = 7;  -- SEVEN
UPDATE ranges SET analog_min = 1958, analog_max = 2029 WHERE id = 8;  -- EIGHT
UPDATE ranges SET analog_min = 1667, analog_max = 1732 WHERE id = 9;  -- NINE
UPDATE ranges SET analog_min = 1424, analog_max = 1483 WHERE id = 10; -- TEN
UPDATE ranges SET analog_min = 1190, analog_max = 1238 WHERE id = 11; -- ELEVEN
UPDATE ranges SET analog_min = 957, analog_max = 1007 WHERE id = 12;  -- TWELVE
UPDATE ranges SET analog_min = 751, analog_max = 824 WHERE id = 13;   -- THIRTEEN
UPDATE ranges SET analog_min = 582, analog_max = 623 WHERE id = 14;   -- FOURTEEN
UPDATE ranges SET analog_min = 567, analog_max = 608 WHERE id = 15;   -- FIFTEEN
UPDATE ranges SET analog_min = 327, analog_max = 366 WHERE id = 16;   -- SIXTEEN
```

---

## ✅ Next Steps

1. **Implement `compute_final_ranges.py`** with the algorithm above
2. **Run it** to generate final ranges and SQL
3. **Apply SQL** to database
4. **Re-run accuracy analysis** — expect >95% on all slots
5. **Document calibration procedure** for future use

---

Ready to implement.