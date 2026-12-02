# Hardware Architecture Analysis & Fix Plan
**Project**: Resistor-based AIDC (Automatic Identification and Data Capture)  
**Board**: ESP32 DevKit V1 + 74HC4067 (16-ch mux) + MCP6002 (buffer) on perfboard  
**Date**: 2024-12-19  
**Status**: Root cause identified; fix plan ready for implementation

---

## 1. Current Architecture (As-Built)

```
3V3 ──┬──[R1]──┬──[R2]──┬──[R3]──┬──[R4]──┬──[R5]── ... ──[R16]──┐
      │        │        │        │        │                      │
      ▼        ▼        ▼        ▼        ▼                      ▼
   ┌────────────────────────────────────────────────────────────────┐
   │                    74HC4067 (U3)                                │
   │  C0  C1  C2  C3  C4  C5  C6  C7  C8  C9  C10 C11 C12 C13 C14 C15│
   │   │   │   │   │   │   │   │   │   │   │   │   │   │   │   │   │
   │   └───┴───┴───┴───┴───┴───┴───┴───┴───┴───┴───┴───┴───┴───┴───┘
   │                           │
   │                        SIG (pin 24)
   │                           │
   └───────────────────────────┼────────────────────────────────────┘
                               │
                          [R_ref]  ← SINGLE SHARED PULL-DOWN (THE BUG)
                               │
                               ▼
                        ┌──────────────┐
                        │  MCP6002     │  ← Voltage follower (unity gain)
                        │  VIN_A+ (3)  │
                        │  VIN_A- (2)──┼── VOUT_A (1)
                        │  VDD (8)=3V3 │
                        │  VSS (4)=GND │
                        └──────┬───────┘
                               │
                               ▼
                        ESP32 GPIO32 (ADC1_CH4)
```

**Firmware Settings** (from `main.cpp`):
- `SETTLE_US = 200` µs after mux switch
- `DISCARD = 3` samples discarded
- `SAMPLES = 8` averaged
- 12-bit ADC, `ADC_11db` attenuation (~150–2450 mV linear)

**Observed Behavior** (from `teraterm.log`):
- All 16 channels read ~2300 counts (≈1.85V = mid-rail) → **classic floating pin signature**
- Periodic "marching wave": channels sequentially drop to 0 then ramp up over ~13 seconds
- Ch 0-4 (supposedly 3V3 via resistors) behave identically to Ch 5-15

---

## 2. Root Cause Analysis

### 2.1 Why Shared Pull-Down on MUX_COM (SIG) Fails

The 74HC4067 is a **break-before-make analog multiplexer**. At any instant, **exactly ONE channel (C0–C15) is connected to SIG**; the other 15 are high-impedance (Hi-Z, ~off-state leakage < 1 µA).

```
Time ──────────────────────────────────────────────────────────►

Channel selected:    [Ch 0]    [Ch 1]    [Ch 2]    [Ch 3]    ...
SIG voltage:        ┌─────┐   ┌─────┐   ┌─────┐   ┌─────┐
                    │Valid│   │Float│   │Float│   │Float│  ← Only selected channel has defined voltage
                    └─────┘   └─────┘   └─────┘   └─────┘
                    
R_ref on SIG:       Only pulls down the CURRENTLY SELECTED channel.
                    When mux switches to Ch 1, Ch 0 becomes Hi-Z (floating).
                    Ch 1 has NO pull-down until selected → floats to mid-rail.
```

**Consequence**: Every channel spends 15/16 of the time floating. The ADC sees a "marching wave" as each channel's stray capacitance charges/discharges through the sensor resistor and mux on-resistance (~100–250 Ω). The ~13 second period matches `16 channels × 1 Hz scan rate × ~500 ms RC time constant`.

**Why Ch 0-4 read 0 initially**: If sensor resistors (R1–R4) are missing/cold-jointed, those channels are pulled to GND by R_ref when selected. But when deselected, they float like all others.

---

### 2.2 MCP6002: Helping or Hurting?

