import numpy as np

from so101core import cell as c
from so101core import eval_conditions as ec


def test_default_set_mirrors_real_proportions():
    trials = ec.make_trials()
    groups = [t.group for t in trials]
    assert len(trials) == 100
    assert {g: groups.count(g) for g in set(groups)} == {"base": 10, "rot30": 30, "rot60": 30, "edge": 30}
    assert len({t.seed for t in trials}) == 100  # 시드가 겹치면 A·B 짝 비교가 깨진다


def test_clockwise_is_negative_yaw_and_outside_is_laptop_side():
    poses = ec.condition_poses()
    assert poses["rot30_cw"][2] == -30.0 and poses["rot60_ccw"][2] == 60.0
    outside_y = poses["outside_laptop30"][1][1]
    assert outside_y > c.START_ZONE_OUTER_M[3]  # 노트북(+Y) 쪽 바깥


def test_jitter_is_small_and_repeatable():
    a, b = ec.make_trials(), ec.make_trials()
    poses = ec.condition_poses()
    for ta, tb in zip(a, b):
        assert np.array_equal(ta.bar_table_xy_m, tb.bar_table_xy_m)
        _, xy, yaw = poses[ta.condition]
        assert np.all(np.abs(ta.bar_table_xy_m - xy) <= ec.PLACE_JITTER_M)
        assert abs(np.degrees(ta.bar_yaw_table_rad) - yaw) <= ec.YAW_JITTER_DEG
