"""시드 하나 → 에피소드 초기 상태(부품 자세, 조명, 방해물). 06 문서 4절.

좌표계: 작업 영역 A의 중심이 원점인 테이블 평면 좌표. x·y 단위 m, yaw 단위 rad (z축 회전).
Isaac 장면은 이 원점을 월드 좌표의 테이블 위 한 점에 놓는다 (변환은 isaac/scene.py 몫).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from enum import Enum

import numpy as np

# ---- 시드 범위: 학습과 평가를 절대 섞지 않는다 ----
TRAIN_SEED_MIN: int = 0
TRAIN_SEED_MAX: int = 99_999
EVAL_SEED_MIN: int = 1_000_000
EVAL_SEED_COUNT: int = 100

# ---- 작업 영역 (m) ----
WORK_AREA_HALF_X_M: float = 0.10  # 영역 A 20 × 15 cm (가정, 06 문서 4-2)
WORK_AREA_HALF_Y_M: float = 0.075
UNSEEN_OUTER_HALF_X_M: float = 0.15  # 미지 배치 = A 바깥 ~ 이 사각형 안쪽 띠 (로봇 도달 범위 안이라고 가정)
UNSEEN_OUTER_HALF_Y_M: float = 0.12
PART_EDGE_MARGIN_M: float = 0.02  # 부품 중심을 영역 경계에서 이만큼 안쪽에 둔다 → 부품이 영역 밖으로 삐져나가지 않음

# ---- 조명 ----
BASE_LIGHT_INTENSITY_SCALE: float = 1.0
BASE_LIGHT_COLOR_TEMP_K: float = 5500.0
BASE_LIGHT_AZIMUTH_DEG: float = 0.0
BASE_LIGHT_ELEVATION_DEG: float = 60.0
LIGHT_INTENSITY_SCALE_RANGE: tuple[float, float] = (0.3, 2.0)
LIGHT_COLOR_TEMP_RANGE_K: tuple[float, float] = (3000.0, 7500.0)
LIGHT_ELEVATION_RANGE_DEG: tuple[float, float] = (30.0, 80.0)

# ---- 방해물 ----
DISTRACTOR_COUNT_RANGE: tuple[int, int] = (2, 3)  # 양끝 포함
MIN_PART_CENTER_DISTANCE_M: float = 0.05  # ROD 반대각선(~2.1 cm) + BLOCK 반대각선(~1.4 cm) + 여유 → 겹치지 않음
MAX_PLACEMENT_TRIES: int = 1000

PART_TYPES: tuple[str, ...] = ("block", "disc", "washer", "rod")  # cad_parts/stl 이름과 같다


class Condition(str, Enum):
    """평가 조건 4종 (06 문서 4-2)."""

    BASE = "base"
    LIGHTING = "lighting"
    DISTRACTORS = "distractors"
    UNSEEN_PLACEMENT = "unseen_placement"


@dataclass(frozen=True)
class PartPose:
    x_m: float
    y_m: float
    yaw_rad: float  # [0, 2π)


@dataclass(frozen=True)
class PlacedPart:
    part: str  # PART_TYPES 중 하나
    pose: PartPose


@dataclass(frozen=True)
class Lighting:
    intensity_scale: float  # 기본 광원 세기에 곱하는 배율
    color_temp_k: float
    azimuth_deg: float
    elevation_deg: float


@dataclass(frozen=True)
class EpisodeConfig:
    seed: int
    condition: Condition
    target: PlacedPart
    distractors: tuple[PlacedPart, ...]
    lighting: Lighting

    def to_dict(self) -> dict:
        """jsonl 기록용. Enum은 문자열 값으로 바꾼다."""
        data = asdict(self)
        data["condition"] = self.condition.value
        return data


def seed_split(seed: int) -> str:
    """시드가 학습용이면 'train', 평가용이면 'eval'. 둘 다 아니면 오류 (실수로 범위 밖 시드를 쓰는 것을 막는다)."""
    if TRAIN_SEED_MIN <= seed <= TRAIN_SEED_MAX:
        return "train"
    if EVAL_SEED_MIN <= seed < EVAL_SEED_MIN + EVAL_SEED_COUNT:
        return "eval"
    raise ValueError(f"시드 {seed}는 학습·평가 범위 어디에도 없다")


def eval_seeds() -> list[int]:
    """모든 방식이 공통으로 쓰는 평가 시드 100개."""
    return list(range(EVAL_SEED_MIN, EVAL_SEED_MIN + EVAL_SEED_COUNT))


def make_episode(seed: int, condition: Condition, target_part: str = "block") -> EpisodeConfig:
    """시드와 조건으로 에피소드 초기 상태를 만든다.

    난수 흐름을 용도별(자세 / 조명 / 방해물 / 미지 배치)로 나눠, 같은 시드라면
    BASE·LIGHTING·DISTRACTORS 조건에서 목표 부품 자세가 똑같다 → 조건의 효과만 비교된다.
    """
    seed_split(seed)
    if target_part not in PART_TYPES:
        raise ValueError(f"알 수 없는 부품: {target_part}")

    pose_rng, light_rng, distractor_rng, unseen_rng = (
        np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(4)
    )

    if condition is Condition.UNSEEN_PLACEMENT:
        target_pose = _sample_unseen_pose(unseen_rng)
    else:
        target_pose = _sample_pose_in_area(pose_rng)
    target = PlacedPart(target_part, target_pose)

    lighting = _sample_lighting(light_rng) if condition is Condition.LIGHTING else _base_lighting()

    distractors: tuple[PlacedPart, ...] = ()
    if condition is Condition.DISTRACTORS:
        distractors = _sample_distractors(distractor_rng, target)

    return EpisodeConfig(seed, condition, target, distractors, lighting)


def _uniform_yaw(rng: np.random.Generator) -> float:
    return float(rng.uniform(0.0, 2.0 * math.pi))


def _sample_pose_in_area(rng: np.random.Generator) -> PartPose:
    """영역 A 안 (경계 여유 제외) 균일 분포."""
    hx = WORK_AREA_HALF_X_M - PART_EDGE_MARGIN_M
    hy = WORK_AREA_HALF_Y_M - PART_EDGE_MARGIN_M
    return PartPose(float(rng.uniform(-hx, hx)), float(rng.uniform(-hy, hy)), _uniform_yaw(rng))


def is_in_work_area(x_m: float, y_m: float) -> bool:
    return abs(x_m) <= WORK_AREA_HALF_X_M and abs(y_m) <= WORK_AREA_HALF_Y_M


def _sample_unseen_pose(rng: np.random.Generator) -> PartPose:
    """영역 A 바깥(경계 여유만큼 더 떨어진) ~ 바깥 사각형 안쪽 띠에서 거절 샘플링."""
    inner_x = WORK_AREA_HALF_X_M + PART_EDGE_MARGIN_M
    inner_y = WORK_AREA_HALF_Y_M + PART_EDGE_MARGIN_M
    for _ in range(MAX_PLACEMENT_TRIES):
        x = float(rng.uniform(-UNSEEN_OUTER_HALF_X_M, UNSEEN_OUTER_HALF_X_M))
        y = float(rng.uniform(-UNSEEN_OUTER_HALF_Y_M, UNSEEN_OUTER_HALF_Y_M))
        if abs(x) > inner_x or abs(y) > inner_y:
            return PartPose(x, y, _uniform_yaw(rng))
    raise RuntimeError("미지 배치 위치를 찾지 못했다 — 영역 상수를 확인")


def _base_lighting() -> Lighting:
    return Lighting(
        BASE_LIGHT_INTENSITY_SCALE, BASE_LIGHT_COLOR_TEMP_K, BASE_LIGHT_AZIMUTH_DEG, BASE_LIGHT_ELEVATION_DEG
    )


def _sample_lighting(rng: np.random.Generator) -> Lighting:
    return Lighting(
        intensity_scale=float(rng.uniform(*LIGHT_INTENSITY_SCALE_RANGE)),
        color_temp_k=float(rng.uniform(*LIGHT_COLOR_TEMP_RANGE_K)),
        azimuth_deg=float(rng.uniform(0.0, 360.0)),
        elevation_deg=float(rng.uniform(*LIGHT_ELEVATION_RANGE_DEG)),
    )


def _sample_distractors(rng: np.random.Generator, target: PlacedPart) -> tuple[PlacedPart, ...]:
    """목표와 다른 종류의 부품을 영역 A 안에, 서로·목표와 겹치지 않게 놓는다."""
    other_types = [p for p in PART_TYPES if p != target.part]
    count = int(rng.integers(DISTRACTOR_COUNT_RANGE[0], DISTRACTOR_COUNT_RANGE[1] + 1))
    placed: list[PlacedPart] = []
    occupied = [target.pose]
    for _ in range(count):
        part = other_types[int(rng.integers(len(other_types)))]
        for _ in range(MAX_PLACEMENT_TRIES):
            pose = _sample_pose_in_area(rng)
            if all(math.dist((pose.x_m, pose.y_m), (o.x_m, o.y_m)) >= MIN_PART_CENTER_DISTANCE_M for o in occupied):
                placed.append(PlacedPart(part, pose))
                occupied.append(pose)
                break
        else:
            raise RuntimeError("방해물을 겹치지 않게 놓지 못했다 — 영역 크기나 개수를 확인")
    return tuple(placed)