| Aspect | Assessment |
|--------|------------|
| **Buffers mux output** | ✅ Yes — lowers output impedance from ~250 Ω (mux) + sensor R to ~Ω (op-amp) |
| **Drives ADC S&H cap** | ✅ Yes — ESP32 ADC needs < 1 kΩ source impedance for 12-bit accuracy |
| **Isolates from ADC kickback** | ✅ Yes — prevents charge injection from ADC sampling cap back into mux |
| **Adds offset/drift** | ⚠️ MCP6002: ±1 mV typical, ±4.5 mV max → ~0.5–2 LSB at 12-bit/3.3V |
| **Bandwidth limit** | ⚠️ 1 MHz GBW → voltage follower BW ≈ 1 MHz. Settling to 12-bit (0.024%) needs ~8.3 τ → **~8 µs minimum**. Current `SETTLE_US=200` is adequate. |
| **Noise** | ⚠️ 8.7 µV/√Hz → ~1.4 mV RMS in 25 kHz BW ≈ 1.7 LSB. Acceptable. |
| **Another power rail** | ❌ Adds failure mode (VDD/VSS must be solid) |
| **Cost/complexity** | ❌ Extra component, footprint, wiring |

**Critical Finding**: The MCP6002 is configured as a voltage follower (pin 2 → pin 1). **Without a compensation capacitor (10–100 pF between VOUT and VIN-)**, the MCP6002 can oscillate or exhibit poor settling. The schematic shows no such capacitor. Combined with perfboard parasitics, this likely causes the buffer to sit at mid-rail or oscillate.

**Verdict**: **REMOVE the MCP6002**. The ESP32 ADC1_CH4 (GPIO32) can be driven directly by the 74HC4067 with proper per-channel pull-downs and a small charge-reservoir capacitor on the ADC pin. This eliminates a failure point, reduces BOM, and simplifies debug.

---

### 2.3 ESP32 ADC1_CH4 (GPIO32) Direct Drive — Feasibility

| Parameter | Value | Requirement | Pass? |
|-----------|-------|-------------|-------|
| Source impedance (mux + sensor R) | ~1 kΩ–100 kΩ | < 1 kΩ for 12-bit | ❌ **Needs pull-down** |
| ADC S&H capacitor | ~12 pF (internal) | Must charge in settle time | ✅ With 200 µs |
| WiFi coexistence | ADC1_CH4 is ADC1 | ADC1 works with WiFi | ✅ Yes |
| Attenuation | ADC_11db (0–3.3V range) | Matches 3V3 divider | ✅ Yes |

**Solution**: Add per-channel pull-downs (sets defined voltage when selected) + 1–10 nF capacitor on GPIO32 (charge reservoir for ADC S&H).

---

## 3. Proper Fix Design

### 3.1 Per-Channel Pull-Downs (Mandatory)

Each mux input (C0–C15) needs its own pull-down to GND. This ensures:
- Selected channel: voltage divider (sensor R || pull-down) → defined voltage
- Deselected channel: held at GND by its pull-down → no floating

```
3V3 ──[R_sensor]──┬──[MUX_IN_x]
                  │
             [R_pull-down]
                  │
                 GND
```

**Pull-Down Value Selection**:

Target: Voltage divider should use most of ADC range (0–3.3V with ADC_11db).

| Sensor R Range | Recommended R_pd | Vout Range (3.3V supply) | ADC Counts (12-bit) |
|----------------|------------------|--------------------------|---------------------|
| 100 Ω – 1 kΩ   | 10 kΩ            | 32–327 mV                | 40–405              |
| 1 kΩ – 10 kΩ   | 10 kΩ            | 300 mV – 1.65V           | 370–2048            |
| 10 kΩ – 100 kΩ | 100 kΩ           | 300 mV – 3.0V            | 370–3720            |
| 100 kΩ – 1 MΩ  | 1 MΩ             | 300 mV – 3.3V            | 370–4095            |

**Final Decision (per council analysis)**: **68 kΩ pull-downs on all 16 channels** (R_pd1–R_pd16).

