"""SO-101 팔로워 서보의 Goal_Position을 현재 위치로 맞춘다 - 토크가 꺼진 상태에서만, 사용자가 직접 실행한다.

왜: 서보는 토크가 꺼져 있어도 마지막 목표(Goal_Position)를 기억한다. LeRobot은 토크를 켤 때 목표를 현재
위치로 맞추지 않으므로, 옛 목표가 남아 있으면 녹화·텔레옵을 시작하는 순간 그쪽으로 달려간다
(2026-12-09 wrist_roll이 시작하자마자 반 바퀴 돎, docs/TROUBLESHOOTING.md LOG-014).

안전:
- 토크가 하나라도 켜져 있으면 아무것도 쓰지 않고 끝낸다(토크가 켜진 채 목표를 쓰면 팔이 움직인다).
- 토크가 꺼진 상태에서 Goal_Position(RAM)만 쓰므로 팔은 움직이지 않는다. 토크·EEPROM·캘리브레이션은 건드리지 않는다.

사용 (conda `lerobot` 환경의 Python):
  python so101_sync_goal.py            # 기본 COM7 (팔로워)
  python so101_sync_goal.py --port COM7
"""

from __future__ import annotations

import argparse
import sys

from so101_diag import SO101_MOTOR_IDS, close_bus, open_bus

TORQUE_ON: int = 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", default="COM7", help="팔로워 포트")
    args = parser.parse_args(argv)

    bus = open_bus(args.port, SO101_MOTOR_IDS)
    try:
        torque = {name: int(bus.read("Torque_Enable", name, normalize=False)) for name in bus.motors}
        if any(v == TORQUE_ON for v in torque.values()):
            print(f"[중단] 토크가 켜진 모터가 있다: {torque}. 녹화·텔레옵을 끝낸 뒤 다시 실행하세요.")
            return 1

        for name in bus.motors:
            present = int(bus.read("Present_Position", name, normalize=False))
            goal_before = int(bus.read("Goal_Position", name, normalize=False))
            bus.write("Goal_Position", name, present, normalize=False)
            goal_after = int(bus.read("Goal_Position", name, normalize=False))
            status = "OK" if goal_after == present else "MISMATCH"
            print(f"{name}: present {present}, goal {goal_before} -> {goal_after}  {status}")
    finally:
        close_bus(bus)  # 포트만 닫는다(토크 쓰기 없음)
    return 0


if __name__ == "__main__":
    sys.exit(main())
