// main.cpp: minimal 16-channel ADC scanner → MQTT
// ESP32 DevKit V1, Arduino framework, 74HC4067 + MCP6002 buffer

#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>

#include "secrets.h"

// ---------------- pin map ----------------
constexpr uint8_t PIN_S0  = 18;   // 74HC4067 S0
constexpr uint8_t PIN_S1  = 19;   // 74HC4067 S1
constexpr uint8_t PIN_S2  = 21;   // 74HC4067 S2
constexpr uint8_t PIN_S3  = 22;   // 74HC4067 S3
constexpr uint8_t PIN_ADC = 32;   // ADC1_CH4, buffered node

// ---------------- measurement settings ----------------
constexpr uint8_t  N_CH         = 16;
constexpr uint16_t SAMPLES      = 8;        // averaged per channel
constexpr uint16_t SETTLE_US    = 50;       // µs after mux switch
constexpr uint32_t SCAN_INTERVAL_MS = 1000; // 1 Hz
constexpr uint16_t MQTT_BUFFER  = 512;      // PubSubClient buffer

// ---------------- globals ----------------
WiFiClient   espClient;
PubSubClient mqtt(espClient);
uint32_t lastScan = 0;
uint32_t lastNetTry = 0;
bool scanning = true;

// ---------------- mux & ADC ----------------
inline void selectChannel(uint8_t ch) {
  digitalWrite(PIN_S0, ch & 0x1);
  digitalWrite(PIN_S1, (ch >> 1) & 0x1);
  digitalWrite(PIN_S2, (ch >> 2) & 0x1);
  digitalWrite(PIN_S3, (ch >> 3) & 0x1);
}

uint16_t readChannel(uint8_t ch) {
  selectChannel(ch);
  delayMicroseconds(SETTLE_US);
  analogRead(PIN_ADC);                  // discard first sample after switch
  uint32_t sum = 0;
  for (uint16_t i = 0; i < SAMPLES; i++) sum += analogRead(PIN_ADC);
  return (uint16_t)(sum / SAMPLES);
}

// ---------------- network ----------------
void ensureNetwork() {
  if (WiFi.status() == WL_CONNECTED && mqtt.connected()) return;

  uint32_t now = millis();
  if (now - lastNetTry < 5000) return;  // retry every 5 s
  lastNetTry = now;

  if (WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    return;  // WiFi connects async; check next retry
  }

  char clientId[32];
  snprintf(clientId, sizeof(clientId), "aidc-rig-%08lX", (uint32_t)ESP.getEfuseMac());

  if (mqtt.connect(clientId)) {
    // connected
  }
  // else: will retry in 5 s
}

// ---------------- MQTT publish ----------------
void publishScan(const uint16_t* raw, uint32_t scanUs) {
  if (!mqtt.connected()) return;

  char buf[MQTT_BUFFER];
  int n = snprintf(buf, sizeof(buf), "{\"ms\":%lu,\"scan_us\":%lu,\"raw\":[", millis(), scanUs);
  for (uint8_t ch = 0; ch < N_CH; ch++) {
    int rem = sizeof(buf) - n;
    if (rem <= 0) break;
    n += snprintf(buf + n, rem, "%s%u", ch ? "," : "", raw[ch]);
  }
  snprintf(buf + n, sizeof(buf) - n, "]}");

  mqtt.publish(MQTT_TOPIC, buf);
}

// ---------------- setup / loop ----------------
void setup() {
  pinMode(PIN_S0, OUTPUT);
  pinMode(PIN_S1, OUTPUT);
  pinMode(PIN_S2, OUTPUT);
  pinMode(PIN_S3, OUTPUT);

  analogReadResolution(12);
  analogSetPinAttenuation(PIN_ADC, ADC_11db);  // ~150–2450 mV linear

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(MQTT_BUFFER);
}

void loop() {
  mqtt.loop();
  ensureNetwork();

  if (!scanning) {
    delay(100);
    return;
  }

  uint32_t now = millis();
  if (now - lastScan < SCAN_INTERVAL_MS) return;
  lastScan = now;

  uint16_t raw[N_CH];
  uint32_t t0 = micros();
  for (uint8_t ch = 0; ch < N_CH; ch++) raw[ch] = readChannel(ch);
  uint32_t scanUs = micros() - t0;

  publishScan(raw, scanUs);
}