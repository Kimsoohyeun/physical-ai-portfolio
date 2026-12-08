"""P2 3단계 시연 데이터 포맷·무작위화·검증 (순수 모듈, Isaac·LeRobot 의존성 없음).

관측·행동 8차원 규약 (06 문서 5-②):
  [0..6] panda_joint1..7 (rad)
  [7]    gripper_m = (panda_finger_joint1 + panda_finger_joint2) / 2 (m, 0.0=닫힘 ~ 0.04=열림)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ARM_JOINT_NAMES: tuple[str, ...] = (
    "panda_joint1",
    "panda_joint2",
    "panda_joint3",
    "panda_joint4",
    "panda_joint5",
    "panda_joint6",
    "panda_joint7",
)
FINGER_JOINT_NAMES: tuple[str, ...] = ("panda_finger_joint1", "panda_finger_joint2")
STATE_ACTION_NAMES: tuple[str, ...] = (*ARM_JOINT_NAMES, "gripper_m")
STATE_ACTION_DIM: int = len(STATE_ACTION_NAMES)

_VARIATION_SALT: int = 314159


@dataclass(frozen=True)
class DemoVariation:
    """에피소드별 규칙 기반 궤적의 소폭 무작위화 파라미터."""

    approach_height_m: float
    lift_height_m: float
    place_dx_m: float
    place_dy_m: float
    home_jitter_rad: tuple[float, ...]  # 길이 7 (팔 관절)


def sample_demo_variation(seed: int, demo_cfg: dict) -> DemoVariation:
    """시드에서 결정적으로 궤적 무작위화 값을 뽑는다 (`make_episode`의 난수 흐름과 분리)."""
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), _VARIATION_SALT]))
    app_lo, app_hi = demo_cfg["approach_height_range_m"]
    lift_lo, lift_hi = demo_cfg["lift_height_range_m"]
    jitter_xy = float(demo_cfg["place_xy_jitter_m"])
    jitter_q = float(demo_cfg["home_joint_jitter_rad"])
    home_jitter = tuple(float(x) for x in rng.uniform(-jitter_q, jitter_q, size=len(ARM_JOINT_NAMES)))
    return DemoVariation(
        approach_height_m=float(rng.uniform(app_lo, app_hi)),
        lift_height_m=float(rng.uniform(lift_lo, lift_hi)),
        place_dx_m=float(rng.uniform(-jitter_xy, jitter_xy)),
        place_dy_m=float(rng.uniform(-jitter_xy, jitter_xy)),
        home_jitter_rad=home_jitter,
    )


def extract_8d_vector(
    dof_values: np.ndarray,
    dof_names: list[str],
    arm_names: list[str] | tuple[str, ...] = ARM_JOINT_NAMES,
    finger_names: list[str] | tuple[str, ...] = FINGER_JOINT_NAMES,
) -> np.ndarray:
    """전체 DOF 배열에서 (팔 7 rad + 그리퍼 평균 1 m) float32 (8,) 벡터를 뽑는다."""
    vals = np.asarray(dof_values, dtype=np.float32).reshape(-1)
    if len(vals) != len(dof_names):
        raise ValueError(f"dof_values 길이({len(vals)}) != dof_names 길이({len(dof_names)})")
    name_to_idx = {name: i for i, name in enumerate(dof_names)}
    arm = [vals[name_to_idx[n]] for n in arm_names]
    fingers = [vals[name_to_idx[n]] for n in finger_names]
    gripper = float(np.mean(fingers))
    return np.asarray([*arm, gripper], dtype=np.float32)


def validate_raw_episode(
    images: np.ndarray,
    states: np.ndarray,
    actions: np.ndarray,
    expected_hw: tuple[int, int] = (480, 640),
) -> None:
    """저장/변환 전 시연 에피소드 배열의 형태·타입·값 범위를 검사한다."""
    if images.ndim != 4 or images.shape[1:] != (*expected_hw, 3):
        raise ValueError(f"images shape 오류: {images.shape}, 기대 (T, {expected_hw[0]}, {expected_hw[1]}, 3)")
    if images.dtype != np.uint8:
        raise ValueError(f"images dtype 오류: {images.dtype}, 기대 uint8")

    t_len = images.shape[0]
    if t_len < 2:
        raise ValueError(f"에피소드 프레임 수가 너무 적음: {t_len}")

    for name, arr in (("states", states), ("actions", actions)):
        if arr.shape != (t_len, STATE_ACTION_DIM):
            raise ValueError(f"{name} shape 오류: {arr.shape}, 기대 ({t_len}, {STATE_ACTION_DIM})")
        if arr.dtype != np.float32:
            raise ValueError(f"{name} dtype 오류: {arr.dtype}, 기대 float32")
        if not np.all(np.isfinite(arr)):
            raise ValueError(f"{name}에 NaN 또는 Inf가 포함됨")
        gripper = arr[:, -1]
        if np.any(gripper < -0.005) or np.any(gripper > 0.05):
            raise ValueError(f"{name} 그리퍼 값 범위 이상: [{gripper.min():.4f}, {gripper.max():.4f}] m")
