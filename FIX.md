# FIX.md — Resistor-Based AIDC Debugging Context

**Project**: Resistor-based AIDC (Automatic Identification and Data Capture)
**Board**: ESP32 DevKit V1 + 74HC4067 (16-ch mux) + MCP6002 (buffer) on perfboard
**Date**: 2024-11-30

---

## Problem Summary

**Symptom**: All 16 channels read **~2300 ADC counts (≈1.85V)** regardless of:
- Pull-down resistor connected or not
- Different test resistors in ID slot
- Any physical interaction with circuit

**Expected**: ADC values should vary with resistor values (voltage divider: 3.3V → test resistor → mux channel → pull-down → GND)

**Log excerpt** (teraterm.log):
```
[SCAN] Scan took 6723 us | Values: 2307, 2307, 2306, 2305, 2308, 2304, 2303, 2307, 2302, 2306, 2303, 2300, 2302, 2305, 2306, 2302
[SCAN] Scan took 6723 us | Values: 2303, 2305, 2305, 2306, 2307, 2305, 2307, 2154, 384, 0, 0, 0, 0, 0, 0, 11  <- touch-like events appear periodically
```

---

## Hardware Configuration

### Pin Mapping (from main.cpp)
| Signal | ESP32 Pin | Notes |
|--------|-----------|-------|
| Mux S0 | GPIO 18 | |
| Mux S1 | GPIO 19 | |
| Mux S2 | GPIO 21 | |
| Mux S3 | GPIO 22 | |
| ADC In | GPIO 32 (ADC1_CH4) | **Critical path** |

### ADC Settings (from main.cpp)
```cpp
analogReadResolution(12);                    // 12-bit (0-4095)
analogSetPinAttenuation(PIN_ADC, ADC_11db);  // ~150–2450 mV linear range
```

### Signal Chain (Schematic Intent)
```
[Test Resistor] → [Mux Channel C0-C15] → [Mux SIG/Pin 24] 
    → [MCP6002 VIN_A+/Pin 3] → [MCP6002 VOUT_A/Pin 1] 
    → [ESP32 GPIO32/Pin 32]
```
- Pull-down resistors on each mux channel input (to GND)
- MCP6002 configured as voltage follower (VIN_A- tied to VOUT_A)
- Mux EN (pin 19) → GND (enabled)
- MCP6002 VDD (pin 8) → 3.3V, VSS (pin 4) → GND

---

## Verified by User (2024-11-30)

✅ All solder connections continuity-checked  
✅ Mux EN pin grounded (0.0V)  
✅ MCP6002 VSS grounded (0.0V)  
✅ Mux SIG (pin 24) → MCP6002 pin 3 (VIN_A+) connected  
✅ MCP6002 pin 1 (VOUT_A) → ESP32 pin 32 connected  
✅ MCP6002 pin 2 (VIN_A-) → pin 1 (VOUT_A) for unity gain  
✅ 3.3V and GND rails solid  

**Despite all above: ADC still reads ~2300 on all channels**

---

## Schematic Issues Found (KiCad)

### 1. ADC Net Shorted to 3.3V (Critical)
- Two global labels named "ADC" exist in schematic
- One at (181.61, 49.53) connects via wires to +3.3V rail
- Since labels are global, **entire ADC net = 3.3V** in schematic
- **But user says physical board is wired correctly** — schematic ≠ reality

### 2. MCP6002 Footprint Mismatch
- Symbol: DIP-8
- Footprint assigned: `QFN-20-1EP_5x5mm_P0.65mm_EP3.35x3.35mm`
- If using actual DIP-8 chip on perfboard, pin mapping is wrong in PCB but irrelevant for hand-wired perfboard

### 3. Missing Explicit Wires in Schematic
- No wire shown between Mux SIG (pin 24) and MCP6002 pin 3
- No wire shown between MCP6002 pin 1 and ESP32 GPIO32
- Schematic incomplete but user confirms physical connections exist

---

## Root Cause Hypotheses (Ranked)

### 1. ESP32 ADC2 vs ADC1 Conflict ⚠️ **HIGH PROBABILITY**
**GPIO32 is ADC1_CH4** — this is correct for WiFi coexistence.

**BUT**: ESP32 ADC2 pins **cannot be used when WiFi is active**.
- ADC1 pins: GPIO 32-39 (except 32,33,34,35,36,39 are input-only)
- ADC2 pins: GPIO 0, 2, 4, 12-15, 25-27
- **GPIO32 is ADC1** ✓ — should work with WiFi

**However**: `analogSetPinAttenuation(PIN_ADC, ADC_11db)` on ADC1_CH4 **may not take effect** if:
- `analogReadResolution()` called after `analogSetPinAttenuation()`
- WiFi started before ADC config
- ESP32 Arduino core bug: attenuation sometimes ignored on ADC1_CH4

### 2. MCP6002 Not Powered / Oscillating
- Check: VDD (pin 8) = 3.3V, VSS (pin 4) = 0V **under load**
- Check: VIN_A- (pin 2) actually connected to VOUT_A (pin 1)
- **Oscillation**: Without feedback capacitor, MCP6002 can oscillate → output sits at mid-rail
- Fix: Add 10-100pF between VOUT_A and VIN_A- (compensation cap)

### 3. Mux Not Actually Switching
- S0-S3 pins: verify logic levels with multimeter/oscilloscope during scan
- EN pin: must be **solid LOW** (not floating, not 0.5V)
- If EN floats HIGH → all channels Hi-Z → buffer sees open input → floats to mid-rail

