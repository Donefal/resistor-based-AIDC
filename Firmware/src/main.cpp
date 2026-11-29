// main.cpp: resistance-based AIDC test rig, ID scan + MQTT
// ESP32 DevKit V1, Arduino framework, 74HC4067 + MCP6002 buffer

#include <Arduino.h>
#include <Preferences.h>
#include <math.h>
#include <WiFi.h>
#include <PubSubClient.h>


/*
  Make secrets.h files in src/
  ```
    #pragma once
    #define WIFI_SSID  "ssid"
    #define WIFI_PASS  "pass"
    #define MQTT_HOST  "192.168.1.10"     // laptop running Mosquitto, for example
    #define MQTT_PORT  1883
    #define MQTT_TOPIC "topic/subtopic"
  ```
*/
#include "secrets.h"

// ---------------- pin map (from the KiCad schematic) ----------------
constexpr uint8_t PIN_S0  = 18;   // 74HC4067 S0 (schematic net S4)
constexpr uint8_t PIN_S1  = 19;   // 74HC4067 S1 (schematic net S3)
constexpr uint8_t PIN_S2  = 21;   // 74HC4067 S2 (schematic net S2)
constexpr uint8_t PIN_S3  = 22;   // 74HC4067 S3 (schematic net S1)
constexpr uint8_t PIN_ADC = 32;   // ADC1_CH4, buffered node (net ADC)

// ---------------- measurement settings: keep fixed for the whole experiment ----------------
constexpr uint8_t  N_CH       = 16;     // IDs on channels C0..C15
constexpr uint8_t  N_ENTRY    = N_CH + 1;
constexpr uint8_t  EMPTY_IDX  = N_CH;   // entry 16 = empty slot
constexpr uint16_t SAMPLES    = 16;     // ADC samples averaged per reading
constexpr uint16_t SETTLE_US  = 100;    // wait after switching the mux channel
constexpr uint16_t CAL_READS  = 200;    // averaged readings per entry during calibration
constexpr float    K_SIGMA    = 4.0f;   // reject a reading if |x - mean| > K * sigma

// ---------------- publishing ----------------
constexpr uint16_t PUBLISH_EVERY = 10;    // publish every 10th scan
constexpr bool     SERIAL_LOG    = true;  // set false if the serial log is not needed

struct Cal {
  float mean[N_ENTRY];    // averaged ADC counts (0..4095)
  float sigma[N_ENTRY];   // std dev of the averaged readings
  float lo[N_ENTRY];      // analog_val_min (counts)
  float hi[N_ENTRY];      // analog_val_max (counts)
  bool  valid;
};

Cal cal;
Preferences prefs;
WiFiClient   espClient;
PubSubClient mqtt(espClient);

bool     logging    = true;
uint16_t scanCount  = 0;
uint32_t lastNetTry = 0;

// ---------------- mux and ADC ----------------
void selectChannel(uint8_t ch) {
  digitalWrite(PIN_S0, ch & 0x1);
  digitalWrite(PIN_S1, (ch >> 1) & 0x1);
  digitalWrite(PIN_S2, (ch >> 2) & 0x1);
  digitalWrite(PIN_S3, (ch >> 3) & 0x1);
}

// Switch to a channel, let it settle, then average SAMPLES raw ADC counts
float readAveraged(uint8_t ch) {
  selectChannel(ch);
  delayMicroseconds(SETTLE_US);
  analogRead(PIN_ADC);                  // discard the first sample after a switch
  uint32_t sum = 0;
  for (uint16_t i = 0; i < SAMPLES; i++) sum += analogRead(PIN_ADC);
  return (float)sum / SAMPLES;
}

// ---------------- calibration ----------------
void calibrateEntry(uint8_t ch, uint8_t entry) {
  double s = 0, ss = 0;
  for (uint16_t i = 0; i < CAL_READS; i++) {
    double x = readAveraged(ch);
    s += x;
    ss += x * x;
  }
  double m   = s / CAL_READS;
  double var = (ss - CAL_READS * m * m) / (CAL_READS - 1);
  cal.mean[entry]  = (float)m;
  cal.sigma[entry] = (float)sqrt(var > 0 ? var : 0);
}

