"""부품 궤적 → 성공 / 실패 유형 판정 (06 문서 3절). 사람이 영상을 보고 정하지 않는다.

좌표계: 테이블 윗면이 z = 0인 테이블 좌표, 단위 m. 부품 위치는 부품 중심.
궤적 배열 shape: (T, 3+) — 앞 3열 x, y, z (m). 쿼터니언 등 뒤 열은 쓰지 않는다.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

import numpy as np

LIFT_HEIGHT_M: float = 0.03  # 처음 높이보다 3 cm 이상 올라가면 "들었다"
PUSH_DISTANCE_M: float = 0.03  # 들지 못했는데 처음 위치에서 3 cm 이상 밀리면 "밀어냄"
REST_TOLERANCE_M: float = 0.005  # 놓인 높이 허용 오차 ±5 mm (기울어져 걸친 상태를 걸러낸다)
NEAR_TRAY_MARGIN_M: float = 0.05  # 트레이 가장자리에서 5 cm 안에 떨어지면 "놓기 실패", 더 멀면 "미끄러짐"


class FailureType(str, Enum):
    WRONG_OBJECT = "WRONG_OBJECT"
    GRASP_MISS = "GRASP_MISS"
    PUSHED_AWAY = "PUSHED_AWAY"
    SLIP = "SLIP"
    PLACE_MISS = "PLACE_MISS"
    TIMEOUT = "TIMEOUT"


@dataclass(frozen=True)
class TrayRegion:
    """목표 트레이 바닥의 사각 영역 (축 정렬). floor_z_m = 트레이 바닥 윗면 높이."""

    center_x_m: float
    center_y_m: float
    half_x_m: float
    half_y_m: float
    floor_z_m: float = 0.0

    def contains(self, x_m: float, y_m: float) -> bool:
        return abs(x_m - self.center_x_m) <= self.half_x_m and abs(y_m - self.center_y_m) <= self.half_y_m

    def distance_to(self, x_m: float, y_m: float) -> float:
        """사각 영역까지의 평면 거리 (안이면 0)."""
        dx = max(abs(x_m - self.center_x_m) - self.half_x_m, 0.0)
        dy = max(abs(y_m - self.center_y_m) - self.half_y_m, 0.0)
        return math.hypot(dx, dy)


@dataclass(frozen=True)
class Outcome:
    success: bool
    failure: FailureType | None  # 성공이면 None
    lifted: bool  # 한 번이라도 LIFT_HEIGHT_M 이상 들렸나 (잡기 성공률 지표)
    max_lift_m: float


def judge_episode(
    target_xyz: np.ndarray,
    part_thickness_m: float,
    tray: TrayRegion,
    gripper_released: bool,
    distractor_xyz: Mapping[str, np.ndarray] | None = None,
) -> Outcome:
    """에피소드가 끝난 뒤(성공 감지 또는 제한 시간) 궤적 전체로 판정한다.

    실패 유형 판정 순서 (먼저 맞는 것 하나):
      WRONG_OBJECT → (들지 못함) PUSHED_AWAY / GRASP_MISS
      → (들었음) 아직 들려 있거나 트레이 안에서 덜 놓임: TIMEOUT
                 트레이 근처에 떨어짐: PLACE_MISS / 먼 곳에 떨어짐: SLIP
    """
    traj = _as_xyz(target_xyz, "target_xyz")
    start, final = traj[0], traj[-1]

    lift = traj[:, 2] - start[2]
    max_lift = float(lift.max())
    lifted = max_lift >= LIFT_HEIGHT_M

    rest_z = tray.floor_z_m + part_thickness_m / 2.0
    in_tray = tray.contains(float(final[0]), float(final[1]))
    resting = abs(float(final[2]) - rest_z) <= REST_TOLERANCE_M
    if in_tray and resting and gripper_released:
        return Outcome(True, None, lifted, max_lift)

    if _any_distractor_in_tray(distractor_xyz, tray):
        return Outcome(False, FailureType.WRONG_OBJECT, lifted, max_lift)

    if not lifted:
        moved = math.dist(start[:2], final[:2])
        failure = FailureType.PUSHED_AWAY if moved >= PUSH_DISTANCE_M else FailureType.GRASP_MISS
        return Outcome(False, failure, lifted, max_lift)

    still_lifted = float(lift[-1]) >= LIFT_HEIGHT_M
    if still_lifted or in_tray:
        return Outcome(False, FailureType.TIMEOUT, lifted, max_lift)

    near_tray = tray.distance_to(float(final[0]), float(final[1])) <= NEAR_TRAY_MARGIN_M
    failure = FailureType.PLACE_MISS if near_tray else FailureType.SLIP
    return Outcome(False, failure, lifted, max_lift)


def _as_xyz(array: np.ndarray, name: str) -> np.ndarray:
    """(T, 3+) 배열을 검사하고 앞 3열(x, y, z m)만 float64로 돌려준다."""
    arr = np.asarray(array, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] < 1 or arr.shape[1] < 3:
        raise ValueError(f"{name} shape은 (T>=1, 3+)이어야 한다: {arr.shape}")
    if not np.all(np.isfinite(arr[:, :3])):
        raise ValueError(f"{name}에 NaN/inf가 있다 — 시뮬 기록을 확인")
    return arr[:, :3]


def _any_distractor_in_tray(distractor_xyz: Mapping[str, np.ndarray] | None, tray: TrayRegion) -> bool:
    if not distractor_xyz:
        return False
    for name, traj in distractor_xyz.items():
        final = _as_xyz(traj, f"distractor_xyz[{name}]")[-1]
        if tray.contains(float(final[0]), float(final[1])):
            return True
    return False