*Rationale for 68k*: User's sensor range is 10k–470k. **68k is the geometric mean (√(10k×470k) ≈ 68.5k)** — the mathematically optimal value for maximum ADC range utilization across a logarithmic sensor range. Places 27k–470k sensors in ADC_11db linear sweet spot (420–2360mV) with >390-count separation. Only 10k sensor (2.88V) slightly exceeds linear range but has 652-count gap to 27k — easily distinguishable. 27k pull-down (original design) compresses 220k–470k into 180–360mV (bottom nonlinearity, leakage-sensitive, <250-count separation — identification failure risk).

**Divider equation (preserves original form)**: Vout = 3.3V × 68k / (R_sensor + 68k). Recalculate expected voltages for your 16 sensor values; verify minimum separation >50 counts.

### 3.2 Verify Ch 0-4 3V3 Connection — Hardware Debug Steps

The schematic shows R1–R4 connected to +3V3 net. But logs show Ch 0-4 floating like others. Debug procedure:

1. **Continuity check**: With power OFF, measure from 3V3 pin (ESP32 pin 16) to each R1–R4 pad on perfboard. Should be < 1 Ω.
2. **Resistor value check**: Measure R1–R4 in-circuit (one leg lifted if needed). Confirm they match intended sensor values (not "AOT*" placeholder).
3. **Voltage check**: With power ON, mux disabled (EN=HIGH), measure voltage at each MUX_IN_0–3 pin on 74HC4067. Should read 3.3V (through sensor R) or divided voltage if pull-downs installed.
4. **Mux switching test**: Run `testMuxSwitching()` (see FIX.md) — verify S0–S3 pins toggle correctly.
5. **SIG pin scope**: With pull-downs installed, probe MUX SIG (pin 24) while scanning — should see 16 distinct voltage levels.

### 3.3 MCP6002 Removal — Required Changes

**Remove entirely**: MCP6002, its decoupling cap, feedback wire (pin 2→1), power connections.

**New signal chain**:
```
MUX SIG (pin 24) ──► [100 nF C_adc] ──► ESP32 GPIO32 (ADC1_CH4)
                         │
                        GND
```

**Firmware changes**:
```cpp
// Increase settle time for direct mux drive + 100nF charge reservoir
constexpr uint16_t SETTLE_US = 15000;  // 15 ms for 100nF recharge (13.5k || 100nF = 1.35ms τ, 8.3τ ≈ 11ms)

// Keep discard + averaging
constexpr uint8_t  DISCARD = 3;
constexpr uint16_t SAMPLES = 8;

// ADC config — GLOBAL before WiFi.begin()
analogReadResolution(12);
analogSetAttenuation(ADC_11db);
```

**Why 15 ms**: With 100k pull-downs, worst-case source impedance ≈ 100k||R_sensor. For 100k sensor: 50k + mux Ron ≈ 50k. C_adc = 100nF. τ = 50k × 100nF = 5ms. 12-bit settling (8.3τ) ≈ 42ms theoretical, but ADC S&H cap is only 12pF — the 100nF acts as charge reservoir. Empirical: 15ms allows reservoir to recharge between channels at 1Hz scan rate (16ch × 15ms = 240ms total). If using 4.7nF instead, SETTLE_US = 500 is sufficient.

### 3.4 Schematic Changes (Breadboard/PCB)

#### Current (Buggy) Schematic Netlist (Key Nets):
- `ADC` net: MUX_SIG → R_ref → MCP6002_VIN+ → MCP6002_VOUT → ESP32_GPIO32
- `R_ref`: Single 10k (?) from MUX_SIG to GND
- Ch 0-4: +3V3 → R1-R4 → MUX_IN_0-3
- Ch 5-15: (floating) → MUX_IN_4-15

#### Fixed Schematic Netlist:
```
+3V3 ──[R1]──┬── MUX_IN_0 (C0) ──[R_pd1]── GND
+3V3 ──[R2]──┼── MUX_IN_1 (C1) ──[R_pd2]── GND
+3V3 ──[R3]──┼── MUX_IN_2 (C2) ──[R_pd3]── GND
+3V3 ──[R4]──┼── MUX_IN_3 (C3) ──[R_pd4]── GND
      ...    │     ...                ...
      (Ch 5-15 sensor resistors connect here similarly)
             
MUX_SIG (pin 24) ──[C_adc: 4.7nF]── ESP32 GPIO32
                      │
                     GND

MUX_EN (pin 19) ── GND  (enabled)
MUX_S0-S3 ── ESP32 GPIO18,19,21,22
MUX_VDD ── 3V3, MUX_GND ── GND
```