// Midpoint thresholds between neighbouring entries, sorted by mean
void buildTable() {
  uint8_t order[N_ENTRY];
  for (uint8_t i = 0; i < N_ENTRY; i++) order[i] = i;
  for (uint8_t i = 1; i < N_ENTRY; i++) {          // insertion sort, ascending mean
    uint8_t key = order[i];
    int8_t  j   = i - 1;
    while (j >= 0 && cal.mean[order[j]] > cal.mean[key]) {
      order[j + 1] = order[j];
      j--;
    }
    order[j + 1] = key;
  }
  for (uint8_t j = 0; j < N_ENTRY; j++) {
    uint8_t e = order[j];
    cal.lo[e] = (j == 0)           ? 0.0f    : 0.5f * (cal.mean[order[j - 1]] + cal.mean[e]);
    cal.hi[e] = (j == N_ENTRY - 1) ? 4095.0f : 0.5f * (cal.mean[e] + cal.mean[order[j + 1]]);
  }
}

String entryName(uint8_t e) {
  return (e == EMPTY_IDX) ? String("EMPTY") : String("ID") + String(e + 1);
}

void printCal() {
  Serial.println("entry,name,mean,sigma,lo,hi");
  for (uint8_t e = 0; e < N_ENTRY; e++) {
    Serial.printf("%u,%s,%.1f,%.1f,%.1f,%.1f\n", e, entryName(e).c_str(),
                  cal.mean[e], cal.sigma[e], cal.lo[e], cal.hi[e]);
  }
  bool ok = true;
  for (uint8_t a = 0; a < N_ENTRY; a++) {
    for (uint8_t b = a + 1; b < N_ENTRY; b++) {
      float gap  = fabsf(cal.mean[a] - cal.mean[b]);
      float need = K_SIGMA * (cal.sigma[a] + cal.sigma[b]);
      if (gap < need) {
        ok = false;
        Serial.printf("WARN %s and %s too close: gap %.1f < %.1f counts\n",
                      entryName(a).c_str(), entryName(b).c_str(), gap, need);
      }
    }
  }
  if (ok) Serial.println("separation OK");
}

void saveCal();

void calibrateAll() {
  Serial.println("Calibrating ID1..ID16 (all resistors plugged in)...");
  for (uint8_t ch = 0; ch < N_CH; ch++) {
    calibrateEntry(ch, ch);
    Serial.printf("  ID%u done\n", ch + 1);
  }
  buildTable();
  cal.valid = true;
  saveCal();
  printCal();
  Serial.println("Now unplug ONE resistor and run: e <ID number>");
}

void calibrateEmpty(uint8_t id) {
  calibrateEntry(id - 1, EMPTY_IDX);
  buildTable();
  saveCal();
  printCal();
}

// classify one averaged reading: 0 = empty, 1..16 = ID, -1 = unknown
int8_t classify(float x) {
  for (uint8_t e = 0; e < N_ENTRY; e++) {
    if (x >= cal.lo[e] && x < cal.hi[e]) {
      if (e == EMPTY_IDX) return 0;
      if (fabsf(x - cal.mean[e]) > K_SIGMA * max(cal.sigma[e], 1.0f)) return -1;
      return (int8_t)(e + 1);
    }
  }
  return -1;
}

// ---------------- persistence ----------------
bool loadCal() {
  prefs.begin("idcal", true);
  bool ok = prefs.getBytesLength("cal") == sizeof(Cal)
         && prefs.getBytes("cal", &cal, sizeof(Cal)) == sizeof(Cal);
  prefs.end();
  return ok && cal.valid;
}

void saveCal() {
  prefs.begin("idcal", false);
  prefs.putBytes("cal", &cal, sizeof(Cal));
  prefs.end();
}

void clearCal() {
  prefs.begin("idcal", false);
  prefs.clear();
  prefs.end();
  cal = Cal{};
}

// ---------------- serial commands ----------------
void printHelp() {
  Serial.println("Commands:");
  Serial.println("  c       calibrate all 16 IDs (all resistors plugged in)");
  Serial.println("  e <n>   calibrate EMPTY using channel of ID n (unplug that resistor first)");
  Serial.println("  p       print calibration table");
  Serial.println("  s       toggle logging");
  Serial.println("  x       erase calibration");
}

void printHeader() {
  Serial.print("ms,scan_us");
  for (uint8_t ch = 0; ch < N_CH; ch++) Serial.printf(",raw%u", ch + 1);
  for (uint8_t ch = 0; ch < N_CH; ch++) Serial.printf(",id%u", ch + 1);
  Serial.println();
}

