// 이 파일을 같은 폴더에 secrets.h 로 복사한 뒤 실제 값을 채운다.
// secrets.h 는 .gitignore 에 등록되어 Git에 올라가지 않는다.
#pragma once

static const char* WIFI_SSID = "YOUR_WIFI_SSID";
static const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
static const char* MQTT_HOST = "192.168.0.10";
static const uint16_t MQTT_PORT = 1883;
