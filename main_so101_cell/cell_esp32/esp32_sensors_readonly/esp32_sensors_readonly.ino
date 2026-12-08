// P5 실물 셀 1단계: NodeMCU-ESP32 센서 읽기 전용 스케치 (서보/모터 출력 없음)
// 센서: E18-D80NK (GPIO27, Active-Low) + VL53L0X V2 (I2C SDA=21, SCL=22)
// ⚠️ E18-D80NK 신호선 전압을 멀티미터로 확인(3.3V 이하)한 뒤 연결할 것 (README.md 1절).

#include <Wire.h>
#include <Adafruit_VL53L0X.h>

// 0 = USB 시리얼 JSON 단독 검증, 1 = Wi-Fi + MQTT(cell/sensors) 발행 활성화
#define ENABLE_MQTT 0

#if ENABLE_MQTT
#include <WiFi.h>
#include <PubSubClient.h>
#include "secrets.h"
#endif

// ---- 핀 및 임계값 (현장 실측 후 조정) ----
static const int PIN_E18_SENSOR = 27;          // Active-Low: 물체 감지 시 LOW
static const int PIN_I2C_SDA = 21;
static const int PIN_I2C_SCL = 22;
static const uint32_t DEBOUNCE_MS = 50;        // E18-D80NK 채터링 방지
static const uint32_t PUBLISH_INTERVAL_MS = 200;  // 5 Hz
static const int TRAY_OCCUPIED_MAX_MM = 120;   // 트레이 안 부품 감지 거리 상한 (mm, 현장 조정)

static const char* DEVICE_ID = "esp32_cell";
static const char* TOPIC_SENSORS = "cell/sensors";
static const char* TOPIC_STATUS = "cell/status";

Adafruit_VL53L0X vl53 = Adafruit_VL53L0X();
bool vl53_ready = false;

bool e18_stable_detected = false;
bool e18_last_raw = false;
uint32_t e18_last_change_ms = 0;
uint32_t last_publish_ms = 0;

#if ENABLE_MQTT
WiFiClient wifi_client;
PubSubClient mqtt(wifi_client);
uint32_t last_mqtt_retry_ms = 0;

void ensure_mqtt() {
  if (WiFi.status() != WL_CONNECTED) {
    return;
  }
  if (mqtt.connected()) {
    mqtt.loop();
    return;
  }
  uint32_t now = millis();
  if (now - last_mqtt_retry_ms < 3000) {
    return;
  }
  last_mqtt_retry_ms = now;
  // LWT: 연결이 끊기면 브로커가 자동으로 cell/status 에 "offline" 발행
  if (mqtt.connect(DEVICE_ID, nullptr, nullptr, TOPIC_STATUS, 1, true, "offline")) {
    mqtt.publish(TOPIC_STATUS, "online", true);
  }
}
#endif

void update_e18(uint32_t now_ms) {
  bool raw_detected = (digitalRead(PIN_E18_SENSOR) == LOW);
  if (raw_detected != e18_last_raw) {
    e18_last_raw = raw_detected;
    e18_last_change_ms = now_ms;
  }
  if (now_ms - e18_last_change_ms >= DEBOUNCE_MS) {
    e18_stable_detected = raw_detected;
  }
}

int read_vl53_mm() {
  if (!vl53_ready) {
    return -1;
  }
  VL53L0X_RangingMeasurementData_t measure;
  vl53.rangingTest(&measure, false);
  if (measure.RangeStatus == 4) {
    return -1;  // 측정 범위 초과(out of range)
  }
  return static_cast<int>(measure.RangeMilliMeter);
}

void setup() {
  Serial.begin(115200);
  delay(200);

  // 읽기 전용 입력 설정 (출력/PWM 설정 없음)
  pinMode(PIN_E18_SENSOR, INPUT_PULLUP);

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  vl53_ready = vl53.begin();
  if (!vl53_ready) {
    Serial.println("{\"warning\":\"VL53L0X init failed - check 3V3/GND/SDA(21)/SCL(22)\"}");
  }

#if ENABLE_MQTT
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
#endif
}

void loop() {
  uint32_t now_ms = millis();
  update_e18(now_ms);

#if ENABLE_MQTT
  ensure_mqtt();
#endif

  if (now_ms - last_publish_ms < PUBLISH_INTERVAL_MS) {
    return;
  }
  last_publish_ms = now_ms;

  int dist_mm = read_vl53_mm();
  bool tray_occupied = (dist_mm > 0 && dist_mm <= TRAY_OCCUPIED_MAX_MM);

  char payload[220];
  snprintf(
      payload, sizeof(payload),
      "{\"schema_version\":1,\"device\":\"%s\",\"uptime_ms\":%lu,"
      "\"part_arrived\":%s,\"tray_distance_mm\":%d,\"tray_occupied\":%s,\"vl53_ok\":%s}",
      DEVICE_ID,
      static_cast<unsigned long>(now_ms),
      e18_stable_detected ? "true" : "false",
      dist_mm,
      tray_occupied ? "true" : "false",
      vl53_ready ? "true" : "false");

  Serial.println(payload);

#if ENABLE_MQTT
  if (mqtt.connected()) {
    mqtt.publish(TOPIC_SENSORS, payload);
  }
#endif
}
