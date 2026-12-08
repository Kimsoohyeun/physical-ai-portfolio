# P5 실물 셀 주변 장치 — NodeMCU-ESP32 센서 읽기 전용 (1단계)

> **목적:** 서보 게이트를 붙이기 전에 **E18-D80NK(부품 도착 감지)** 와 **VL53L0X(트레이 거리 확인)** 를 먼저 안전하게 읽고, 시리얼 및 MQTT JSON으로 확인한다.
> **안전 원칙 (`AGENTS.md` 3절):** 이 1단계 스케치에는 **서보·모터 구동(PWM/출력) 코드가 전혀 없다.** 보드 업로드와 배선은 사용자가 직접 수행한다.

---

## 1. ⚠️ 배선 전 필수 안전 점검 (절대 건너뛰지 말 것)

1. **E18-D80NK 출력 전압 측정 후 연결 (가장 중요)**
   - E18-D80NK는 5V 전원(갈색 `+5V`, 파랑 `GND`)으로 동작하며, 신호선(검정)은 보통 NPN 오픈컬렉터이지만 **내부 풀업 저항이 5V에 묶여 있는 제품**도 많다.
   - **ESP32 GPIO의 최대 허용 전압은 3.3V**다. 5V가 그대로 들어가면 GPIO가 망가질 수 있다.
   - **확인 방법:** ESP32에 신호선을 꽂기 전에 E18-D80NK에 5V·GND만 연결하고, 멀티미터로 검정(신호)↔파랑(GND) 전압을 잰다.
     - `0V` 근처(물체 없음) / 플로팅 → ESP32 `INPUT_PULLUP`(3.3V)으로 안전하게 직결 가능.
     - **`4.5~5.0V`가 나오면 절대 직결 금지!** 10 kΩ(신호선쪽) + 20 kΩ(GND쪽) 저항 분압으로 3.3V 이하로 낮추거나 레벨 시프터를 거친다.
2. **VL53L0X V2 (I2C ToF 거리 센서)**
   - `VIN` → ESP32 `3V3`, `GND` → `GND`, `SDA` → `GPIO21`, `SCL` → `GPIO22`.
3. **서보(SG90/MG90S)는 이 단계에서 연결하지 않는다**
   - 2단계에서 게이트를 붙일 때는 ESP32 USB 전원이 아니라 **외부 5V 전원 + ESP32와 공통 GND**를 사용한다.

---

## 2. 핀 배치 (NodeMCU-ESP32 기본값)

| 부품 | 핀 | ESP32 GPIO | 비고 |
|---|---|---|---|
| E18-D80NK | 신호(검정) | `GPIO27` | Active-Low(`LOW`=감지), **3.3V 이하 확인 필수** |
| VL53L0X V2 | `SDA` | `GPIO21` | 기본 I2C SDA (주소 `0x29`) |
| VL53L0X V2 | `SCL` | `GPIO22` | 기본 I2C SCL |
| VL53L0X V2 | `VIN` / `GND` | `3V3` / `GND` | 3.3V 전원 |

---

## 3. MQTT 토픽 · JSON 스키마 (`sensor_schema.py`와 일치)

- **센서 토픽:** `cell/sensors` (5 Hz 또는 상태 변화 시 발행)
```json
{
  "schema_version": 1,
  "device": "esp32_cell",
  "uptime_ms": 12345,
  "part_arrived": true,
  "tray_distance_mm": 42,
  "tray_occupied": true,
  "vl53_ok": true
}
```
- **온라인 상태(LWT):** `cell/status` (`"online"` / 연결 끊김 시 `"offline"`, retain=true)
- `tray_distance_mm`가 `-1`이면 측정 범위 초과 또는 센서 오류(`vl53_ok: false`).

---

## 4. 사용자 실행 절차 (Arduino IDE)

1. 보드 패키지: `esp32` by Espressif Systems 설치, 보드 = `ESP32 Dev Module`.
2. 라이브러리 설치:
   - `Adafruit_VL53L0X`
   - (MQTT 사용 시) `PubSubClient` by Nick O'Leary
3. **1차 검증 (Wi-Fi 없이 USB 시리얼만):**
   - `esp32_sensors_readonly.ino`에서 `#define ENABLE_MQTT 0` 그대로 두고 업로드.
   - 시리얼 모니터(`115200 baud`)를 열어 200 ms마다 JSON이 출력되는지, 손을 E18-D80NK 앞에 대면 `part_arrived: true`로 바뀌는지, VL53L0X 거리가 mm 단위로 변하는지 확인.
4. **2차 검증 (MQTT 연결):**
   - `secrets.example.h`를 복사해 `secrets.h`를 만들고 Wi-Fi·브로커 주소를 입력 (`secrets.h`는 `.gitignore`에 있어 Git에 올라가지 않는다).
   - `#define ENABLE_MQTT 1`로 바꿔 업로드 후 PC/Jetson에서 `mosquitto_sub -h <브로커IP> -t 'cell/#' -v`로 확인.
