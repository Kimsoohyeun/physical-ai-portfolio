"""SO-101 녹화·텔레옵 전 점검 - 읽기 전용 (토크·위치·설정을 쓰지 않는다, 팔이 움직이지 않는다).

텔레옵을 시작하면 팔로워는 리더 자세로 틱마다 최대 max_relative_target(10°)씩, 30 Hz면 초당 약 300°로
따라간다. 시작 때 두 팔 자세가 크게 다르면 팔로워가 "확" 돈다. 또 wrist_roll은 -180°와 +180°가 같은
자리라서 손목이 이 경계 근처에 있으면 팔로워가 짧은 길 대신 반대로 한 바퀴 돌려 한다(LOG-013).
이 도구는 시작 전에 두 가지와 서보 온도, 손목 카메라 설정(so101_camera.py)을 확인하고, 하나라도
어긋나면 종료 코드 1을 낸다.

정책 실행(lerobot-rollout) 전에는 리더가 없으므로 --follower-only로 팔로워만 본다. 리더와의 차이 대신
팔로워가 시연 29개의 첫 자세 범위 안에 있는지 본다. 정책은 그 범위에서 시작하는 장면만 학습했다.

사용 (conda `lerobot` 환경의 Python):
  python so101_preflight.py
  python so101_preflight.py --leader-port COM6 --follower-port COM7
  python so101_preflight.py --no-camera       # 카메라 없이 텔레옵만 할 때
  python so101_preflight.py --follower-only   # 정책 실행 전
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from lerobot.motors import SerialMotorsBus

JOINTS: tuple[str, ...] = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
MOTOR_MODEL: str = "sts3215"
CAL_ROOT: Path = Path.home() / ".cache/huggingface/lerobot/calibration"
LEADER_CAL: Path = CAL_ROOT / "teleoperators/so_leader/leader_arm.json"
FOLLOWER_CAL: Path = CAL_ROOT / "robots/so_follower/follower_arm.json"

MAX_JOINT_DIFF_DEG: float = 15.0  # 관절 각도 차이 한계 (deg) - 시작 때 0.5 s 안에 따라잡는 정도
MAX_GRIPPER_DIFF_PCT: float = 15.0  # 그리퍼 차이 한계 (0~100 %)
MAX_WRIST_ROLL_ABS_DEG: float = 60.0  # 손목 회전 |각도| 한계 (deg) - ±180° 경계에서 120° 이상 떨어지게
MAX_TEMP_C: int = 45  # 서보 온도 한계 (°C) - 평소 25~30 °C, 걸렸을 때 48 °C를 봤다 (12.09)
# 토크가 꺼져 있어도 서보의 Goal_Position 레지스터는 마지막 명령값을 그대로 갖고 있고, LeRobot은 토크를 켤 때
# Goal을 현재 위치로 맞추지 않는다. 그래서 둘이 멀면 토크가 켜지는 순간 옛 목표로 달려간다(12.09 wrist_roll).
MAX_STALE_GOAL_RAW: int = 114  # |Goal - Present| 한계 (원시 단위, 4096 = 360° → 114 ≈ 10°)

# 시연 첫 프레임의 observation.state (평균, 최소, 최대). 관절은 deg, 그리퍼는 0~100 %.
# so101_bar_v1의 에피소드 30개 중 학습에서 뺀 6번을 제외한 29개로 계산했다 (12.10).
DEMO_START_POSE: dict[str, tuple[float, float, float]] = {
    "shoulder_pan": (2.3, -3.3, 6.3),
    "shoulder_lift": (-11.9, -25.0, 25.5),
    "elbow_flex": (18.0, -2.6, 31.7),
    "wrist_flex": (97.8, 87.3, 110.0),
    "wrist_roll": (2.9, -4.3, 10.9),
    "gripper": (2.1, 0.9, 2.5),
}
# 시연 범위 바깥으로 허용하는 여유. 관절 10°는 텔레옵 시작 한계(15°)보다 좁게 잡았다.
START_POSE_MARGIN_DEG: float = 10.0
START_POSE_MARGIN_GRIPPER_PCT: float = 5.0  # 시연 시작 때 그리퍼는 늘 닫혀 있었다 (0.9~2.5 %)


def open_arm(port: str, cal_file: Path) -> SerialMotorsBus:
    """저장된 캘리브레이션으로 포트만 연다(handshake 없음 = 쓰기 없음)."""
    from lerobot.motors import Motor, MotorCalibration, MotorNormMode, SerialMotorsBus

    cal_raw = json.loads(cal_file.read_text(encoding="utf-8"))
    motors = {
        name: Motor(i + 1, MOTOR_MODEL, MotorNormMode.RANGE_0_100 if name == "gripper" else MotorNormMode.DEGREES)
        for i, name in enumerate(JOINTS)
    }
    calibration = {name: MotorCalibration(**cal_raw[name]) for name in JOINTS}
    bus = SerialMotorsBus(port=port, motors=motors, calibration=calibration)
    bus.connect(handshake=False)
    return bus


def read_arm(port: str, cal_file: Path) -> tuple[dict[str, float], dict[str, int], dict[str, int]]:
    """(관절 각도 deg / 그리퍼 %, 서보 온도 °C, |Goal - Present| 원시 단위)를 읽는다.

    `disconnect()`는 토크 끄기를 쓰므로 `_close()`만 한다.
    """
    bus = open_arm(port, cal_file)
    try:
        angles = {name: float(bus.read("Present_Position", name)) for name in JOINTS}
        temps = {name: int(bus.read("Present_Temperature", name, normalize=False)) for name in JOINTS}
        goal_gap = {
            name: abs(
                int(bus.read("Goal_Position", name, normalize=False))
                - int(bus.read("Present_Position", name, normalize=False))
            )
            for name in JOINTS
        }
    finally:
        bus._close()
    return angles, temps, goal_gap


def start_pose_limits(name: str) -> tuple[float, float]:
    """관절 하나의 허용 범위 (시연 첫 자세 최소 - 여유, 최대 + 여유)."""
    _, lo, hi = DEMO_START_POSE[name]
    margin = START_POSE_MARGIN_GRIPPER_PCT if name == "gripper" else START_POSE_MARGIN_DEG
    return lo - margin, hi + margin


def start_pose_problems(follower: dict[str, float]) -> list[str]:
    """팔로워 자세가 시연 첫 자세 범위 밖인 관절의 설명 목록."""
    problems: list[str] = []
    for name in JOINTS:
        lo, hi = start_pose_limits(name)
        value = follower[name]
        if not lo <= value <= hi:
            target = DEMO_START_POSE[name][0]
            problems.append(
                f"팔로워 {name} {value:+.1f}: 시연 첫 자세 범위 {lo:+.1f}~{hi:+.1f} 밖 "
                f"-> 리더로 {target:+.1f} 근처까지 옮기세요"
            )
    return problems


def check(
    leader: dict[str, float] | None,
    follower: dict[str, float],
    f_temps: dict[str, int],
    f_goal_gap: dict[str, int] | None = None,
) -> list[str]:
    """어긋난 항목 설명 목록. 비어 있으면 통과. leader가 None이면 리더 관련 항목을 건너뛴다."""
    problems: list[str] = []
    for name, gap in (f_goal_gap or {}).items():
        if gap > MAX_STALE_GOAL_RAW:
            problems.append(
                f"팔로워 {name}: 서보에 남은 옛 목표가 현재 위치와 {gap * 360 / 4096:.0f}° 차이 "
                "-> 토크를 켜는 순간 그쪽으로 돌 수 있다. 팔로워 12 V를 뺐다 꽂아(전원 재인가) 다시 점검하세요"
            )
    arms: list[tuple[str, dict[str, float]]] = [("팔로워", follower)]
    if leader is not None:
        arms.insert(0, ("리더", leader))
        for name in JOINTS:
            diff = leader[name] - follower[name]
            limit = MAX_GRIPPER_DIFF_PCT if name == "gripper" else MAX_JOINT_DIFF_DEG
            if abs(diff) > limit:
                problems.append(
                    f"{name}: 리더와 팔로워 차이 {diff:+.1f} (한계 ±{limit:.0f}) -> 두 팔 자세를 맞추세요"
                )
    for arm, angles in arms:
        roll = angles["wrist_roll"]
        if abs(roll) > MAX_WRIST_ROLL_ABS_DEG:
            problems.append(
                f"{arm} wrist_roll {roll:+.1f}° (한계 ±{MAX_WRIST_ROLL_ABS_DEG:.0f}°) -> 손목을 0° 쪽으로 돌리세요"
            )
    for name, temp in f_temps.items():
        if temp > MAX_TEMP_C:
            problems.append(f"팔로워 {name} 온도 {temp} °C (한계 {MAX_TEMP_C} °C) -> 식힌 뒤 시작하세요")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--leader-port", default="COM6")
    parser.add_argument("--follower-port", default="COM7")
    parser.add_argument("--no-camera", action="store_true", help="손목 카메라 설정 확인을 건너뛴다")
    parser.add_argument("--wrist-index", type=int, default=None,
                        help="손목 카메라 OpenCV 번호 (USB를 옮겨 꽂으면 0·1이 바뀔 수 있다, 기본 so101_camera.WRIST_INDEX)")
    parser.add_argument(
        "--follower-only",
        action="store_true",
        help="정책 실행 전: 리더를 읽지 않고, 팔로워가 시연 첫 자세 범위 안인지 본다",
    )
    args = parser.parse_args(argv)

    follower, f_temps, f_goal_gap = read_arm(args.follower_port, FOLLOWER_CAL)
    if args.follower_only:
        leader = None
        print(f"{'joint':14s} {'follower':>9s} {'demo mean':>10s} {'allowed':>15s}  follower temp")
        for name in JOINTS:
            lo, hi = start_pose_limits(name)
            print(
                f"{name:14s} {follower[name]:9.1f} {DEMO_START_POSE[name][0]:10.1f} {lo:7.1f}~{hi:6.1f}"
                f"  {f_temps[name]} C"
            )
    else:
        leader, _, _ = read_arm(args.leader_port, LEADER_CAL)
        print(f"{'joint':14s} {'leader':>8s} {'follower':>9s} {'diff':>7s}  follower temp")
        for name in JOINTS:
            unit = "%" if name == "gripper" else "deg"
            print(
                f"{name:14s} {leader[name]:8.1f} {follower[name]:9.1f} {leader[name] - follower[name]:7.1f} {unit:3s}"
                f"  {f_temps[name]} C"
            )

    problems = check(leader, follower, f_temps, f_goal_gap)
    if args.follower_only:
        problems += start_pose_problems(follower)
    if not args.no_camera:
        from so101_camera import check_wrist_camera

        try:
            problems += check_wrist_camera() if args.wrist_index is None else check_wrist_camera(args.wrist_index)
        except (ConnectionError, RuntimeError) as exc:
            problems.append(f"손목 카메라 확인 실패: {exc}")
    if problems:
        print("\n[NG] 시작하지 마세요:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("\n[OK] 시작해도 됩니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
