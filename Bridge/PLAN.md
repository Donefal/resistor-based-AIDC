# Python MQTT Bridge — Plan (Updated)

## Goal
Subscribe to `aidc/scan` → parse JSON → insert one row per channel into PostgreSQL.

---

## Architecture

```
ESP32 (publisher) ──MQTT QoS 0──► Bridge (subscriber) ──SQL INSERT──► PostgreSQL
```

---

## Tech Stack

| Component | Choice |
|-----------|--------|
| Language | Python 3.10+ |
| MQTT Client | `paho-mqtt` v2 (async callback) |
| Database | **PostgreSQL** (user-provided) |
| DB Access | **SQLAlchemy Core** (not ORM) — lightweight, explicit SQL |
| Config | `.env` + `python-dotenv` |
| Logging | `logging` stdlib (JSON-structured) |
| Async | `asyncio` |

---

## DSN Answer

**DSN = Data Source Name** — a connection string, not an ORM.

```
postgresql://USER:PASSWORD@HOST:PORT/DATABASE
# Example:
postgresql://aidc_user:secret@localhost:5432/aidc_db
```

**SQLAlchemy Core** uses DSN to create an `Engine` → `Connection` → execute raw SQL (or SQLAlchemy expression language). No ORM models, no sessions, no object mapping. Just parameterized `INSERT` statements.

**Why not ORM?** Overhead for 16 rows/sec. Core is faster, simpler, explicit.

---

## Database Schema (PostgreSQL)

```sql
CREATE TABLE readings (
    id              BIGSERIAL PRIMARY KEY,
    time            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    slot            SMALLINT NOT NULL CHECK (slot BETWEEN 0 AND 15),
    analog_value    INTEGER NOT NULL CHECK (analog_value BETWEEN 0 AND 4095),
    scan_us         INTEGER,
    device_ms       BIGINT
);

CREATE INDEX idx_readings_time ON readings(time);
CREATE INDEX idx_readings_slot ON readings(slot);
```

---

## Configuration (`.env`)

```ini
# MQTT
MQTT_HOST=broker.emqx.io
MQTT_PORT=1883
MQTT_TOPIC=aidc/scan
MQTT_CLIENT_ID=bridge-01
MQTT_USERNAME=
MQTT_PASSWORD=
MQTT_QOS=0

# PostgreSQL DSN
DB_DSN=postgresql://user:pass@host:5432/dbname

# Batch insert
BATCH_SIZE=100
BATCH_TIMEOUT_MS=500
```

---

## Data Flow

```python
# MQTT message (JSON)
{"ms":123456,"scan_us":842,"raw":[2048,1024,4095,0,...]}

# Parse → validate (Pydantic)
payload = ScanPayload(ms=123456, scan_us=842, raw=[...])

# Transform to rows
rows = [
    {"slot": 0, "analog_value": 2048, "scan_us": 842, "device_ms": 123456},
    {"slot": 1, "analog_value": 1024, "scan_us": 842, "device_ms": 123456},
    ...
]

# Batch insert (single transaction)
INSERT INTO readings (slot, analog_value, scan_us, device_ms)
VALUES (%s, %s, %s, %s), (%s, %s, %s, %s), ...
```

---

## File Structure

```
Bridge/
├── .env                    # gitignored, your credentials
├── .env.example            # template
├── requirements.txt
├── bridge.py               # main entry
├── config.py               # loads .env, validates
├── db.py                   # SQLAlchemy Engine, insert_batch()
├── mqtt_client.py          # async MQTT, reconnect, on_message
├── models.py               # Pydantic models for payload
└── README.md               # run instructions
```

---

## Error Handling

| Failure | Handling |
|---------|----------|
| MQTT disconnect | Exponential backoff (1s, 2s, 4s, max 30s) |
| DB unavailable | Queue in memory (max 10k rows), retry on reconnect |
| Malformed JSON | Log warning, skip |
| `raw` length ≠ 16 | Log warning, skip |
| `analog_value` out of range | Clamp to 0–4095, log |

---

## Implementation Steps

1. `requirements.txt` + `.env.example`
2. `config.py` — load & validate
3. `models.py` — Pydantic `ScanPayload`
4. `db.py` — SQLAlchemy Engine, `init_db()`, `insert_batch(rows)`
5. `mqtt_client.py` — async client, `on_message` → parse → queue
6. `bridge.py` — `asyncio.gather(mqtt_loop, db_flush_loop)`
7. Test against your PostgreSQL + EMQX broker

---

## Run

```bash
cd Bridge
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # edit with your DSN
python bridge.py
```

---

## Future Extensions

| Feature | Effort |
|---------|--------|
| Multiple devices (`aidc/+/scan`) | Add `device_id` column, parse from topic |
| Real-time dashboard | Add FastAPI + WebSocket |
| Partitioning / retention | `pg_partman` or native partitioning |
| Calibration lookup | Join `calibration` table at query time |

---

Ready to implement.