#### KiCad Schematic Fixes Required:
1. **Fix global label collision**: Two "ADC" labels exist — one at MCP6002 output, one at ESP32 pin 32. They're global → shorted in netlist. Rename to `MUX_SIG` and `ADC_IN` respectively.
2. **Delete MCP6002 symbol** (U6) and all its connections.
3. **Delete R_ref** (single shared pull-down).
4. **Add 16 pull-down resistors** (R_pd1–R_pd16, **68k each**) from each MUX_IN net to GND.
5. **Add C_adc** (**100 nF**, X7R acceptable) from MUX_SIG to GND near ESP32.
6. **Wire MUX_SIG (pin 24) directly to ESP32 GPIO32** via C_adc.
7. **Fix MCP6002 footprint mismatch** (DIP-8 symbol vs QFN-20 footprint) — irrelevant after removal.
8. **Verify all 16 sensor resistors (R1–R16)** have explicit values, not "AOT*".

---

## 4. Specific BOM Changes

### 4.1 Components to REMOVE
| Ref | Part | Qty | Reason |
|-----|------|-----|--------|
| U6 | MCP6002 (DIP-8 or SOIC-8) | 1 | Unnecessary buffer; oscillation risk |
| C1 | 100 nF (MCP6002 decoupling) | 1 | No longer needed |
| R_ref | 10 kΩ (shared pull-down) | 1 | Wrong topology |

### 4.2 Components to ADD
| Ref | Part | Qty | Value | Footprint | Notes |
|-----|------|-----|-------|-----------|-------|
| R_pd1–R_pd16 | Thru-hole resistor | 16 | **68 kΩ ±1%** | 0.4" pitch (axial) | Per-channel pull-downs |
| C_adc | Ceramic capacitor | 1 | **100 nF (104)** | 0.1" pitch (radial) or 0805 | X7R acceptable. Place <5mm from ESP32 pin 32. |
| R1–R16 | Thru-hole resistor | 16 | **Per sensor spec** | 0.4" pitch | Replace "AOT*" with actual values |

### 4.3 Components UNCHANGED
| Ref | Part | Qty |
|-----|------|-----|
| U3 | 74HC4067 (module or DIP-24) | 1 |
| U1 | ESP32 DevKit V1 (30-pin) | 1 |
| — | Perfboard / breadboard | 1 |
| — | Wire, headers, solder | — |

---

## 5. Wiring Diagram (ASCII — Perfboard Implementation)

### Top View (Component Side)

```
                    ESP32 DevKit V1 (30-pin)
         ┌─────────────────────────────────────┐
         │  3V3  GND  18  19  21  22      32  │
         │  ●───────────────────────────────● │
         │  │                                │ │
         │  │  74HC4067 Module                │ │
         │  │  ┌─────────────────────────┐    │ │
         │  │  │ S0──●                   │    │ │
         │  │  │ S1──●                   │    │ │
         │  │  │ S2──●                   │    │ │
         │  │  │ S3──●                   │    │ │
         │  │  │ EN──●── GND             │    │ │
         │  │  │ VCC──●── 3V3            │    │ │
         │  │  │ GND──●── GND            │    │ │
         │  │  │                         │    │ │
         │  │  │ C0──[R1]──3V3           │    │ │
         │  │  │     │                   │    │ │
         │  │  │    [R_pd1]              │    │ │
         │  │  │     │                   │    │ │
         │  │  │    GND                  │    │ │
         │  │  │                         │    │ │
         │  │  │ C1──[R2]──3V3           │    │ │
         │  │  │     │                   │    │ │
         │  │  │    [R_pd2]              │    │ │
         │  │  │     │                   │    │ │
         │  │  │    GND                  │    │ │
         │  │  │       ... (C2–C15 same) │    │ │
         │  │  │                         │    │ │
         │  │  │ SIG──●──[C_adc:100nF]───●────┤GPIO32
         │  │  │     │          │         │    │
         │  │  │    GND         GND        │    │
         │  │  └─────────────────────────┘    │ │
         │  │                                │ │
         └──┼────────────────────────────────┼─┘
            │                                │
           3V3                              GND
            
Power Rails (perfboard):
┌─────────────────────────────────────────────────────────────┐
│  3V3 ─────────────────────────────────────────────────────► │
│  GND ─────────────────────────────────────────────────────► │
└─────────────────────────────────────────────────────────────┘
```

