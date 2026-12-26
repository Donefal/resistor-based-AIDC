# Analisis — Reading Accuracy Analysis

Analyzes reading accuracy from the PostgreSQL database by comparing actual readings against expected ranges defined in the `ranges` table.

## Quick Start

```bash
cd Analisis

# Install dependencies using uv
uv sync

# Copy or symlink the Bridge .env file
cp ../Bridge/.env .env

# Run analysis on last 24 hours
uv run analyze.py --hours 24

# Run analysis on all data
uv run analyze.py

# Run with custom output directory
uv run analyze.py --hours 24 --output-dir ./reports
```

## Output

Two CSV files are generated:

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

## Slot Mapping

Each `slot` (0–15) corresponds to `id_label` in the `ranges` table:
- Slot 0 → ONE (ranges.id = 1)
- Slot 1 → TWO (ranges.id = 2)
- ...
- Slot 15 → SIXTEEN (ranges.id = 16)

A reading is "correct" if its `analog_value` falls within `[analog_min, analog_max]` for that slot's range.

## Options

| Option | Description |
|--------|-------------|
| `--hours N` | Analyze last N hours (default: all data) |
| `--output-dir DIR` | Output directory for CSV files (default: .) |
| `--min-samples N` | Minimum readings per slot to include (default: 1) |
| `--log-level LEVEL` | Logging level: DEBUG, INFO, WARNING, ERROR (default: INFO) |