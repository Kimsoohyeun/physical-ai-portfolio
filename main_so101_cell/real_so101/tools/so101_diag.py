"""SO-101 버스 진단 - 읽기 전용 (토크·위치·설정을 쓰지 않는다, 팔이 움직이지 않는다).

하위 명령:
  scan     통신 속도(baud)마다 브로드캐스트 ping → 응답한 모터 ID·모델 번호
  voltage  모터마다 현재 공급 전압(V) → 어느 어댑터(= 어느 팔)가 꽂혔는지 확인
  link     모터마다 현재 위치를 N번 읽어 실패 횟수 → 케이블·커넥터 접촉 확인

사용 (conda `lerobot` 환경의 Python):
  python so101_diag.py scan COM6
  python so101_diag.py voltage COM6
  python so101_diag.py link COM6 --reads 200

2026-12-08 이 도구로 Waveshare 보드 불량(어느 팔에 꽂아도 무응답)을 가려냈다 (docs/WORK_LOG.md).
"""

from __future__ import annotations

import argparse
import sys

from lerobot.motors import Motor, MotorNormMode, SerialMotorsBus

SO101_MOTOR_IDS: tuple[int, ...] = (1, 2, 3, 4, 5, 6)  # 어깨 회전 ~ 그리퍼, LeRobot so101 기본 ID
MOTOR_MODEL: str = "sts3215"  # SO-101 리더·팔로워 모두 STS3215 (모델 번호 777)
VOLTAGE_UNIT_V: float = 0.1  # Present_Voltage 1 = 0.1 V (6 V 어댑터 → 62, 12 V → 121로 확인, 12.08)
DEFAULT_LINK_READS: int = 200
COMM_ERRORS = (ConnectionError, RuntimeError, TimeoutError)


def open_bus(port: str, ids: tuple[int, ...]) -> SerialMotorsBus:
    """모터 확인(handshake) 없이 포트만 연다 - 응답하지 않는 버스도 진단할 수 있게."""
    motors = {f"id{i}": Motor(i, MOTOR_MODEL, MotorNormMode.DEGREES) for i in ids}
    bus = SerialMotorsBus(port=port, motors=motors)
    bus.connect(handshake=False)
    return bus


def close_bus(bus: SerialMotorsBus) -> None:
    """포트만 닫는다. `disconnect()`는 토크 끄기 쓰기를 보내므로 쓰지 않는다."""
    bus._close()


def cmd_scan(port: str) -> None:
    bus = open_bus(port, SO101_MOTOR_IDS[:1])
    try:
        definition = bus._definition("id1")
        print(f"[scan] {port}")
        for baud in definition.baudrates:
            bus.set_baudrate(baud)
            found = bus._scan(definition)  # {모터 ID: 모델 번호}
            print(f"  {baud:>8} baud -> {found if found else 'no reply'}")
    finally:
        close_bus(bus)


def cmd_voltage(port: str) -> None:
    bus = open_bus(port, SO101_MOTOR_IDS)
    try:
        print(f"[voltage] {port}")
        for name in bus.motors:
            try:
                raw = bus.read("Present_Voltage", name, normalize=False, num_retry=2)
                print(f"  {name}: {raw * VOLTAGE_UNIT_V:.1f} V (raw {raw})")
            except COMM_ERRORS as e:
                print(f"  {name}: read failed ({type(e).__name__}: {e})")
    finally:
        close_bus(bus)


def cmd_link(port: str, reads: int) -> None:
    bus = open_bus(port, SO101_MOTOR_IDS)
    try:
        print(f"[link] {port}, {reads} reads per motor")
        for name in bus.motors:
            fails = 0
            last_error = ""
            last_pos: int | None = None  # 원시 위치 0~4095 (캘리브레이션 전 값)
            for _ in range(reads):
                try:
                    last_pos = bus.read("Present_Position", name, normalize=False)
                except COMM_ERRORS as e:
                    fails += 1
                    last_error = type(e).__name__
            note = f"  last error: {last_error}" if fails else ""
            print(f"  {name}: {reads - fails}/{reads} ok, raw position {last_pos}{note}")
    finally:
        close_bus(bus)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("scan", "voltage", "link"):
        p = sub.add_parser(name)
        p.add_argument("port", help="예: COM6 (Windows), /dev/ttyACM0 (Linux)")
        if name == "link":
            p.add_argument("--reads", type=int, default=DEFAULT_LINK_READS)
    args = parser.parse_args(argv)

    if args.command == "scan":
        cmd_scan(args.port)
    elif args.command == "voltage":
        cmd_voltage(args.port)
    else:
        cmd_link(args.port, args.reads)


if __name__ == "__main__":
    sys.exit(main())
