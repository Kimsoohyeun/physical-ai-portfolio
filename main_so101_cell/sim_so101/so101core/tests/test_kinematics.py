"""공식 URDF 정기구학과 실물(LeRobot deg) → URDF 관절 대응을 실물 시연 자료로 확인한다."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np
import pytest

from so101core import kinematics as k

DATA = Path(__file__).parent / "data" / "so101_bar_v1_grasp_release.json"
# CELL_LAYOUT.md 책상 좌표(mm): X 앞 가장자리를 따라 베이스 쪽 +, Y 안쪽 +, Z 위 (오른손 좌표계)
START_ZONE_CENTER_MM = np.array([152.5, 297.0])  # 바깥 X 50~255, Y 252~342
PLACE_ZONE_CENTER_MM = np.array([-73.5, 168.5])  # 바깥 X -147~0, Y 81~256
BASE_PLATE_CORNER_MM = np.array([126.0, 88.0])  # 격자판의 존 쪽 모서리 (±8)
PAN_AXIS_NEAR_CORNER_MM = 40.0  # pan 축은 격자판 모서리 근처에 있어야 한다
GRASP_Z_STD_MAX_MM = 8.0
RELEASE_Z_STD_MAX_MM = 10.0


@pytest.fixture(scope="module")
def joints() -> dict[str, k.Joint]:
    return k.load_urdf()


@pytest.fixture(scope="module")
def jmap() -> k.LeRobotJointMap:
    return k.LeRobotJointMap.from_calibration()


@pytest.fixture(scope="module")
def events() -> tuple[np.ndarray, np.ndarray]:
    eps = json.loads(DATA.read_text(encoding="utf-8"))["episodes"]
    return np.array([e["grasp_state"] for e in eps]), np.array([e["release_state"] for e in eps])


def tcp_mm(joints, jmap, states, signs) -> np.ndarray:
    out = []
    for s in states:
        q = {n: np.radians(sg * (s[i] - jmap.offset_deg[n])) for i, (n, sg) in enumerate(zip(k.ARM_JOINTS, signs))}
        out.append(k.tcp_position_m(joints, q) * 1000)
    return np.array(out)


def test_urdf_zero_pose_tcp(joints) -> None:
    # 공식 URDF(141aea7)에서 모든 관절 0일 때 손끝: 팔을 앞으로 뻗은 자세
    assert np.allclose(k.tcp_position_m(joints, {}) * 1000, [391.4, 0.0, 226.5], atol=0.5)
    assert {j.name for j in joints.values() if j.kind == "revolute"} == set(k.STATE_ORDER)


def test_calibration_offsets(jmap) -> None:
    expected = {"shoulder_pan": -4.09, "shoulder_lift": 1.41, "elbow_flex": 10.46, "wrist_flex": -1.14, "wrist_roll": -0.04}
    for name, deg in expected.items():
        assert jmap.offset_deg[name] == pytest.approx(deg, abs=0.01)
    assert jmap.gripper_to_urdf_rad(0.0) == pytest.approx(np.radians(k.GRIPPER_CLOSED_URDF_DEG), abs=1e-9)
    assert jmap.gripper_to_urdf_rad(100.0) == pytest.approx(np.radians(-10 + 1505 * 360 / 4095), abs=1e-6)


def test_chosen_signs_make_grasp_height_consistent(joints, jmap, events) -> None:
    grasp, release = events
    chosen = tuple(k.SIGN[n] for n in k.ARM_JOINTS)
    gz = tcp_mm(joints, jmap, grasp, chosen)[:, 2]
    rz = tcp_mm(joints, jmap, release, chosen)[:, 2]
    assert gz.std() < GRASP_Z_STD_MAX_MM
    assert rz.std() < RELEASE_Z_STD_MAX_MM
    assert -20 < gz.mean() < 60  # 책상 위 막대 높이 근처 (base_link 원점 높이는 미실측)
    for lift, elbow, flex in itertools.product((1, -1), repeat=3):
        if (lift, elbow, flex) == chosen[1:4]:
            continue
        other = tcp_mm(joints, jmap, grasp, (1, lift, elbow, flex, 1))[:, 2]
        assert other.std() > 2 * gz.std(), (lift, elbow, flex)


def _turn(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sign((a - o)[0] * (b - o)[1] - (a - o)[1] * (b - o)[0]))


def test_pan_sign_matches_table_handedness(joints, jmap, events) -> None:
    grasp, release = events
    chosen = tuple(k.SIGN[n] for n in k.ARM_JOINTS)
    g = tcp_mm(joints, jmap, grasp, chosen)[:, :2].mean(axis=0)
    r = tcp_mm(joints, jmap, release, chosen)[:, :2].mean(axis=0)
    pan_axis = joints["shoulder_link"].origin[:2, 3] * 1000
    table_turn = _turn(BASE_PLATE_CORNER_MM, START_ZONE_CENTER_MM, PLACE_ZONE_CENTER_MM)
    assert _turn(pan_axis, g, r) == table_turn


def test_fit_planar_pose_recovers_known_transform() -> None:
    rng = np.random.default_rng(0)
    pts = rng.uniform(-200, 200, size=(6, 2))
    yaw, t = 0.7, np.array([30.0, -50.0])
    rot = np.array([[np.cos(yaw), -np.sin(yaw)], [np.sin(yaw), np.cos(yaw)]])
    got_yaw, got_t = k.fit_planar_pose(pts, pts @ rot.T + t)
    assert got_yaw == pytest.approx(yaw)
    assert np.allclose(got_t, t)


def test_base_pose_from_demos_lands_near_plate_corner(joints, jmap, events) -> None:
    grasp, release = events
    chosen = tuple(k.SIGN[n] for n in k.ARM_JOINTS)
    robot = np.array([tcp_mm(joints, jmap, grasp, chosen)[:, :2].mean(0), tcp_mm(joints, jmap, release, chosen)[:, :2].mean(0)])
    table = np.array([START_ZONE_CENTER_MM, PLACE_ZONE_CENTER_MM])
    yaw, t = k.fit_planar_pose(robot, table)
    rot = np.array([[np.cos(yaw), -np.sin(yaw)], [np.sin(yaw), np.cos(yaw)]])
    pan_axis_table = rot @ (joints["shoulder_link"].origin[:2, 3] * 1000) + t
    assert np.linalg.norm(pan_axis_table - BASE_PLATE_CORNER_MM) < PAN_AXIS_NEAR_CORNER_MM


def test_wide_urdf_covers_demo_states(tmp_path, jmap, events) -> None:
    # 공식 한계(wrist_flex ±95°)로는 시연 시작 자세(약 99°)를 못 낸다 → 넓힌 사본은 모든 시험 자세를 담아야 한다
    official = k.load_urdf()
    assert any(np.degrees(jmap.arm_to_urdf_rad(s)["wrist_flex"]) > np.degrees(official["wrist_link"].upper_rad)
               for s in events[0])
    wide_path = tmp_path / "wide.urdf"
    k.widen_urdf_limits(k.URDF_PATH, wide_path, k.calibrated_limits_rad(), mesh_dir=k.ASSET_DIR)
    wide = {j.name: j for j in k.load_urdf(wide_path).values() if j.kind == "revolute"}
    for states in events:
        for s in states:
            q = jmap.arm_to_urdf_rad(s)
            q["gripper"] = jmap.gripper_to_urdf_rad(s[5])
            for name, v in q.items():
                assert wide[name].lower_rad - 1e-6 <= v <= wide[name].upper_rad + 1e-6, (name, np.degrees(v))
    # 한계 말고는 그대로: 0 자세 손끝이 같다
    assert np.allclose(k.tcp_position_m(k.load_urdf(wide_path), {}), k.tcp_position_m(official, {}))
    assert "/assets/" in wide_path.read_text(encoding="utf-8").replace("\\", "/")


def test_camera_urdf_same_arm_plus_camera_links() -> None:
    base = k.load_urdf()
    cam = k.load_urdf(k.CAMERA_URDF_PATH)
    assert set(cam) - set(base) == {"wrist_camera_mount_link", k.WRIST_CAMERA_LINK}
    for link, j in base.items():
        assert np.allclose(cam[link].origin, j.origin) and cam[link].kind == j.kind
    q = {"shoulder_pan": 0.3, "shoulder_lift": -0.4, "elbow_flex": 0.5, "wrist_flex": 1.2, "wrist_roll": -0.7}
    # 일반 사슬 계산이 TCP 사슬 계산과 같고, 카메라는 그리퍼 몸통 가까이(10 cm 안)에 붙어 있다
    assert np.allclose(k.link_pose(cam, q, "gripper_frame_link"), k.link_poses(cam, q)["gripper_frame_link"])
    cam_pos = k.link_pose(cam, q, k.WRIST_CAMERA_LINK)[:3, 3]
    assert np.linalg.norm(cam_pos - k.link_pose(cam, q, "gripper_link")[:3, 3]) < 0.10


def test_urdf_to_state_round_trips_real_states(jmap, events) -> None:
    """시뮬 시연을 실물 데이터셋 단위로 쓸 때의 역변환: 실물 상태 → URDF → 실물 상태가 그대로여야 한다."""
    grasp, release = events
    for s in np.vstack([grasp, release]):
        q = jmap.arm_to_urdf_rad(s)
        q["gripper"] = jmap.gripper_to_urdf_rad(s[5])
        assert np.allclose(jmap.urdf_to_state(q), s, atol=1e-4)
    # 그리퍼 닫힘 끝: 0 % ↔ URDF −10°
    assert abs(jmap.urdf_to_gripper_pct(np.radians(k.GRIPPER_CLOSED_URDF_DEG))) < 1e-9
