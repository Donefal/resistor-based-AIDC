# AGENTS.md

## Repo shape
- Firmware is one PlatformIO env: `esp32doit-devkit-v1` in `Firmware/platformio.ini`. The only source is `Firmware/src/main.cpp` plus `Firmware/src/secrets.h`; entrypoint is `setup()`/`loop()`.
- There are no CI workflows, pre-commit hooks, lockfiles, task runners, or real tests. `Firmware/test/`, `include/`, and `lib/` contain only PlatformIO boilerplate READMEs. Don't hunt for a test suite or lint/typecheck commands.

## Build / verify
- From `Firmware/`, run: `& "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe" run -e esp32doit-devkit-v1`. `platformio` is not on PATH here. This build is the only available verification step.

## Runtime gotchas
- Serial commands are the only UI: `c`, `e <1..16>`, `p`, `s`, `x`. `s` stops scanning **and** MQTT publishing, not just the CSV log; `SERIAL_LOG` is a separate compile-time switch for serial output.
- Calibration order matters: run `c` with all 16 resistors plugged, then `e <n>` with one resistor unplugged. Running `e` before `c` leaves `cal.valid` false, so the device will not scan even though a table is saved.
- Calibration is persisted as a raw `Cal` struct blob in NVS (`idcal` / `cal`) with no version or CRC. Changing that struct's layout makes stored data unsafe; treat existing NVS as incompatible when editing it.
- Published `id` values: `-1` = unknown, `0` = empty slot, `1..16` = ID. Scans are published every 10th scan to the topic in `secrets.h`.

## Hardware mapping
- GPIOs 18/19/21/22 drive the 74HC4067 select pins S0/S1/S2/S3, but the schematic nets are named S4/S3/S2/S1 respectively. The pin constants intentionally follow the mux pins, not the schematic net names; don't "fix" those comments.
- ADC is GPIO32 (ADC1, 12-bit). GPIO32 is used deliberately because ADC2 is unusable while WiFi is active.

## Repo hygiene
- `Firmware/.gitignore` excludes only `.pio` and `.vscode`. `src/secrets.h` is not excluded, so filling it with real credentials and running `git add .` would commit them.