### 4. ADC Input Leakage / Floating
- If buffer output disconnected (high-Z), GPIO32 leakage pulls to ~1.85V
- 2300/4095 × 3.3V = 1.85V = exactly mid-rail → classic floating pin signature

### 5. `ADC_11db` Attenuation Issue
```cpp
// Current (may not work reliably on ESP32 Arduino)
analogSetPinAttenuation(PIN_ADC, ADC_11db);

// Try this instead (more reliable):
analogSetAttenuation(ADC_11db);  // Global, affects all ADC1 pins
```
**Changing to default (no attenuation / ADC_0db) will NOT fix it** — it only changes voltage range (0-1.1V vs 0-3.3V). The floating behavior persists.

### 6. Perfboard Parasitics
- "Solar bridges" (solder jumps) → cold joints, high resistance
- Flux residue → leakage paths
- Long unshielded wires → noise pickup

---

## Tests to Run (Next Session)

### A. Isolate Buffer Output
```cpp
// In setup(), after WiFi/MQTT init:
pinMode(32, INPUT);
for (int i = 0; i < 10; i++) {
  Serial.printf("Raw GPIO32: %d (%.3fV)\n", analogRead(32), analogRead(32) * 3.3 / 4095.0);
  delay(100);
}
// Disconnect MCP6002 pin 1 from ESP32 pin 32
// Measure MCP6002 pin 1 with multimeter while selecting different mux channels
// Should see voltage change if mux + pull-downs work
```

### B. Test Mux Without Buffer
```cpp
// Direct connect mux SIG (pin 24) → ESP32 GPIO32 (bypass MCP6002)
// Add 10k pull-down on GPIO32
// Scan channels — should see voltage divider values
```

### C. Verify Mux Switching
```cpp
void testMuxSwitching() {
  for (uint8_t ch = 0; ch < 16; ch++) {
    selectChannel(ch);
    delay(10);
    // Read S0-S3 pins back
    uint8_t s0 = digitalRead(18);
    uint8_t s1 = digitalRead(19);
    uint8_t s2 = digitalRead(21);
    uint8_t s3 = digitalRead(22);
    Serial.printf("Ch %2d: S3S2S1S0 = %d%d%d%d\n", ch, s3, s2, s1, s0);
  }
}
```

### D. Check MCP6002 Output Directly
- Multimeter on MCP6002 pin 1 (VOUT_A) while scanning
- Should track selected channel voltage
- If stuck at 1.85V → buffer not working or not powered

### E. Try Global Attenuation
```cpp
// In setup(), BEFORE WiFi.begin():
analogReadResolution(12);
analogSetAttenuation(ADC_11db);  // Global, more reliable than per-pin
// Then WiFi.begin()...
```

---

## Code Reference (main.cpp Key Sections)

```cpp
// ADC Config
constexpr uint8_t PIN_ADC = 32;
analogReadResolution(12);
analogSetPinAttenuation(PIN_ADC, ADC_11db);

// Mux Control
inline void selectChannel(uint8_t ch) {
  digitalWrite(PIN_S0, ch & 0x1);
  digitalWrite(PIN_S1, (ch >> 1) & 0x1);
  digitalWrite(PIN_S2, (ch >> 2) & 0x1);
  digitalWrite(PIN_S3, (ch >> 3) & 0x1);
}

// Read with averaging
uint16_t readChannel(uint8_t ch) {
  selectChannel(ch);
  delayMicroseconds(SETTLE_US);  // 50µs
  analogRead(PIN_ADC);           // discard first
  uint32_t sum = 0;
  for (uint16_t i = 0; i < SAMPLES; i++) sum += analogRead(PIN_ADC);  // SAMPLES=8
  return (uint16_t)(sum / SAMPLES);
}
```

---

## Files in Project

```
resistor-based-AIDC/
├── Firmware/
│   └── src/
│       ├── main.cpp          # ← Active firmware
│       ├── secrets.h         # WiFi/MQTT creds
│       └── secrets.h.example
├── Schematic/
│   └── Penguji AIDC Resistansi/
│       └── Penguji AIDC Resistansi.kicad_sch  # Has ADC net short bug
├── Bridge/                   # Unknown contents
├── teraterm.log              # Serial capture (shows 2300 baseline)
└── FIX.md                    # ← This file
```

---

## Next Steps Priority

1. **Measure MCP6002 pin 1 (output) with multimeter** during scan — is it moving?
2. **Bypass MCP6002**: Connect mux SIG directly to GPIO32 + 10k pull-down
3. **Verify mux S0-S3 logic levels** with multimeter during channel select
4. **Try `analogSetAttenuation(ADC_11db)` globally** before WiFi init
5. **Add compensation cap** (10-100pF) on MCP6002 feedback loop
6. **Reflow all "solar bridge" solder joints** on perfboard

---

## Notes for Continuation

- User confirmed physical wiring matches intent (not schematic)
- Periodic "touch events" in log (drop to 0 then ramp up) suggest **some channels work intermittently** — points to contact resistance in perfboard joints
- The consistent 2300 baseline = **floating ADC input** (mid-rail leakage)
- WiFi + MQTT working fine — ESP32 otherwise healthy

**Most likely fix**: MCP6002 oscillation or missing feedback connection (pin 2 ↔ pin 1), or cold joint on mux SIG → buffer input trace.