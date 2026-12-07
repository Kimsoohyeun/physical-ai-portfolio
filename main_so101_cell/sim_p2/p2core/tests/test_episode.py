"""시드 → 에피소드 설정이 재현되고, 조건별 규칙(06 문서 4절)을 지키는지 확인한다."""

from __future__ import annotations

import math

import pytest

from p2core import episode as E

ALL_EVAL = E.eval_seeds()


def test_eval_seeds_are_100_and_disjoint_from_train() -> None:
    assert len(ALL_EVAL) == 100
    assert len(set(ALL_EVAL)) == 100
    assert all(E.seed_split(s) == "eval" for s in ALL_EVAL)
    assert min(ALL_EVAL) > E.TRAIN_SEED_MAX


@pytest.mark.parametrize("bad_seed", [-1, E.TRAIN_SEED_MAX + 1, E.EVAL_SEED_MIN + E.EVAL_SEED_COUNT])
def test_out_of_range_seed_is_rejected(bad_seed: int) -> None:
    with pytest.raises(ValueError):
        E.make_episode(bad_seed, E.Condition.BASE)


@pytest.mark.parametrize("condition", list(E.Condition))
def test_same_seed_gives_same_episode(condition: E.Condition) -> None:
    assert E.make_episode(1_000_007, condition) == E.make_episode(1_000_007, condition)


def test_different_seeds_give_different_poses() -> None:
    poses = {E.make_episode(s, E.Condition.BASE).target.pose for s in ALL_EVAL}
    assert len(poses) == 100


def test_target_pose_is_shared_by_base_lighting_distractors() -> None:
    """조건만 바뀌고 목표 자세는 같아야 조건의 효과를 따로 볼 수 있다."""
    for seed in ALL_EVAL[:20]:
        base = E.make_episode(seed, E.Condition.BASE).target
        assert E.make_episode(seed, E.Condition.LIGHTING).target == base
        assert E.make_episode(seed, E.Condition.DISTRACTORS).target == base


def test_base_poses_stay_inside_work_area_with_margin() -> None:
    for seed in ALL_EVAL:
        pose = E.make_episode(seed, E.Condition.BASE).target.pose
        assert abs(pose.x_m) <= E.WORK_AREA_HALF_X_M - E.PART_EDGE_MARGIN_M
        assert abs(pose.y_m) <= E.WORK_AREA_HALF_Y_M - E.PART_EDGE_MARGIN_M
        assert 0.0 <= pose.yaw_rad < 2.0 * math.pi


def test_unseen_poses_are_outside_work_area_but_within_outer_band() -> None:
    for seed in ALL_EVAL:
        pose = E.make_episode(seed, E.Condition.UNSEEN_PLACEMENT).target.pose
        assert not E.is_in_work_area(pose.x_m, pose.y_m)
        assert abs(pose.x_m) <= E.UNSEEN_OUTER_HALF_X_M
        assert abs(pose.y_m) <= E.UNSEEN_OUTER_HALF_Y_M


def test_only_lighting_condition_changes_light() -> None:
    base_light = E.make_episode(1_000_000, E.Condition.BASE).lighting
    for cond in (E.Condition.DISTRACTORS, E.Condition.UNSEEN_PLACEMENT):
        assert E.make_episode(1_000_000, cond).lighting == base_light
    lit = [E.make_episode(s, E.Condition.LIGHTING).lighting for s in ALL_EVAL]
    assert all(lo <= l.intensity_scale <= hi for l in lit for lo, hi in [E.LIGHT_INTENSITY_SCALE_RANGE])
    assert any(l != base_light for l in lit)


def test_distractors_only_in_distractor_condition_and_never_overlap() -> None:
    assert E.make_episode(1_000_000, E.Condition.BASE).distractors == ()
    for seed in ALL_EVAL:
        ep = E.make_episode(seed, E.Condition.DISTRACTORS)
        lo, hi = E.DISTRACTOR_COUNT_RANGE
        assert lo <= len(ep.distractors) <= hi
        assert all(d.part != ep.target.part for d in ep.distractors)
        centers = [(p.pose.x_m, p.pose.y_m) for p in (ep.target, *ep.distractors)]
        for i in range(len(centers)):
            for j in range(i + 1, len(centers)):
                assert math.dist(centers[i], centers[j]) >= E.MIN_PART_CENTER_DISTANCE_M


def test_unknown_part_is_rejected() -> None:
    with pytest.raises(ValueError):
        E.make_episode(1_000_000, E.Condition.BASE, target_part="gear")


def test_to_dict_is_json_ready() -> None:
    import json

    data = E.make_episode(1_000_003, E.Condition.DISTRACTORS).to_dict()
    assert data["condition"] == "distractors"
    json.dumps(data)  # 직렬화 가능해야 jsonl에 쓸 수 있다