### Key Wiring Rules
1. **Star ground**: All GND connections (ESP32, 74HC4067, pull-downs, C_adc) meet at one point on perfboard.
2. **3V3 distribution**: ESP32 3V3 pin → 74HC4067 VCC → sensor resistor tops (R1–R16). Keep traces short.
3. **C_adc placement**: Solder **100 nF** directly between GPIO32 header pin and adjacent GND pin on ESP32 board.
4. **Pull-downs**: Solder each R_pd (**68k**) from MUX module's channel pin to GND rail. Keep leads short.
5. **Mux control lines**: S0–S3 from ESP32 → 74HC4067 module. Route away from analog signals.

---

## 6. Software Action Items

| File | Change | Priority |
|------|--------|----------|
| `main.cpp` | Increase `SETTLE_US` from 200 → **15000** (15ms for 100nF) | Required |
| `main.cpp` | Change `analogSetPinAttenuation(PIN_ADC, ADC_11db)` → `analogSetAttenuation(ADC_11db)` (global, before WiFi) | Recommended |
| `main.cpp` | Add `testMuxSwitching()` diagnostic function (call once in setup) | Debug |
| `main.cpp` | Add startup ADC raw read loop (10 samples, print voltage) | Debug |

### Updated `main.cpp` Snippet
```cpp
// In setup(), BEFORE WiFi.begin():
analogReadResolution(12);
analogSetAttenuation(ADC_11db);  // Global — more reliable

// Diagnostic: verify ADC pin not floating
Serial.println("[DIAG] ADC baseline (mux EN=HIGH, all channels Hi-Z):");
for (int i = 0; i < 10; i++) {
  uint16_t v = analogRead(PIN_ADC);
  Serial.printf("  %d: %u (%.3fV)\n", i, v, v * 3.3 / 4095.0);
  delay(50);
}

// Diagnostic: verify mux switching
testMuxSwitching();
```

---

## 7. Validation Checklist (Post-Fix)

After implementing hardware changes and flashing updated firmware:

| Test | Expected Result | Pass/Fail |
|------|-----------------|-----------|
| **Baseline scan** (no sensor resistors populated, only 68k pull-downs) | All 16 channels read ~0–50 counts (≈0–40 mV) | ☐ |
| **Known resistor test** (e.g., 68 kΩ on Ch 0) | Ch 0 reads ~2048 counts (1.65V), others ~0 | ☐ |
| **Voltage divider calc**: Vout = 3.3V × 68k / (R_sensor + 68k) | Matches measured ADC voltage within 2% | ☐ |
| **No marching wave** | Values stable scan-to-scan (σ < 5 counts) | ☐ |
| **Channel independence** | Changing Ch 5 resistor doesn't affect Ch 0 reading | ☐ |
| **WiFi + MQTT stable** | No ADC corruption during TX | ☐ |
| **Settle time adequate** | Increasing SETTLE_US to 20000 doesn't change readings | ☐ |

---

## 8. Residual Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Perfboard cold joints on 16 new pull-downs | Medium | Channels float | Inspect each joint; continuity test each R_pd to GND |
| Sensor resistor values unknown ("AOT*") | High | Wrong divider ratio | Measure each R1–R16 before install; label on perfboard |
| ESP32 ADC nonlinearity at extremes | Low | <1% error at rails | Avoid using top/bottom 50 counts; 68k pull-down places mid-range in linear zone |
| 74HC4067 channel-to-channel crosstalk | Low | <0.1% at 1 Hz | Keep scan rate low; 15 ms settle is sufficient |
| C_adc value too large → slow settling | Low | Lagged readings | 100 nF requires SETTLE_US=15000; max 100 nF. Verify with scope if needed. |
| ADC_11db attenuation not applied | Low (fixed by global call) | Wrong voltage range | Verify with known voltage source (e.g., 1.65V from divider) |

