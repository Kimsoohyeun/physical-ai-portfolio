"""p2core.demo_format 단위 테스트."""

from __future__ import annotations

import numpy as np
import pytest

from p2core.demo_format import (
    ARM_JOINT_NAMES,
    FINGER_JOINT_NAMES,
    STATE_ACTION_DIM,
    extract_8d_vector,
    sample_demo_variation,
    validate_raw_episode,
)

SAMPLE_CFG = {
    "approach_height_range_m": [0.08, 0.13],
    "lift_height_range_m": [0.08, 0.13],
    "place_xy_jitter_m": 0.015,
    "home_joint_jitter_rad": 0.03,
}


def test_sample_demo_variation_deterministic_and_in_bounds() -> None:
    v1 = sample_demo_variation(42, SAMPLE_CFG)
    v2 = sample_demo_variation(42, SAMPLE_CFG)
    v3 = sample_demo_variation(43, SAMPLE_CFG)
    assert v1 == v2
    assert v1 != v3
    assert 0.08 <= v1.approach_height_m <= 0.13
    assert 0.08 <= v1.lift_height_m <= 0.13
    assert -0.015 <= v1.place_dx_m <= 0.015
    assert -0.015 <= v1.place_dy_m <= 0.015
    assert len(v1.home_jitter_rad) == 7
    assert all(-0.03 <= q <= 0.03 for q in v1.home_jitter_rad)


def test_extract_8d_vector_orders_and_averages_fingers() -> None:
    # 일부러 순서를 섞은 DOF 목록
    dof_names = [
        "panda_finger_joint2",
        "panda_joint7",
        "panda_joint1",
        "panda_joint2",
        "panda_joint3",
        "panda_joint4",
        "panda_joint5",
        "panda_joint6",
        "panda_finger_joint1",
    ]
    dof_vals = np.array([0.03, 0.7, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.01], dtype=np.float64)
    vec = extract_8d_vector(dof_vals, dof_names, ARM_JOINT_NAMES, FINGER_JOINT_NAMES)
    assert vec.dtype == np.float32
    assert vec.shape == (STATE_ACTION_DIM,)
    np.testing.assert_allclose(vec, [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.02], atol=1e-6)


def test_validate_raw_episode_accepts_valid_and_rejects_bad() -> None:
    t = 5
    imgs = np.zeros((t, 480, 640, 3), dtype=np.uint8)
    states = np.zeros((t, 8), dtype=np.float32)
    actions = np.zeros((t, 8), dtype=np.float32)
    states[:, -1] = 0.04
    actions[:, -1] = 0.01
    validate_raw_episode(imgs, states, actions)

    with pytest.raises(ValueError, match="dtype"):
        validate_raw_episode(imgs.astype(np.float32), states, actions)

    bad_states = states.copy()
    bad_states[2, 0] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        validate_raw_episode(imgs, bad_states, actions)

    bad_actions = actions.copy()
    bad_actions[0, -1] = 0.20
    with pytest.raises(ValueError, match="그리퍼"):
        validate_raw_episode(imgs, states, bad_actions)
