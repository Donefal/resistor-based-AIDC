# Bridge — MQTT to PostgreSQL

## Quick Start

```bash
cd Bridge
cp .env.example .env
# Edit .env with your PostgreSQL DSN
pip install -r requirements.txt
```

## Import CSV Data

Import range definitions from a CSV file into the `ranges` table:

```bash
# Dry run (validate only, no database required)
python csv_import.py --csv data.csv --dry-run

# Import into database (requires .env with DB_DSN)
python csv_import.py --csv data.csv

# Custom batch size
python csv_import.py --csv data.csv --batch-size 500

# Verbose logging
python csv_import.py --csv data.csv --log-level DEBUG
```

**CSV Format** (header required):
```csv
id_label,analog_min,analog_max
CH0,0,100
CH1,101,200
...
```

Columns:
- `id_label` (string, max 50 chars) — channel label (e.g., CH0, CH1)
- `analog_min` (0-4095) — minimum analog value for this range
- `analog_max` (0-4095) — maximum analog value for this range
  - Must satisfy `analog_min <= analog_max`

## Database Schema

| Table | Purpose |
|-------|---------|
| `ranges` | Reference: 16 rows mapping `id` (1-16) → `id_label`, `analog_min`, `analog_max`. Read by Grafana for labeling. |
| `readings` | Time-series: one row per channel per scan (16 rows/sec at 1 Hz). Written by bridge, read by Grafana. |

## Seed / Manage Database (Terminal App)

```bash
# Seed both tables with mock data
python seed.py all

# Seed only ranges (16 mock entries)
python seed.py ranges

# Seed only readings (1000 mock points over 24h)
python seed.py readings

# Seed readings with custom count/time range
python seed.py readings --count 5000 --hours 72

# Show current ranges
python seed.py show-ranges

# Clear all data (keep schema)
python seed.py clear --yes
```

## Run Bridge

```bash
python bridge.py
```

- Subscribes to `aidc/scan` (MQTT)
- Batches 100 readings or flushes every 500ms
- Inserts into `readings` table
- Graceful shutdown on Ctrl+C

## Grafana Queries

**Latest value per slot with label:**
```sql
SELECT r.slot, r.analog_value, ra.id_label
FROM (
    SELECT DISTINCT ON (slot) slot, analog_value
    FROM readings
    ORDER BY slot, time DESC
) r
LEFT JOIN ranges ra ON ra.id = r.slot + 1
ORDER BY r.slot;
```

**Time series with label:**
```sql
SELECT r.time, r.analog_value, ra.id_label
FROM readings r
LEFT JOIN ranges ra ON ra.id = r.slot + 1
WHERE r.slot = 0 AND $__timeFilter
ORDER BY r.time;
```

**Heatmap with labels:**
```sql
SELECT r.time, r.slot, r.analog_value, ra.id_label
FROM readings r
LEFT JOIN ranges ra ON ra.id = r.slot + 1
WHERE $__timeFilter
ORDER BY r.time;
```

## Configuration (.env)

| Variable | Description |
|----------|-------------|
| `DB_DSN` | PostgreSQL connection string (required) |
| `MQTT_HOST` | MQTT broker host |
| `MQTT_PORT` | MQTT broker port |
| `MQTT_TOPIC` | Topic to subscribe |
| `BATCH_SIZE` | Rows per batch insert |
| `BATCH_TIMEOUT_MS` | Max time before flush |
| `LOG_LEVEL` | DEBUG, INFO, WARNING, ERROR |