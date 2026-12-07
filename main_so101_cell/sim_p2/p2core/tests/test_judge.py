"""가짜 궤적으로 성공과 실패 유형 6종이 06 문서 3절 규칙대로 판정되는지 확인한다."""

from __future__ import annotations

import numpy as np
import pytest

from p2core.judge import FailureType, TrayRegion, judge_episode

THICK = 0.008  # 부품 두께 8 mm
REST_Z = THICK / 2  # 테이블(z=0) 위에 놓인 부품 중심 높이
TRAY = TrayRegion(center_x_m=0.30, center_y_m=0.0, half_x_m=0.05, half_y_m=0.05, floor_z_m=0.0)
START = (0.0, 0.0, REST_Z)


def path(*points: tuple[float, float, float], steps: int = 10) -> np.ndarray:
    """경유점 사이를 직선 보간한 (T, 3) 궤적."""
    segs = [np.linspace(points[i], points[i + 1], steps, endpoint=False) for i in range(len(points) - 1)]
    return np.vstack([*segs, np.asarray(points[-1])[None, :]])


UP = 0.10  # 운반 높이


def test_pick_and_place_into_tray_is_success() -> None:
    traj = path(START, (0.0, 0.0, UP), (0.30, 0.0, UP), (0.30, 0.0, REST_Z))
    out = judge_episode(traj, THICK, TRAY, gripper_released=True)
    assert out.success and out.failure is None and out.lifted


def test_not_released_in_tray_is_timeout() -> None:
    traj = path(START, (0.0, 0.0, UP), (0.30, 0.0, UP), (0.30, 0.0, REST_Z))
    out = judge_episode(traj, THICK, TRAY, gripper_released=False)
    assert out.failure is FailureType.TIMEOUT


def test_tilted_on_tray_edge_is_not_success() -> None:
    """트레이 안이지만 높이가 허용 오차 밖(걸쳐 있음) → 성공 아님."""
    traj = path(START, (0.0, 0.0, UP), (0.30, 0.0, UP), (0.30, 0.0, REST_Z + 0.01))
    out = judge_episode(traj, THICK, TRAY, gripper_released=True)
    assert not out.success and out.failure is FailureType.TIMEOUT


def test_never_lifted_and_not_moved_is_grasp_miss() -> None:
    traj = path(START, (0.005, 0.0, REST_Z))
    out = judge_episode(traj, THICK, TRAY, gripper_released=True)
    assert out.failure is FailureType.GRASP_MISS and not out.lifted


def test_never_lifted_but_pushed_is_pushed_away() -> None:
    traj = path(START, (0.06, 0.0, REST_Z))
    assert judge_episode(traj, THICK, TRAY, True).failure is FailureType.PUSHED_AWAY


def test_dropped_far_from_tray_is_slip() -> None:
    traj = path(START, (0.0, 0.0, UP), (0.10, 0.0, UP), (0.10, 0.0, REST_Z))
    out = judge_episode(traj, THICK, TRAY, True)
    assert out.failure is FailureType.SLIP and out.lifted


def test_dropped_next_to_tray_is_place_miss() -> None:
    traj = path(START, (0.0, 0.0, UP), (0.38, 0.0, UP), (0.38, 0.0, REST_Z))  # 트레이 가장자리에서 3 cm
    assert judge_episode(traj, THICK, TRAY, True).failure is FailureType.PLACE_MISS


def test_still_held_at_end_is_timeout() -> None:
    traj = path(START, (0.0, 0.0, UP), (0.15, 0.0, UP))
    assert judge_episode(traj, THICK, TRAY, False).failure is FailureType.TIMEOUT


def test_distractor_in_tray_is_wrong_object() -> None:
    target = path(START, (0.002, 0.0, REST_Z))
    distractor = path((0.05, 0.05, REST_Z), (0.05, 0.05, UP), (0.30, 0.0, UP), (0.30, 0.0, REST_Z))
    out = judge_episode(target, THICK, TRAY, True, distractor_xyz={"disc": distractor})
    assert out.failure is FailureType.WRONG_OBJECT


def test_small_lift_below_threshold_does_not_count_as_lifted() -> None:
    traj = path(START, (0.0, 0.0, REST_Z + 0.02), START)
    out = judge_episode(traj, THICK, TRAY, True)
    assert not out.lifted and out.failure is FailureType.GRASP_MISS
    assert out.max_lift_m == pytest.approx(0.02)


def test_extra_columns_such_as_quaternion_are_ignored() -> None:
    traj = path(START, (0.0, 0.0, UP), (0.30, 0.0, UP), (0.30, 0.0, REST_Z))
    quat = np.tile([1.0, 0.0, 0.0, 0.0], (len(traj), 1))
    assert judge_episode(np.hstack([traj, quat]), THICK, TRAY, True).success


@pytest.mark.parametrize("bad", [np.zeros((0, 3)), np.zeros((5, 2)), np.full((3, 3), np.nan)])
def test_bad_trajectory_is_rejected(bad: np.ndarray) -> None:
    with pytest.raises(ValueError):
        judge_episode(bad, THICK, TRAY, True)


def test_tray_distance() -> None:
    assert TRAY.distance_to(0.30, 0.0) == 0.0
    assert TRAY.distance_to(0.38, 0.0) == pytest.approx(0.03)
