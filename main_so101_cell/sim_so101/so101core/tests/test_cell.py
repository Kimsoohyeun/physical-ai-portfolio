"""셀 배치 계산: 베이스 맞춤, 막대 방향, 구역 변환을 실물 시연으로 확인한다."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from so101core import cell as c
from so101core import kinematics as k

DATA = Path(__file__).parent / "data" / "so101_bar_v1_grasp_release.json"
YAW_AGREE_DEG = 3.0  # 막대 방향(턱)으로 구한 책상 X축 vs 두 점 맞춤 yaw
BAR_AXIS_STD_MAX_DEG = 6.0


@pytest.fixture(scope="module")
def setup():
    eps = json.loads(DATA.read_text(encoding="utf-8"))["episodes"]
    grasp = np.array([e["grasp_state"] for e in eps])
    release = np.array([e["release_state"] for e in eps])
    return k.load_urdf(), k.LeRobotJointMap.from_calibration(), grasp, release


def angle_diff_mod_pi_deg(a: float, b: float) -> float:
    d = (a - b + np.pi / 2) % np.pi - np.pi / 2
    return abs(float(np.degrees(d)))


def test_zone_inner_sizes_match_layout() -> None:
    px0, px1, py0, py1 = c.inner_rect(c.PLACE_ZONE_OUTER_M)
    assert (px1 - px0, py1 - py0) == pytest.approx((0.109, 0.137), abs=0.002)
    sx0, sx1, sy0, sy1 = c.inner_rect(c.START_ZONE_OUTER_M)
    assert (sx1 - sx0, sy1 - sy0) == pytest.approx((0.168, 0.053), abs=0.002)


def test_base_pose_round_trip() -> None:
    base = c.BasePose(yaw_rad=1.2, t_m=np.array([0.1, -0.05]))
    p = np.array([0.03, 0.2])
    assert np.allclose(base.world_to_table(base.table_to_world(p)), p)


def test_bar_axis_from_jaws_agrees_with_fitted_yaw(setup) -> None:
    joints, jmap, grasp, release = setup
    base = c.fit_base_pose(joints, jmap, grasp, release)
    axes = np.array([c.bar_axis_angle_rad(joints, jmap, s) for s in grasp])
    mean = float(np.arctan2(np.sin(2 * axes).mean(), np.cos(2 * axes).mean()) / 2)  # 180° 주기 평균
    spread = np.array([angle_diff_mod_pi_deg(x, mean) for x in axes])  # ±90° 근처에서 감기는 것을 피함
    assert np.sqrt((spread ** 2).mean()) < BAR_AXIS_STD_MAX_DEG
    assert angle_diff_mod_pi_deg(mean, base.table_x_yaw_in_world_rad) < YAW_AGREE_DEG


def test_fitted_base_is_near_plate_corner(setup) -> None:
    joints, jmap, grasp, release = setup
    base = c.fit_base_pose(joints, jmap, grasp, release)
    pan_axis_world = joints["shoulder_link"].origin[:2, 3]
    assert np.linalg.norm(base.world_to_table(pan_axis_world) - np.array(c.BASE_PLATE_CORNER_M)) < 0.04
    # 시연의 쥔 곳 평균은 시작 구역 바깥 테두리 안에 들어온다
    g = np.mean([c.tcp_world_m(joints, jmap, s)[:2] for s in grasp], axis=0)
    assert c.in_rect_table(base, g, c.START_ZONE_OUTER_M)


def test_bar_start_pose_on_table(setup) -> None:
    joints, jmap, grasp, _ = setup
    pos, yaw = c.bar_start_pose(joints, jmap, grasp[0])
    assert pos[2] == pytest.approx(c.BAR_SIZE_M[2] / 2)
    assert -np.pi / 2 <= yaw <= np.pi / 2
    # 쥔 순간 손끝은 막대 높이 안(책상 위 0~4 cm)에 있다
    tcp_z = np.array([c.tcp_world_m(joints, jmap, s)[2] for s in grasp])
    assert np.all((tcp_z > 0) & (tcp_z < c.BAR_SIZE_M[2]))


def test_grasp_center_is_half_width_from_fixed_jaw_face(setup) -> None:
    joints, jmap, grasp, _ = setup
    face = c.tcp_world_m(joints, jmap, grasp[0])
    center = c.grasp_center_world_m(joints, jmap, grasp[0])
    assert np.linalg.norm(center - face) == pytest.approx(c.BAR_SIZE_M[1] / 2, abs=1e-9)


def test_bar_start_from_approach_without_motion_adds_clearance(setup) -> None:
    # 접근 내내 쥔 자세 그대로면 시작 자리 = 쥔 중심에서 턱 사이 방향으로 clearance만큼
    joints, jmap, grasp, _ = setup
    states = np.repeat(grasp[:1], 5, axis=0)
    base_pos, _ = c.bar_start_pose(joints, jmap, grasp[0])
    pos, _ = c.bar_start_pose_from_approach(joints, jmap, states, grasp_frame=4, clearance_m=0.005)
    # bar_start_pose는 폭 절반을 기울어진 턱 법선(3D)으로, 이 함수는 수평으로 더한다 → 차이는 몇 mm의 일부 (실측 0.3 mm)
    assert np.linalg.norm(pos[:2] - base_pos[:2]) == pytest.approx(0.005, abs=5e-4)
    assert pos[2] == pytest.approx(c.BAR_SIZE_M[2] / 2)