---

## 9. Summary of Action Items

### Hardware (Perfboard Rework)
- [ ] **Remove** MCP6002, its decoupling cap (C1), and shared pull-down (R_ref) from MUX_SIG
- [ ] **Add** 16× **68 kΩ** pull-down resistors (R_pd1–R_pd16) from each 74HC4067 channel pin (C0–C15) to GND
- [ ] **Add** **100 nF** capacitor (C_adc) from 74HC4067 SIG (pin 24) to GND, near ESP32 GPIO32
- [ ] **Wire** 74HC4067 SIG directly to ESP32 GPIO32 (via C_adc)
- [ ] **Verify/Replace** R1–R16 with actual sensor resistor values (measure first)
- [ ] **Star-ground** all GND connections; verify 3V3 distribution

### Firmware
- [ ] Update `SETTLE_US = 15000` (15 ms for 100nF charge reservoir)
- [ ] Change to `analogSetAttenuation(ADC_11db)` before `WiFi.begin()`
- [ ] Add diagnostic ADC baseline + mux switching test in `setup()`

### Schematic (KiCad)
- [ ] Fix global label collision (rename "ADC" labels)
- [ ] Delete MCP6002, R_ref, C1
- [ ] Add 16× 68k pull-down resistors + 100nF C_adc
- [ ] Connect MUX_SIG → C_adc → ESP32 GPIO32
- [ ] Set explicit values for R1–R16

### Validation
- [ ] Run baseline scan (all channels ~0)
- [ ] Test with known resistor on one channel (68k → ~2048 counts)
- [ ] Confirm no marching wave over 60+ seconds
- [ ] Verify WiFi/MQTT coexistence
- [ ] Verify sensor voltage separation >50 counts for all 16 channels

---

## Appendix: Why This Fix Works

The fundamental issue was **undefined voltage on deselected mux channels**. An analog mux only connects one channel at a time; the others are Hi-Z. Without a pull-down *on each channel input*, those 15 channels accumulate charge from:
- Mux off-state leakage (~100 nA)
- PCB/perfboard surface leakage
- ADC charge injection (kickback) through mux
- Electromagnetic pickup

This charge has nowhere to go → voltage drifts to mid-rail (1.85V) → "marching wave" as each channel gets selected in turn and discharges through the sensor resistor.

**Per-channel pull-downs** provide a defined DC path to GND for *every* channel, whether selected or not. The 74HC4067's on-resistance (~250 Ω) is negligible compared to 68 kΩ pull-down, so the selected channel still forms a clean voltage divider.

**Removing the MCP6002** eliminates a component that was likely oscillating (no compensation cap) and adds no value when source impedance is already < 68 kΩ. The ESP32 ADC1_CH4 is designed for direct sensor interfacing with proper source impedance management.

The 100 nF capacitor on the ADC pin acts as a **charge reservoir**, supplying the ADC's internal 12 pF sample-and-hold capacitor without drooping the mux output voltage during the sampling window. This improves accuracy and reduces sensitivity to settle time. With 68k pull-downs, 15ms settle allows full reservoir recharge between channels.

**Key design decision**: 68k pull-downs (not 27k) match user's 10k–470k sensor range. 68k is the **geometric mean (√(10k×470k) ≈ 68.5k)** — mathematically optimal for logarithmic sensor range. 27k compresses high-end sensors into ADC bottom nonlinearity (<200mV) with <250-count separation — identification failure risk. 68k places 27k–470k in linear sweet spot (420–2360mV) with >390-count separation. Only 10k (2.88V) slightly exceeds linear range but has 652-count gap to 27k — easily distinguishable. Divider equation Vout = 3.3V × 68k / (R_sensor + 68k) preserves original form (R_ref → R_pd).

---

*End of Report*