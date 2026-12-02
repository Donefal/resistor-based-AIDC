// main.cpp: 16-channel ADC scanner → MQTT
// ESP32 DevKit V1, Arduino framework, 74HC4067 (direct drive, no buffer)
// Per-channel 100k pull-downs, 100nF C_adc on ADC pin
// Don't forget to set WiFi to 2.4 GHz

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
constexpr uint16_t SETTLE_US    = 15000;    // µs after mux switch (15ms for 100nF C_adc)
constexpr uint8_t  DISCARD      = 3;        // samples to discard after mux switch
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
  for (uint8_t i = 0; i < DISCARD; i++) analogRead(PIN_ADC);  // discard
  uint32_t sum = 0;
  for (uint16_t i = 0; i < SAMPLES; i++) sum += analogRead(PIN_ADC);
  return (uint16_t)(sum / SAMPLES);
}

// Diagnostic: verify mux control lines toggle correctly
void testMuxSwitching() {
  Serial.println("[DIAG] Mux switching test:");
  for (uint8_t ch = 0; ch < N_CH; ch++) {
    selectChannel(ch);
    delayMicroseconds(10);
    uint8_t s0 = digitalRead(PIN_S0);
    uint8_t s1 = digitalRead(PIN_S1);
    uint8_t s2 = digitalRead(PIN_S2);
    uint8_t s3 = digitalRead(PIN_S3);
    Serial.printf("  Ch %2d: S3=%d S2=%d S1=%d S0=%d %s\n",
      ch, s3, s2, s1, s0, (s0 == (ch&1) && s1==((ch>>1)&1) && s2==((ch>>2)&1) && s3==((ch>>3)&1)) ? "OK" : "MISMATCH");
  }
  Serial.println("[DIAG] Mux switching test complete");
}

// ---------------- network ----------------
void ensureNetwork() {
  if (WiFi.status() == WL_CONNECTED && mqtt.connected()) return;

  uint32_t now = millis();
  if (now - lastNetTry < 5000) return;  // retry every 5 s
  lastNetTry = now;

  if (WiFi.status() != WL_CONNECTED) {
    Serial.print("[WiFi] Disconnected. Reconnecting to ");
    Serial.println(WIFI_SSID);
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    return;  // WiFi connects async; check next retry
  }

  // WiFi connected, check MQTT
  if (!mqtt.connected()) {
    char clientId[32];
    snprintf(clientId, sizeof(clientId), "aidc-rig-%08lX", (uint32_t)ESP.getEfuseMac());
    Serial.print("[MQTT] Connecting as ");
    Serial.println(clientId);
    if (mqtt.connect(clientId)) {
      Serial.println("[MQTT] Connected!");
    } else {
      Serial.printf("[MQTT] Connection failed, rc=%d. Retry in 5s\n", mqtt.state());
    }
  }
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

  bool ok = mqtt.publish(MQTT_TOPIC, buf);
  if (ok) {
    Serial.printf("[MQTT] Published to %s: %s\n", MQTT_TOPIC, buf);
  } else {
    Serial.println("[MQTT] Publish failed!");
  }
}

// ---------------- setup / loop ----------------
void setup() {
  Serial.begin(115200);
  delay(100);  // allow serial to stabilize
  Serial.println("\n=== AIDC Resistor Scanner Starting ===");
  Serial.printf("MQTT Host: %s:%d\n", MQTT_HOST, MQTT_PORT);
  Serial.printf("MQTT Topic: %s\n", MQTT_TOPIC);
  Serial.printf("WiFi SSID: %s\n", WIFI_SSID);

  pinMode(PIN_S0, OUTPUT);
  pinMode(PIN_S1, OUTPUT);
  pinMode(PIN_S2, OUTPUT);
  pinMode(PIN_S3, OUTPUT);

  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);  // Global — more reliable than per-pin

  // Diagnostic: verify ADC pin not floating (mux EN=HIGH, all channels Hi-Z)
  Serial.println("[DIAG] ADC baseline (mux EN=HIGH, all channels Hi-Z):");
  for (int i = 0; i < 10; i++) {
    uint16_t v = analogRead(PIN_ADC);
    Serial.printf("  %d: %u (%.3fV)\n", i, v, v * 3.3 / 4095.0);
    delay(50);
  }

  // Diagnostic: verify mux switching
  testMuxSwitching();

  WiFi.mode(WIFI_STA);
  Serial.print("[WiFi] Connecting to ");
  Serial.println(WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(MQTT_BUFFER);
}

void loop() {
  mqtt.loop();

  // Check and report WiFi status changes
  static wl_status_t lastWiFiStatus = WL_IDLE_STATUS;
  wl_status_t currentWiFiStatus = WiFi.status();
  if (currentWiFiStatus != lastWiFiStatus) {
    switch (currentWiFiStatus) {
      case WL_CONNECTED:
        Serial.printf("[WiFi] Connected! IP: %s, RSSI: %d dBm\n", 
                      WiFi.localIP().toString().c_str(), WiFi.RSSI());
        break;
      case WL_DISCONNECTED:
        Serial.println("[WiFi] Disconnected");
        break;
      case WL_CONNECT_FAILED:
        Serial.println("[WiFi] Connection failed");
        break;
      case WL_CONNECTION_LOST:
        Serial.println("[WiFi] Connection lost");
        break;
      case WL_NO_SSID_AVAIL:
        Serial.println("[WiFi] SSID not available");
        break;
      default:
        Serial.printf("[WiFi] Status changed: %d\n", currentWiFiStatus);
    }
    lastWiFiStatus = currentWiFiStatus;
  }

  // Check and report MQTT connection status
  static bool lastMqttConnected = false;
  bool currentMqttConnected = mqtt.connected();
  if (currentMqttConnected != lastMqttConnected) {
    if (currentMqttConnected) {
      Serial.println("[MQTT] Connected");
    } else {
      Serial.printf("[MQTT] Disconnected (state: %d)\n", mqtt.state());
    }
    lastMqttConnected = currentMqttConnected;
  }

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

  // Print scan values to serial for debugging
  Serial.printf("[SCAN] Scan took %lu us | Values: ", scanUs);
  for (uint8_t ch = 0; ch < N_CH; ch++) {
    Serial.print(raw[ch]);
    if (ch < N_CH - 1) Serial.print(", ");
  }
  Serial.println();

  publishScan(raw, scanUs);
}