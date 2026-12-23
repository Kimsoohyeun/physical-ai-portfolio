"""시뮬 평가 조건 — 실물 평가 세트(docs/07_SO101_EVAL_REDESIGN.md 3.1, 12-22 실제로 한 배치)를 그대로 옮긴다.

좌표: 책상 좌표(m), yaw는 책상 +X에서 +Y 쪽(위에서 보아 반시계)이 양수. 그래서 시계 방향 30° = yaw −30°.
노트북(정면 카메라)은 책상 Y 약 594 mm, 로봇 베이스는 Y 약 53 mm에 있다 → "노트북 쪽" = +Y.

실물과 맞춘 것:
- 기본: 시연 29개의 막대 위치 평균, 방향 0° (시연 평균 −1.6°, 표준편차 4.5°)
- 회전: 시작 구역 가운데에서 막대 중심을 축으로 ±30°, ±60°
- 가장자리: 시연 평균 위치에서 책상 X로 ±40 mm (실물 "왼쪽·오른쪽"이 어느 X 부호인지는 미확인 → 둘 다 같은 수로 돌린다)
- 바깥: 시작 구역 바깥 테이프(노트북 쪽)에서 30 mm 더 바깥에 막대 중심. 사용자 확인(12-23): 실물은 "테이프에서 30 정도".
  테이프에서 막대 중심까지인지 막대 가장자리까지인지는 모른다 — 가장자리라면 중심이 10 mm(막대 폭 절반) 더 바깥이다
시도마다 사람이 놓는 오차를 흉내 내어 위치 ±PLACE_JITTER_M, 각도 ±YAW_JITTER_DEG를 시드로 흔든다.
같은 시드는 A·B에 같은 배치를 준다(짝 비교).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from so101core import cell as c

DEMO_BAR_TABLE_XY_M = np.array([0.1334, 0.2861])  # 시연 29개 쥔 순간 막대 중심 평균 (cell.bar_start_pose, 12-23 계산)
OUTSIDE_MARGIN_M = 0.030
EDGE_SHIFT_M = 0.040
PLACE_JITTER_M = 0.005
YAW_JITTER_DEG = 2.0


@dataclass(frozen=True)
class Trial:
    group: str  # 결과표 세트: base / rot30 / rot60 / edge
    condition: str  # 세부 조건
    index: int  # 조건 안 순번
    seed: int
    bar_table_xy_m: np.ndarray  # (2,)
    bar_yaw_table_rad: float


def condition_poses() -> dict[str, tuple[str, np.ndarray, float]]:
    """조건 이름 → (세트, 막대 중심 책상 xy m, yaw deg). 흔들기 전 기준값."""
    zone_center = c.rect_center(c.inner_rect(c.START_ZONE_OUTER_M))
    demo = DEMO_BAR_TABLE_XY_M
    outside_y = c.START_ZONE_OUTER_M[3] + OUTSIDE_MARGIN_M
    return {
        "base": ("base", demo, 0.0),
        "rot30_cw": ("rot30", zone_center, -30.0),
        "rot30_ccw": ("rot30", zone_center, 30.0),
        "rot60_cw": ("rot60", zone_center, -60.0),
        "rot60_ccw": ("rot60", zone_center, 60.0),
        "edge_xneg40": ("edge", demo + np.array([-EDGE_SHIFT_M, 0.0]), 0.0),
        "edge_xpos40": ("edge", demo + np.array([EDGE_SHIFT_M, 0.0]), 0.0),
        "outside_laptop30": ("edge", np.array([demo[0], outside_y]), 0.0),
    }


# 실물 비율(회전 5·5, 가장자리 3·3·바깥 4)을 3배로. 기본은 10.
DEFAULT_COUNTS: dict[str, int] = {"base": 10, "rot30_cw": 15, "rot30_ccw": 15, "rot60_cw": 15, "rot60_ccw": 15,
                                  "edge_xneg40": 9, "edge_xpos40": 9, "outside_laptop30": 12}


def make_trials(counts: dict[str, int] | None = None, seed0: int = 1000) -> list[Trial]:
    counts = DEFAULT_COUNTS if counts is None else counts
    poses = condition_poses()
    trials = []
    seed = seed0
    for name, n in counts.items():
        group, xy, yaw_deg = poses[name]
        for i in range(n):
            rng = np.random.default_rng(seed)
            dxy = rng.uniform(-PLACE_JITTER_M, PLACE_JITTER_M, 2)
            dyaw = rng.uniform(-YAW_JITTER_DEG, YAW_JITTER_DEG)
            trials.append(Trial(group, name, i, seed, np.asarray(xy, dtype=float) + dxy, float(np.radians(yaw_deg + dyaw))))
            seed += 1
    return trials
