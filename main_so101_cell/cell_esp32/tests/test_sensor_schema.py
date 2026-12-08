"""ESP32 센서 JSON 파서 단위 테스트."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sensor_schema import CellSensorReading, parse_sensor_payload  # noqa: E402


def test_parse_valid_sensor_payload() -> None:
    raw = (
        '{"schema_version":1,"device":"esp32_cell","uptime_ms":12345,'
        '"part_arrived":true,"tray_distance_mm":42,"tray_occupied":true,"vl53_ok":true}'
    )
    reading = parse_sensor_payload(raw)
    assert reading == CellSensorReading(
        schema_version=1,
        device="esp32_cell",
        uptime_ms=12345,
        part_arrived=True,
        tray_distance_mm=42,
        tray_occupied=True,
        vl53_ok=True,
    )


def test_parse_out_of_range_distance_bytes() -> None:
    raw = (
        b'{"schema_version":1,"device":"esp32_cell","uptime_ms":0,'
        b'"part_arrived":false,"tray_distance_mm":-1,"tray_occupied":false,"vl53_ok":false}'
    )
    reading = parse_sensor_payload(raw)
    assert reading.tray_distance_mm == -1
    assert not reading.vl53_ok


def test_reject_missing_or_unknown_or_bad_type() -> None:
    with pytest.raises(ValueError, match="필수 키"):
        parse_sensor_payload('{"schema_version":1}')

    with pytest.raises(ValueError, match="알 수 없는 키"):
        parse_sensor_payload(
            '{"schema_version":1,"device":"esp32_cell","uptime_ms":1,'
            '"part_arrived":false,"tray_distance_mm":50,"tray_occupied":true,"vl53_ok":true,"extra":1}'
        )

    with pytest.raises(ValueError, match="tray_distance_mm"):
        parse_sensor_payload(
            '{"schema_version":1,"device":"esp32_cell","uptime_ms":1,'
            '"part_arrived":false,"tray_distance_mm":-5,"tray_occupied":false,"vl53_ok":true}'
        )
