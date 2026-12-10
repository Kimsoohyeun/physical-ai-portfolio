"""so101_preflight의 판정 함수 테스트 (하드웨어·LeRobot 불필요)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import so101_preflight as pf  # noqa: E402


def demo_mean_pose() -> dict[str, float]:
    return {name: pf.DEMO_START_POSE[name][0] for name in pf.JOINTS}


def cool_temps() -> dict[str, int]:
    return {name: 30 for name in pf.JOINTS}


def test_demo_constants_are_consistent() -> None:
    for name in pf.JOINTS:
        mean, lo, hi = pf.DEMO_START_POSE[name]
        assert lo <= mean <= hi, name


def test_demo_mean_pose_passes_start_pose_check() -> None:
    assert pf.start_pose_problems(demo_mean_pose()) == []


def test_open_gripper_fails_start_pose_check() -> None:
    pose = demo_mean_pose()
    pose["gripper"] = 50.0
    problems = pf.start_pose_problems(pose)
    assert len(problems) == 1
    assert "gripper" in problems[0]


@pytest.mark.parametrize("name", ["shoulder_lift", "wrist_flex"])
def test_start_pose_limit_is_inclusive(name: str) -> None:
    lo, hi = pf.start_pose_limits(name)
    pose = demo_mean_pose()
    pose[name] = hi
    assert pf.start_pose_problems(pose) == []
    pose[name] = hi + 0.1
    assert len(pf.start_pose_problems(pose)) == 1
    pose[name] = lo - 0.1
    assert len(pf.start_pose_problems(pose)) == 1


def test_start_pose_limits_add_margin() -> None:
    _, lo, hi = pf.DEMO_START_POSE["elbow_flex"]
    assert pf.start_pose_limits("elbow_flex") == (lo - pf.START_POSE_MARGIN_DEG, hi + pf.START_POSE_MARGIN_DEG)
    _, lo, hi = pf.DEMO_START_POSE["gripper"]
    assert pf.start_pose_limits("gripper") == (
        lo - pf.START_POSE_MARGIN_GRIPPER_PCT,
        hi + pf.START_POSE_MARGIN_GRIPPER_PCT,
    )


def test_follower_only_check_skips_leader_and_flags_follower() -> None:
    follower = demo_mean_pose()
    assert pf.check(None, follower, cool_temps(), {name: 0 for name in pf.JOINTS}) == []

    follower["wrist_roll"] = 70.0
    temps = cool_temps()
    temps["elbow_flex"] = 50
    problems = pf.check(None, follower, temps, {"wrist_flex": 200})
    assert len(problems) == 3
    assert not any("리더" in p for p in problems)


def test_leader_check_still_flags_pose_difference() -> None:
    follower = demo_mean_pose()
    leader = dict(follower)
    leader["shoulder_pan"] += 20.0
    problems = pf.check(leader, follower, cool_temps())
    assert len(problems) == 1
    assert "shoulder_pan" in problems[0]
