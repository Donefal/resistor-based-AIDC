import csv
import re

# File paths (update these to match your actual filenames)
input_file = "device-monitor-261220-143254.log" # TODO Change this to the actual log file name
output_file = "scan_data1.csv"

# Regex pattern to match the [SCAN] line (handles missing '[' just in case)
# Group 1: Time (us)
# Group 2: Temp (C)
# Group 3: Comma-separated values
pattern = re.compile(
    r"\[?SCAN\]\s+Scan took\s+(\d+)\s+us\s*\|\s*Temp:\s*([\d.-]+)\s*C\s*\|\s*Values:\s*(.+)"
)

rows = []

with open(input_file, "r", encoding="utf-8") as f:
  for line in f:
    match = pattern.search(line)
    if match:
      time_us = match.group(1)
      temp_c = match.group(2)
      # Split the values by comma and strip any extra whitespace
      values = [val.strip() for val in match.group(3).split(",")]

      # Combine into a single row and store
      rows.append([time_us, temp_c] + values)

# Create headers: Time, Temp, Val1, Val2, ... Val16
headers = ["Time", "Temp"] + [f"Val{i}" for i in range(1, 17)]

# Write to CSV
with open(output_file, "w", newline="", encoding="utf-8") as f:
  writer = csv.writer(f)
  writer.writerow(headers)
  writer.writerows(rows)

print(f"Successfully extracted {len(rows)} rows into '{output_file}'.")