void handleCommand(String s) {
  s.trim();
  if (s.length() == 0) return;
  char c = s.charAt(0);
  if (c == 'c') {
    calibrateAll();
  } else if (c == 'e') {
    String arg = s.substring(1);
    arg.trim();
    int n = arg.toInt();
    if (n >= 1 && n <= N_CH) calibrateEmpty((uint8_t)n);
    else Serial.println("usage: e <1..16>");
  } else if (c == 'p') {
    if (cal.valid) printCal();
    else Serial.println("not calibrated");
  } else if (c == 's') {
    logging = !logging;
    Serial.printf("logging %s\n", logging ? "on" : "off");
  } else if (c == 'x') {
    clearCal();
    Serial.println("calibration erased");
  } else {
    printHelp();
  }
}

// ---------------- network ----------------
void ensureNetwork() {
  if (WiFi.status() == WL_CONNECTED && mqtt.connected()) return;
  uint32_t now = millis();

  if (now - lastNetTry < 5000) return;          // retry every 5 s, never block the scan
  lastNetTry = now;

  if (WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    return;                                      // WiFi connects on its own; check next retry
  }

  String clientId = "aidc-rig-" + String((uint32_t)ESP.getEfuseMac(), HEX);

  if (mqtt.connect(clientId.c_str())) {
    Serial.println("mqtt connected");
  } else {
    Serial.printf("mqtt failed, state=%d\n", mqtt.state());
  }
}

void publishScan(const float* raw, const int8_t* id, uint32_t scanUs) {
  if (!mqtt.connected()) return;

  char buf[512];
  int n = snprintf(buf, sizeof(buf), "{\"ms\":%lu,\"scan_us\":%lu,\"raw\":[",
                   millis(), scanUs);
  for (uint8_t ch = 0; ch < N_CH; ch++)
    n += snprintf(buf + n, sizeof(buf) - n, "%s%.1f", ch ? "," : "", raw[ch]);
  n += snprintf(buf + n, sizeof(buf) - n, "],\"id\":[");
  for (uint8_t ch = 0; ch < N_CH; ch++)
    n += snprintf(buf + n, sizeof(buf) - n, "%s%d", ch ? "," : "", id[ch]);
  snprintf(buf + n, sizeof(buf) - n, "]}");

  mqtt.publish(MQTT_TOPIC, buf);
}

// ---------------- setup / loop ----------------
void setup() {
  Serial.begin(921600);
  delay(200);

  pinMode(PIN_S0, OUTPUT);
  pinMode(PIN_S1, OUTPUT);
  pinMode(PIN_S2, OUTPUT);
  pinMode(PIN_S3, OUTPUT);

  analogReadResolution(12);
  analogSetPinAttenuation(PIN_ADC, ADC_11db);   // 11 dB: accurate ~150-2450 mV
                                                 // (on newer cores, ADC_12db is the same setting)

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(512);                      // default 256 bytes is too small for a scan

  cal = Cal{};
  if (loadCal()) {
    Serial.println("calibration loaded");
    printCal();
  } else {
    Serial.println("no calibration: run 'c', then 'e <n>'");
  }
  printHelp();
  printHeader();
}

void loop() {
  mqtt.loop();
  ensureNetwork(); // memastikan koneksi ke MQTT dan WiFi berjalan dengan baik

  if (Serial.available()) handleCommand(Serial.readStringUntil('\n'));

  if (!cal.valid || !logging) {
    delay(20);
    return;
  }

  // one full scan: 16 averaged readings, classified
  float  raw[N_CH];
  int8_t id[N_CH];
  uint32_t t0 = micros();

  for (uint8_t ch = 0; ch < N_CH; ch++) raw[ch] = readAveraged(ch);
  uint32_t scanUs = micros() - t0;

  for (uint8_t ch = 0; ch < N_CH; ch++) id[ch] = classify(raw[ch]);

  if (SERIAL_LOG) {
    Serial.printf("%lu,%lu", millis(), scanUs);
    for (uint8_t ch = 0; ch < N_CH; ch++) Serial.printf(",%.1f", raw[ch]);
    for (uint8_t ch = 0; ch < N_CH; ch++) Serial.printf(",%d", id[ch]);
    Serial.println();
  }

  if (++scanCount % PUBLISH_EVERY == 0) publishScan(raw, id, scanUs);
}