# Ranges table
A table to pull `id_label` based on the value of readings (using `BETWEEN`).

```sql
-- public.ranges definition

-- Drop table

-- DROP TABLE public.ranges;

CREATE TABLE public.ranges (
	id serial4 NOT NULL,
	id_label varchar(50) NOT NULL,
	analog_min int4 NOT NULL,
	analog_max int4 NOT NULL,
	CONSTRAINT ranges_analog_max_not_null NOT NULL analog_max,
	CONSTRAINT ranges_analog_min_not_null NOT NULL analog_min,
	CONSTRAINT ranges_id_not_null NOT NULL id,
	CONSTRAINT ranges_id_value_not_null NOT NULL id_label,
	CONSTRAINT ranges_pkey PRIMARY KEY (id)
);
CREATE INDEX idx_ranges_lookup ON public.ranges USING btree (analog_min, analog_max);
```

# Readings Tables
Each reading has 16 slot value, which each will be converted into their own record in this tables. So one reading  16 value --> 16 record flushed into `readings` table.
```sql
-- public.readings definition

-- Drop table

-- DROP TABLE public.readings;

CREATE TABLE public.readings (
	"time" timestamptz DEFAULT now() NOT NULL,
	slot int2 NOT NULL,
	analog_value int4 NOT NULL,
	id bigserial NOT NULL,
	scan_us int4 NULL,
	device_ms int8 NULL,
	CONSTRAINT sensor_readings_analog_value_check CHECK (((analog_value >= 0) AND (analog_value <= 4095))),
	CONSTRAINT sensor_readings_analog_value_not_null NOT NULL analog_value,
	CONSTRAINT sensor_readings_id_not_null NOT NULL id,
	CONSTRAINT sensor_readings_pin_not_null NOT NULL slot,
	CONSTRAINT sensor_readings_pk PRIMARY KEY (id),
	CONSTRAINT sensor_readings_slot_check CHECK (((slot >= 0) AND (slot <= 15))),
	CONSTRAINT sensor_readings_time_not_null NOT NULL "time"
);
CREATE INDEX idx_readings_slot ON public.readings USING btree (slot);
CREATE INDEX idx_readings_time ON public.readings USING btree ("time");
CREATE INDEX idx_sensor_readings_slot_time ON public.readings USING btree (slot, "time" DESC);
```