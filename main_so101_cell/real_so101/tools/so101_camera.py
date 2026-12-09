"""SO-101 손목 카메라 영상 설정 - 세션마다 같은 값으로 맞추고(set) 확인한다(check). 모터와 무관하다.

이 카메라(USB 2.0 PC Cam, 090C:B371)는 노출·게인 수동 조절이 없고 자동 노출만 된다. 자동 노출은 흰
테이블을 늘 회색 약 205로 맞춰 화면이 뿌옇다(12.09 녹화 289장 p95 206~207, 포화 0 %). 대비만 조절할 수
있는데, 28(기본) -> 32에서 흰 부분이 약 237로 포화(250) 전까지 펴지고 36부터는 흰 테이블의 약 30 %가
255로 날아간다(막대도 흰색이라 같이 사라진다). 그래서 대비 32로 고정한다.

DSHOW로 바꾼 값은 프로그램을 닫았다 다시 열어도 유지됐다(LeRobot도 DSHOW로 연다). USB를 뽑거나
재부팅하면 기본값으로 돌아갈 수 있으니 세션마다 `set`을 하고, 시작 전 점검이 `check`로 확인한다.

사용 (conda `lerobot` 환경의 Python, LeRobot이 카메라를 쓰고 있지 않을 때):
  python so101_camera.py set     # 값을 맞추고 다시 읽어 확인
  python so101_camera.py check   # 읽기만 한다
"""

from __future__ import annotations

import argparse
import sys
import time

import cv2
import numpy as np

WRIST_INDEX: int = 1  # OpenCV 장치 번호 (0 = 노트북 내장 고정 카메라)
# 모든 영상 항목을 고정한다(대비만 기본값과 다르다). 범위: 밝기 0~255, 대비·채도 0~100, 감마 1~2,
# 선명도 0~255, 역광 보정 0/1 (12.09 측정).
WRIST_SETTINGS: dict[str, float] = {
    "BRIGHTNESS": 113.0,
    "CONTRAST": 32.0,
    "SATURATION": 40.0,
    "GAMMA": 2.0,
    "SHARPNESS": 60.0,
    "BACKLIGHT": 0.0,
}
SETTLE_S: float = 1.5  # 연 뒤 자동 노출이 자리 잡는 시간 (s)
SATURATED_LEVEL: int = 250  # 이 값 이상이면 포화로 본다 (8비트 회색)
MAX_SATURATED_PCT: float = 5.0  # 포화 픽셀 비율 한계 (%) - 대비 36에서 약 30 %였다


def open_camera(index: int) -> cv2.VideoCapture:
    """LeRobot과 같은 백엔드(DSHOW)·해상도로 연다."""
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not cap.isOpened():
        raise ConnectionError(f"카메라 {index}를 열 수 없다 (LeRobot이나 다른 프로그램이 쓰고 있는지 확인)")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return cap


def read_settings(cap: cv2.VideoCapture) -> dict[str, float]:
    return {name: cap.get(getattr(cv2, "CAP_PROP_" + name)) for name in WRIST_SETTINGS}


def apply_settings(cap: cv2.VideoCapture, settings: dict[str, float]) -> None:
    for name, value in settings.items():
        if not cap.set(getattr(cv2, "CAP_PROP_" + name), value):
            raise RuntimeError(f"{name}={value:g} 설정 실패")


def highlight_stats(cap: cv2.VideoCapture) -> tuple[float, float]:
    """자동 노출이 자리 잡은 뒤 마지막 프레임의 (회색 p95, 포화 비율 %)."""
    frame = None
    start = time.time()
    while time.time() - start < SETTLE_S:
        ok, f = cap.read()
        if ok:
            frame = f  # BGR uint8 (480, 640, 3)
    if frame is None:
        raise RuntimeError("프레임을 받지 못했다")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(np.percentile(gray, 95)), float(100 * (gray >= SATURATED_LEVEL).mean())


def find_problems(actual: dict[str, float], saturated_pct: float) -> list[str]:
    """정해진 값과 다른 항목, 포화가 많은지. 비어 있으면 통과."""
    problems = [
        f"손목 카메라 {name} = {actual[name]:g} (정한 값 {want:g}) -> so101_camera.py set"
        for name, want in WRIST_SETTINGS.items()
        if actual[name] != want
    ]
    if saturated_pct > MAX_SATURATED_PCT:
        problems.append(
            f"손목 카메라 포화 {saturated_pct:.0f} % (한계 {MAX_SATURATED_PCT:.0f} %) -> 조명·대비 확인 "
            "(그리퍼 앞에 흰 테이블이 보이게 두고 다시 확인)"
        )
    return problems


def check_wrist_camera(index: int = WRIST_INDEX) -> list[str]:
    """읽기만 해서 문제 목록을 돌려준다 (시작 전 점검용)."""
    cap = open_camera(index)
    try:
        actual = read_settings(cap)
        _, saturated_pct = highlight_stats(cap)
    finally:
        cap.release()
    return find_problems(actual, saturated_pct)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("set", "check"))
    parser.add_argument("--index", type=int, default=WRIST_INDEX)
    args = parser.parse_args(argv)

    cap = open_camera(args.index)
    try:
        if args.action == "set":
            apply_settings(cap, WRIST_SETTINGS)
        actual = read_settings(cap)
        p95, saturated_pct = highlight_stats(cap)
    finally:
        cap.release()

    print("  ".join(f"{name}={value:g}" for name, value in actual.items()))
    print(f"밝은 쪽 p95 {p95:.0f}, 포화 {saturated_pct:.1f} %")
    problems = find_problems(actual, saturated_pct)
    if problems:
        print("\n[NG]")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("\n[OK] 손목 카메라 설정이 정한 값과 같다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
