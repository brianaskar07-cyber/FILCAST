// Generic ESP32 field template for two analog pressure sensors and a pulse flowmeter.
// Set pins, network credentials, device identity, and sensor calibration in FILCAST before field use.
// ADC maksimum 3,3 V: keluaran sensor 0,5-4,5 V WAJIB melalui pembagi tegangan (misalnya 10k/20k).
// Setiap kali pompa menyala dibuat ID sesi baru, dan satu paket OFF dikirim saat pompa berhenti,
// sehingga waktu mati antarhari tidak dianggap sebagai kehilangan data.
#include <WiFi.h>
#include <HTTPClient.h>
#include <time.h>
#include <esp_system.h>

const char* WIFI_SSID = "ISI_SSID";
const char* WIFI_PASSWORD = "ISI_PASSWORD";
const char* ENDPOINT = "http://192.168.1.100:8766/api/v1/records";
const char* DEVICE_ID = "FILCAST-001";
const char* TOKEN = "ISI_TOKEN_PERANGKAT";
const char* CARTRIDGE_ID = "UMKM-001";
String sessionId = "";

const int P1_PIN = 34;
const int P2_PIN = 35;
const int FLOW_PIN = 27;
const int PUMP_PIN = 26;
const bool PUMP_ACTIVE_HIGH = true;
const unsigned long SAMPLE_MS = 10000;  // harus jauh di bawah "Jeda maksimum" (120 s)
const int ADC_SAMPLES = 32;

volatile uint32_t flowPulses = 0;
uint32_t previousPulses = 0;
unsigned long previousSample = 0;
bool previousPump = false;

// Antrean kecil agar paket tidak hilang saat Wi-Fi terputus sebentar (64 paket = sekitar 10 menit).
const int QUEUE_SIZE = 64;
String queueBody[QUEUE_SIZE];
int queueHead = 0, queueCount = 0;

void IRAM_ATTR countFlowPulse() {
  flowPulses++;
}

void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long deadline = millis() + 20000;
  while (WiFi.status() != WL_CONNECTED && (long)(deadline - millis()) > 0) delay(250);
}

String measuredTimestamp() {
  time_t now = time(nullptr);
  if (now < 1700000000) return "";
  struct tm utcTime;
  gmtime_r(&now, &utcTime);
  char result[25];
  strftime(result, sizeof(result), "%Y-%m-%dT%H:%M:%SZ", &utcTime);
  return String(result);
}

float readMillivolts(int pin) {
  uint32_t total = 0;
  for (int i = 0; i < ADC_SAMPLES; i++) total += analogReadMilliVolts(pin);
  return total / (float)ADC_SAMPLES;
}

String newSessionId() {
  String t = measuredTimestamp();
  t.replace(":", "");
  return String("S-") + (t.length() ? t : String((uint32_t)esp_random(), HEX));
}

String buildRecord(bool pumpOn, float p1Raw, float p2Raw, float qRaw) {
  String timestamp = measuredTimestamp();
  String body = "{\"cartridge_id\":\"" + String(CARTRIDGE_ID) +
    "\",\"session_id\":\"" + sessionId + "\",";
  if (timestamp.length()) body += "\"timestamp\":\"" + timestamp + "\",";
  body += "\"pump_on\":" + String(pumpOn ? "true" : "false") +
    ",\"p1_raw\":" + String(p1Raw, 3) +
    ",\"p2_raw\":" + String(p2Raw, 3) +
    ",\"q_raw\":" + String(qRaw, 5) + "}";
  return body;
}

void enqueue(const String& body) {
  // Tanpa jam NTP, waktu asli tidak diketahui sehingga paket lama tidak boleh dikirim ulang.
  if (body.indexOf("\"timestamp\"") < 0) queueCount = 0;
  if (queueCount == QUEUE_SIZE) { queueHead = (queueHead + 1) % QUEUE_SIZE; queueCount--; }
  queueBody[(queueHead + queueCount) % QUEUE_SIZE] = body;
  queueCount++;
}

// Mengembalikan true bila paket selesai (diterima, atau ditolak permanen oleh server).
bool postBody(const String& body) {
  HTTPClient http;
  http.begin(ENDPOINT);
  http.setTimeout(5000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", String("Bearer ") + TOKEN);
  http.addHeader("X-FILCAST-Device-ID", DEVICE_ID);
  int status = http.POST(body);
  Serial.printf("HTTP %d: %s\n", status, http.getString().c_str());
  http.end();
  // 400/409: data ditolak dan tidak akan berhasil bila diulang. 401/503/negatif: coba lagi.
  return status == 200 || status == 201 || status == 400 || status == 409;
}

void flushQueue() {
  if (WiFi.status() != WL_CONNECTED) return;  // WiFi.setAutoReconnect menyambung di latar belakang
  for (int n = 0; n < 5 && queueCount > 0; n++) {
    if (!postBody(queueBody[queueHead])) return;
    queueBody[queueHead] = "";
    queueHead = (queueHead + 1) % QUEUE_SIZE;
    queueCount--;
  }
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  // Kabel status pompa yang lepas harus terbaca OFF, bukan ON.
  pinMode(PUMP_PIN, PUMP_ACTIVE_HIGH ? INPUT_PULLDOWN : INPUT_PULLUP);
  pinMode(FLOW_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(FLOW_PIN), countFlowPulse, RISING);
  connectWifi();
  WiFi.setAutoReconnect(true);
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  previousSample = millis();
}

void loop() {
  unsigned long now = millis();
  bool pumpOn = digitalRead(PUMP_PIN) == (PUMP_ACTIVE_HIGH ? HIGH : LOW);
  bool changed = pumpOn != previousPump;
  if (!changed && now - previousSample < SAMPLE_MS) return;
  if (changed && now - previousSample < 1000) return;  // redam getaran kontak, jaga timestamp unik
  if (pumpOn && !previousPump) sessionId = newSessionId();
  noInterrupts();
  uint32_t pulseCount = flowPulses;
  interrupts();
  float seconds = (now - previousSample) / 1000.0f;
  float pulseRate = (pulseCount - previousPulses) / seconds;
  previousPulses = pulseCount;
  previousSample = now;
  // Saat pompa OFF cukup satu paket penutup sesi.
  if (pumpOn || (changed && sessionId.length())) {
    // Laju rata-rata pada selang ini bercampur waktu mati, jadi sampel tepat saat pompa menyala dilewati.
    if (!(pumpOn && changed))
      enqueue(buildRecord(pumpOn, readMillivolts(P1_PIN), readMillivolts(P2_PIN), pumpOn ? pulseRate : 0.0f));
  }
  previousPump = pumpOn;
  flushQueue();
}

