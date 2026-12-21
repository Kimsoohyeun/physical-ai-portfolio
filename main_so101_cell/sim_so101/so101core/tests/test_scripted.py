"""규칙 기반 시연 계획: 실물 시연 기준(쥐기·놓기 자리, 턱 방향 회전, 부드러움)을 지키는지 본다."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from so101core import cell as c
from so101core import kinematics as k
from so101core import scripted as sc

DATA = Path(__file__).parent / "data" / "so101_bar_v1_grasp_release.json"
VALID_SEED = 1  # 계획이 바로 통과하는 표본 (IK 오차 0.1 mm)
REAL_N_ROTATION_DEG = (78.3, 104.9)  # 실물 29개: 쥘 때 → 놓을 때 턱 방향 회전
REAL_LENGTH_FRAMES = (383, 649)  # 실물 길이 p10~p90


@pytest.fixture(scope="module")
def setup():
    joints = k.load_urdf(k.CAMERA_URDF_PATH)
    jmap = k.LeRobotJointMap.from_calibration()
    eps = json.loads(DATA.read_text(encoding="utf-8"))["episodes"]
    base = c.fit_base_pose(joints, jmap, np.array([e["grasp_state"] for e in eps]), np.array([e["release_state"] for e in eps]))
    limits = k.calibrated_limits_rad()
    spec = sc.sample_spec(np.random.default_rng(VALID_SEED))
    return joints, jmap, base, limits, spec, sc.plan_episode(joints, jmap, base, spec, limits)


def test_n_z_follows_height():
    assert sc.n_z_at_height(0.0, -0.25) == -0.25
    assert sc.n_z_at_height(0.5, -0.25) == pytest.approx(sc.N_Z_HIGH)
    assert -0.25 < sc.n_z_at_height(0.06, -0.25) < sc.N_Z_HIGH


def test_plan_is_valid_and_real_like(setup):
    joints, jmap, base, limits, spec, plan = setup
    assert sc.plan_problems(plan, sc.limits_lerobot_deg(jmap, limits)) == []
    assert REAL_LENGTH_FRAMES[0] <= len(plan.actions) <= REAL_LENGTH_FRAMES[1]
    assert plan.actions.dtype == np.float32 and plan.actions.shape[1] == 6
    # 그리퍼: 쥐기 직전 열림, 쥔 동안 명령 1.9 %, 놓은 뒤 열림
    assert plan.actions[plan.grasp_index - 1, 5] == pytest.approx(sc.GRIP_OPEN_PCT, abs=0.5)
    assert plan.actions[plan.release_index - 1, 5] == pytest.approx(sc.GRIP_HOLD_PCT, abs=0.1)


def test_grasp_and_release_land_on_targets(setup):
    joints, jmap, base, limits, spec, plan = setup
    u_bar = sc.axis_world(base, spec.bar_yaw_table_rad)
    grip = plan.bar_start_world_m[:2] + u_bar[:2] * spec.grip_along_m
    g = c.grasp_center_world_m(joints, jmap, plan.actions[plan.grasp_index - 1].astype(float))
    assert np.linalg.norm(g[:2] - grip) < 1e-3
    assert abs(g[2] - (sc.GRASP_FRAME_Z_M + c.BAR_SIZE_M[1] / 2 * sc.N_Z_GRASP)) < 2e-3
    u_place = sc.axis_world(base, spec.place_yaw_table_rad)
    place = base.table_to_world(spec.place_table_xy_m) + u_place[:2] * spec.grip_along_m
    r = c.grasp_center_world_m(joints, jmap, plan.actions[plan.release_index - 1].astype(float))
    assert np.linalg.norm(r[:2] - place) < 2e-3


def test_jaw_turns_like_real_demos(setup):
    """실물처럼 턱 방향이 +90° 안팎 돈다 (반대로 돌면 wrist_roll이 한계를 넘어 IK가 튄다)."""
    joints, jmap, base, limits, spec, plan = setup
    n = [k.link_pose(joints, jmap.arm_to_urdf_rad(plan.actions[i].astype(float)), "gripper_link")[:3, :3] @ [1, 0, 0]
         for i in (plan.grasp_index - 1, plan.release_index - 1)]
    turn = np.degrees((np.arctan2(n[1][1], n[1][0]) - np.arctan2(n[0][1], n[0][0]) + np.pi) % (2 * np.pi) - np.pi)
    assert REAL_N_ROTATION_DEG[0] - 10 <= turn <= REAL_N_ROTATION_DEG[1] + 10
