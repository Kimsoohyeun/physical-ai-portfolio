"""ESP32 실물 셀 센서 MQTT JSON 파서·검증기 (순수 Python 모듈, 하드웨어 불필요)."""

from __future__ import annotations

import json
from dataclasses import dataclass

SCHEMA_VERSION: int = 1
REQUIRED_KEYS: frozenset[str] = frozenset({
    "schema_version",
    "device",
    "uptime_ms",
    "part_arrived",
    "tray_distance_mm",
    "tray_occupied",
    "vl53_ok",
})


@dataclass(frozen=True)
class CellSensorReading:
    schema_version: int
    device: str
    uptime_ms: int
    part_arrived: bool
    tray_distance_mm: int  # -1 = 측정 범위 초과/센서 오류, >=0 = 거리(mm)
    tray_occupied: bool
    vl53_ok: bool


def parse_sensor_payload(raw: str | bytes) -> CellSensorReading:
    """`cell/sensors` JSON 문자열/바이트를 검증해 `CellSensorReading`으로 변환한다."""
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("센서 페이로드는 JSON 객체여야 한다")

    missing = REQUIRED_KEYS - set(data.keys())
    if missing:
        raise ValueError(f"필수 키 누락: {sorted(missing)}")
    unknown = set(data.keys()) - REQUIRED_KEYS
    if unknown:
        raise ValueError(f"알 수 없는 키: {sorted(unknown)}")

    if data["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"지원하지 않는 schema_version: {data['schema_version']}")
    if not isinstance(data["device"], str) or not data["device"]:
        raise ValueError("device는 비어 있지 않은 문자열이어야 한다")
    if isinstance(data["uptime_ms"], bool) or not isinstance(data["uptime_ms"], int) or data["uptime_ms"] < 0:
        raise ValueError(f"uptime_ms 값 오류: {data['uptime_ms']}")
    if isinstance(data["tray_distance_mm"], bool) or not isinstance(data["tray_distance_mm"], int) or data["tray_distance_mm"] < -1:
        raise ValueError(f"tray_distance_mm 값 오류: {data['tray_distance_mm']}")
    for flag in ("part_arrived", "tray_occupied", "vl53_ok"):
        if not isinstance(data[flag], bool):
            raise ValueError(f"{flag}는 bool이어야 한다: {data[flag]!r}")

    return CellSensorReading(
        schema_version=data["schema_version"],
        device=data["device"],
        uptime_ms=data["uptime_ms"],
        part_arrived=data["part_arrived"],
        tray_distance_mm=data["tray_distance_mm"],
        tray_occupied=data["tray_occupied"],
        vl53_ok=data["vl53_ok"],
    )
