// FILCAST V2 - ESP32 Wi-Fi transport DEMO ONLY. Register SIM-ESP32 in dashboard
// with source SIMULASI. Numeric readings are synthetic; do not use for validation.
// Arduino ESP32 core: WiFi.h and HTTPClient.h are included.
#include <WiFi.h>
#include <HTTPClient.h>
#include <time.h>
#include <esp_system.h>

const char* WIFI_SSID = "ISI_SSID";
const char* WIFI_PASSWORD = "ISI_PASSWORD";
const char* ENDPOINT = "http://192.168.1.100:8766/api/v1/records";
const char* TOKEN = "ISI_TOKEN_DARI_DASHBOARD";
const char* DEVICE_ID = "FILCAST-DEMO-ESP32";
const char* CARTRIDGE = "SIM-ESP32";
String sessionId;
unsigned long idx = 0;
const unsigned long SAMPLE_MS = 10000;

void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long deadline = millis()+20000;
  while (WiFi.status()!=WL_CONNECTED && (long)(deadline-millis())>0) {
    delay(250); Serial.print(".");
  }
  Serial.println(WiFi.status()==WL_CONNECTED ? "\nConnected" : "\nWiFi unavailable");
}

bool postRecord(bool on, float p1, float p2, float q) {
  if (WiFi.status()!=WL_CONNECTED) connectWifi();
  if (WiFi.status()!=WL_CONNECTED) return false;
  // Omit timestamp in this demonstration, so receiver supplies UTC arrival time.
  // For buffered field logs, use actual NTP/RTC timestamp and retry same record.
  String json = "{\"cartridge_id\":\"" + String(CARTRIDGE) + "\",\"session_id\":\"" +
    sessionId + "\",\"pump_on\":" + String(on?"true":"false") +
    ",\"p1_kpa\":" + String(p1,3) + ",\"p2_kpa\":" + String(p2,3) +
    ",\"q_lpm\":" + String(q,3) + "}";
  HTTPClient http;
  http.begin(ENDPOINT);
  http.setTimeout(5000);
  http.addHeader("Content-Type","application/json");
  http.addHeader("Authorization",String("Bearer ")+TOKEN);
  http.addHeader("X-FILCAST-Device-ID",DEVICE_ID);
  int code = http.POST(json);
  Serial.printf("POST status %d: ",code);
  Serial.println(http.getString());
  http.end();
  return code==200 || code==201;
}

void setup() {
  Serial.begin(115200);
  randomSeed(esp_random());
  sessionId = "ESP-DEMO-" + String((uint32_t)esp_random(),HEX);
  connectWifi();
}

void loop() {
  // Demo 12 ON samples, then 1 OFF sample and a new operating session.
  bool on = idx<12;
  float q = on ? 5.2f-0.04f*idx : 0.0f;
  float p2 = 12.0f;
  float p1 = on ? 37.0f + 0.20f*idx : 12.0f;
  if (postRecord(on,p1,p2,q)) {
    idx++;
    if (idx>=13) {
      idx=0;
      sessionId = "ESP-DEMO-" + String((uint32_t)esp_random(),HEX);
    }
  }
  delay(SAMPLE_MS);
}
