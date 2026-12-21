"""규칙 기반 SO-101 막대 집어 옮기기 시연 계획 (numpy만). 시뮬 시연 200개를 만드는 데 쓴다.

출력은 실물 데이터셋과 같은 단위의 action 궤적 (T, 6) [deg × 5, 그리퍼 %], 30 fps.
Isaac 기록기(`isaac/record_scripted.py`)가 이 action을 관절 목표로 주고, 시뮬 팔이 실제로 간 자세를 state로 적는다
— 실물에서 action은 리더 팔, state는 팔로워다.

수치 기준은 실물 시연 29개의 중앙값이다 (WORK_LOG 2026-12-21, demo_stats):
- 길이 약 490프레임, 쥐기 163, 놓기 319. 접근할 때 그리퍼 42 %, 쥘 때 명령 1.9 %, 놓을 때 49 %.
- 쥘 때 손끝 기준점(gripper_frame) 높이 19 mm, 놓을 때 32 mm. 들기는 중앙값 104 mm지만 수직으로 다 들 수 없어(손목 한계)
  위로 80 mm + 바깥으로 20 mm로 둔다.
- 턱 열림 방향 n(gripper_link +x)은 막대 긴 축에 수직이고, 낮을 때 수평에서 아래로 약 15° (n_z −0.25 쥘 때, −0.23 놓을 때),
  들어 올리면 거의 수평(n_z 0).
- 막대는 쥘 때 책상 X(앞 가장자리)와 나란하고, 놓을 때는 팬을 돌린 만큼 같이 돌아 책상 Y와 거의 나란하다.

IK: 팔 5관절, 제약 5개 = 기준점 위치 3 + (n · 막대 축 = 0) + (n_z = 목표). 감쇠 최소제곱, 수치 야코비안.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from so101core import cell as c
from so101core import kinematics as k

FPS = 30
MM = 1e-3
GRASP_FRAME_Z_M = 0.019
RELEASE_FRAME_Z_M = 0.032
LIFT_M = 0.08
LIFT_OUT_M = 0.02  # 실물은 들면서 베이스에서 멀어지는 쪽으로 약 20 mm 뻗는다 (쥔 뒤 30프레임, 6개 중 4개)
PREGRASP_ABOVE_M = 0.04  # 실물은 쥐기 40프레임 전 기준점 34 mm — 위에서 크게 내려오지 않고 낮게 들어온다
RETREAT_UP_M = 0.06
PLACE_ABOVE_M = 0.03  # 옮기기가 끝나는 높이 = 놓는 높이 + 이것. 실물은 놓기 30프레임 전 기준점 34 mm로 낮게 온다
N_Z_GRASP, N_Z_RELEASE = -0.25, -0.23
# 실물은 들어 올리면 턱 열림 방향이 거의 수평이 된다 (기준점 93~112 mm에서 n_z −0.04~+0.04, wrist_flex 102°).
# 같은 기울기를 유지하면 높은 곳에서 wrist_flex 한계(109°)를 넘는다 → n_z를 높이에 따라 바꾼다
N_Z_LOW_Z_M, N_Z_HIGH_Z_M, N_Z_HIGH = 0.02, 0.10, -0.04
GRIP_START_PCT, GRIP_OPEN_PCT, GRIP_HOLD_PCT, GRIP_RELEASE_PCT = 2.1, 42.0, 1.9, 49.0
# 실물 시작 자세 (state 첫 프레임 평균, 표준편차) — 29개
START_MEAN = np.array([2.3, -11.9, 18.0, 97.8, 2.9, 2.1])
START_STD = np.array([2.7, 10.7, 7.3, 5.0, 3.6, 0.0])
GRASP_SEED = np.array([-1.0, 28.1, 1.7, 85.8, -3.0, 17.0])  # 실물 쥔 순간 평균 (IK 첫 추정)
# 막대·놓는 곳 표본 범위, 책상 좌표 m (실물 쥔 곳 X 85~173, Y 245~315 / 놓은 곳 X −97~−21, Y 161~198)
BAR_X_RANGE_M, BAR_Y_RANGE_M = (0.090, 0.175), (0.262, 0.305)  # 막대 중심. Y는 시작 구역 안쪽 테이프(271~323) 안
BAR_YAW_NOISE_DEG = 5.0
GRIP_ALONG_BAR_M = 0.02  # 막대 중심에서 긴 축 방향으로 쥐는 자리 ±
# 넓은 표본 (docs/07_SO101_EVAL_REDESIGN.md): 실물 어려운 평가 세트(회전 30°·60°, 가장자리 ±40 mm, 앞쪽 바깥 30 mm)를
# 덮도록 시연 범위보다 넓힌다. 각도는 ±65°, X는 시작 구역 중심(152 mm) ±~75 mm, Y는 시작 구역 앞 테이프(252 mm)보다 37 mm 앞까지
WIDE_BAR_X_RANGE_M, WIDE_BAR_Y_RANGE_M = (0.075, 0.230), (0.215, 0.310)
WIDE_BAR_YAW_MAX_DEG = 65.0
PLACE_X_RANGE_M, PLACE_Y_RANGE_M = (-0.095, -0.025), (0.160, 0.200)
PLACE_YAW_NOISE_DEG = 8.0
# 구간별 프레임 수 (중앙값, 각 ±20 % 무작위) — 합 약 450, 쥐기 약 160프레임째
SEGMENT_FRAMES = {"idle": 3, "reach": 95, "descend": 40, "close": 20, "lift": 35, "transport": 80,
                  "lower": 35, "open": 15, "retreat": 25, "home": 100}
SEGMENT_JITTER = 0.2
IK_TOL_M = 0.1 * MM  # 위치
IK_TOL_DIR = 1e-3  # 방향 제약 (cos, 약 0.06°)
IK_DAMPING = 3e-3
IK_MAX_STEP_RAD = 0.05  # 반복 한 번에 관절당 약 3°


@dataclass
class EpisodeSpec:
    bar_table_xy_m: np.ndarray  # (2,) 막대 중심, 책상 좌표
    bar_yaw_table_rad: float  # 막대 긴 축의 책상 좌표 방향 (0 = 책상 X와 나란함)
    grip_along_m: float
    place_table_xy_m: np.ndarray  # (2,) 놓을 때 막대 중심 목표
    place_yaw_table_rad: float
    start_state: np.ndarray  # (6,) LeRobot 단위
    frames: dict[str, int] = field(default_factory=dict)


def sample_spec(rng: np.random.Generator, wide_frac: float = 0.0) -> EpisodeSpec:
    """wide_frac: 넓은 표본(각도 ±65°, 위치 넓힘)을 뽑을 확률. 0이면 실물 시연 범위만."""
    frames = {s: max(2, int(round(n * rng.uniform(1 - SEGMENT_JITTER, 1 + SEGMENT_JITTER)))) for s, n in SEGMENT_FRAMES.items()}
    frames["idle"] = SEGMENT_FRAMES["idle"]
    start = START_MEAN + rng.normal(0, 1, 6) * START_STD * 0.5  # 실물 퍼짐의 절반: 시작 자세는 텔레옵 손 떨림이라 줄인다
    if wide_frac > 0 and rng.uniform() < wide_frac:
        bar_xy = np.array([rng.uniform(*WIDE_BAR_X_RANGE_M), rng.uniform(*WIDE_BAR_Y_RANGE_M)])
        bar_yaw = float(np.radians(rng.uniform(-WIDE_BAR_YAW_MAX_DEG, WIDE_BAR_YAW_MAX_DEG)))
    else:
        bar_xy = np.array([rng.uniform(*BAR_X_RANGE_M), rng.uniform(*BAR_Y_RANGE_M)])
        bar_yaw = float(np.radians(rng.normal(0, BAR_YAW_NOISE_DEG / 2)))
    return EpisodeSpec(
        bar_table_xy_m=bar_xy,
        bar_yaw_table_rad=bar_yaw,
        grip_along_m=float(rng.uniform(-GRIP_ALONG_BAR_M, GRIP_ALONG_BAR_M)),
        place_table_xy_m=np.array([rng.uniform(*PLACE_X_RANGE_M), rng.uniform(*PLACE_Y_RANGE_M)]),
        place_yaw_table_rad=float(np.pi / 2 + np.radians(rng.normal(0, PLACE_YAW_NOISE_DEG / 2))),
        start_state=start,
        frames=frames,
    )


def axis_world(base: c.BasePose, yaw_table_rad: float) -> np.ndarray:
    """책상 좌표 방향(rad) → 월드 수평 단위벡터 (3,)."""
    d = c.rot2(base.yaw_rad).T @ np.array([np.cos(yaw_table_rad), np.sin(yaw_table_rad)])
    return np.array([d[0], d[1], 0.0])


@dataclass(frozen=True)
class GraspTarget:
    """기준점(gripper_frame) 목표 위치 (월드, m)와 방향 제약."""

    frame_world_m: np.ndarray
    bar_axis_world: np.ndarray  # n이 수직이어야 할 수평 축
    n_z: float


def ik_residual(joints, q: dict[str, float], tgt: GraspTarget) -> np.ndarray:
    poses = k.link_poses(joints, q)  # 한 번의 사슬 계산으로 gripper_link·gripper_frame_link 둘 다
    frame = poses["gripper_frame_link"][:3, 3] + np.array([0.0, 0.0, c.BASE_ORIGIN_HEIGHT_M])
    n = poses["gripper_link"][:3, :3] @ c.FIXED_JAW_INNER_NORMAL_GRIPPER
    return np.concatenate([frame - tgt.frame_world_m, [n @ tgt.bar_axis_world, n[2] - tgt.n_z]])


def solve_ik(joints, q_seed: dict[str, float], tgt: GraspTarget, limits: dict[str, tuple[float, float]],
             iters: int = 60) -> tuple[dict[str, float], float]:
    """(팔 5관절 rad, 위치 오차 m). 감쇠 최소제곱 + 한 번에 움직이는 양 제한.

    방향 제약은 가중치를 작게(위치 1 m ↔ 방향 cos 0.03) 둔다: 풀 수 있으면 둘 다 정확히 맞고, 관절 한계에 막혀 다 못 맞출 때는
    위치를 지키고 방향(손목 기울기)을 양보한다. 단계 제한이 없으면 한계에서 잘린 뒤 다음 단계가 수십 도 튀었다.
    """
    weights = np.array([1, 1, 1, 0.03, 0.03])
    q = dict(q_seed)
    names = list(k.ARM_JOINTS)
    for _ in range(iters):
        r = ik_residual(joints, q, tgt) * weights
        if np.linalg.norm(r[:3]) < IK_TOL_M and np.all(np.abs(r[3:]) < IK_TOL_DIR * weights[3:]):
            break
        jac = np.empty((5, 5))
        for i, n in enumerate(names):
            qd = dict(q)
            qd[n] += 1e-6
            jac[:, i] = (ik_residual(joints, qd, tgt) * weights - r) / 1e-6
        dq = np.linalg.solve(jac.T @ jac + IK_DAMPING ** 2 * np.eye(5), -jac.T @ r)
        dq *= min(1.0, IK_MAX_STEP_RAD / max(np.abs(dq).max(), 1e-12))
        for i, n in enumerate(names):
            lo, hi = limits[n]
            q[n] = float(np.clip(q[n] + dq[i], lo, hi))
    return q, float(np.linalg.norm(ik_residual(joints, q, tgt)[:3]))


def n_z_at_height(z_m: float, n_z_low: float) -> float:
    """기준점 높이에 따른 n_z 목표: 낮으면 n_z_low, N_Z_HIGH_Z_M 이상이면 N_Z_HIGH, 사이는 직선."""
    t = float(np.clip((z_m - N_Z_LOW_Z_M) / (N_Z_HIGH_Z_M - N_Z_LOW_Z_M), 0.0, 1.0))
    return n_z_low + (N_Z_HIGH - n_z_low) * t


def min_jerk(n: int) -> np.ndarray:
    """0→1 부드러운 보간 (n,) — 시작·끝에서 속도·가속도 0."""
    s = np.linspace(0.0, 1.0, n + 1)[1:]
    return 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5


@dataclass
class Plan:
    actions: np.ndarray  # (T, 6) float32, LeRobot 단위 — 관절 목표
    phases: list[str]  # (T,) 구간 이름
    grasp_index: int  # 그리퍼를 닫기 시작하는 프레임
    release_index: int  # 그리퍼를 열기 시작하는 프레임
    bar_start_world_m: np.ndarray  # (3,) 막대 중심
    bar_yaw_world_rad: float
    ik_max_err_m: float
    ik_err_by_phase_m: dict[str, float]


def jaw_normal(joints, q: dict[str, float]) -> np.ndarray:
    return k.link_pose(joints, q, "gripper_link")[:3, :3] @ c.FIXED_JAW_INNER_NORMAL_GRIPPER


def frame_target_for_grip(grip_point_xy: np.ndarray, n: np.ndarray, z_m: float) -> np.ndarray:
    """쥔 물체 중심이 grip_point_xy에 오도록 하는 기준점 위치 — 기준점은 고정 턱 면, 물체 중심은 n 방향 폭 절반 앞."""
    xy = grip_point_xy - n[:2] * c.BAR_SIZE_M[1] / 2
    return np.array([xy[0], xy[1], z_m])


class _Builder:
    """구간을 이어 붙이며 프레임별 (팔 q, 그리퍼 %)를 쌓는다."""

    def __init__(self, joints, jmap: k.LeRobotJointMap, limits, q0: dict[str, float], grip0: float):
        self.joints, self.jmap, self.limits = joints, jmap, limits
        self.q, self.grip = dict(q0), grip0
        self.rows: list[np.ndarray] = []
        self.phases: list[str] = []
        self.max_err = 0.0
        self.err_by_phase: dict[str, float] = {}

    def _push(self, phase: str) -> None:
        self.rows.append(np.append(self.jmap.urdf_to_arm_deg(self.q), self.grip))
        self.phases.append(phase)

    def hold(self, phase: str, n: int, grip_to: float | None = None) -> None:
        g0 = self.grip
        for s in min_jerk(n):
            if grip_to is not None:
                self.grip = g0 + (grip_to - g0) * s
            self._push(phase)

    def joint_move(self, phase: str, n: int, q1: dict[str, float], grip_to: float, grip_frac: float = 1.0) -> None:
        q0, g0 = dict(self.q), self.grip
        ng = max(1, int(n * grip_frac))
        for i, s in enumerate(min_jerk(n)):
            self.q = {j: q0[j] + (q1[j] - q0[j]) * s for j in k.ARM_JOINTS}
            self.grip = g0 + (grip_to - g0) * min_jerk(ng)[min(i, ng - 1)]
            self._push(phase)

    def cartesian(self, phase: str, n: int, p1: np.ndarray, yaw0: float, yaw1: float, nz0: float, nz1: float,
                  base: c.BasePose) -> None:
        p0 = k.link_pose(self.joints, self.q, "gripper_frame_link")[:3, 3] + np.array([0, 0, c.BASE_ORIGIN_HEIGHT_M])
        # 막대 축은 π 주기라 '짧은 쪽'이 정해지지 않는다(쥘 때 0°, 놓을 때 90°). 실물은 쥔 뒤 놓기까지 턱 방향을 +91°(78~105°)
        # 돌린다 → 차이를 접지 않고 그대로 쓴다. 표본도 yaw1 − yaw0 ≈ +90°가 되도록 뽑는다(sample_spec)
        dyaw = yaw1 - yaw0
        for s in min_jerk(n):
            p = p0 + (p1 - p0) * s
            tgt = GraspTarget(p, axis_world(base, yaw0 + dyaw * s), n_z_at_height(p[2], nz0 + (nz1 - nz0) * s))
            self.q, err = solve_ik(self.joints, self.q, tgt, self.limits)
            self.max_err = max(self.max_err, err)
            self.err_by_phase[phase] = max(self.err_by_phase.get(phase, 0.0), err)
            self._push(phase)


def seed_q(jmap: k.LeRobotJointMap, state: np.ndarray) -> dict[str, float]:
    return jmap.arm_to_urdf_rad(np.asarray(state, dtype=float))


def solve_grip_pose(joints, limits, base: c.BasePose, q_seed: dict[str, float], grip_xy_world: np.ndarray,
                    yaw_table: float, z_m: float, n_z: float) -> tuple[dict[str, float], float]:
    """막대 쥐는 점(월드 xy)에 물체 중심이 오는 자세. n은 풀이에 따라 바뀌므로 두 번 푼다."""
    q, err = q_seed, 0.0
    for _ in range(2):
        tgt = GraspTarget(frame_target_for_grip(grip_xy_world, jaw_normal(joints, q), z_m), axis_world(base, yaw_table), n_z)
        q, err = solve_ik(joints, q, tgt, limits)
    return q, err


def plan_episode(joints, jmap: k.LeRobotJointMap, base: c.BasePose, spec: EpisodeSpec,
                 limits: dict[str, tuple[float, float]], grasp_seed: np.ndarray = GRASP_SEED,
                 n_z_grasp: float = N_Z_GRASP, lift_m: float = LIFT_M, lift_out_m: float = LIFT_OUT_M) -> Plan:
    f = spec.frames
    N_Z_GRASP = n_z_grasp  # noqa: N806 — 아래 구간들이 같은 쥐는 기울기를 쓴다
    u_bar = axis_world(base, spec.bar_yaw_table_rad)
    bar_center = np.append(base.table_to_world(spec.bar_table_xy_m), c.BAR_SIZE_M[2] / 2)
    grip_xy = bar_center[:2] + u_bar[:2] * spec.grip_along_m
    q_grasp, e1 = solve_grip_pose(joints, limits, base, seed_q(jmap, grasp_seed), grip_xy, spec.bar_yaw_table_rad,
                                  GRASP_FRAME_Z_M, N_Z_GRASP)
    p_grasp = k.link_pose(joints, q_grasp, "gripper_frame_link")[:3, 3] + np.array([0, 0, c.BASE_ORIGIN_HEIGHT_M])
    p_pre = p_grasp + [0, 0, PREGRASP_ABOVE_M]
    q_pre, e2 = solve_ik(joints, q_grasp, GraspTarget(p_pre, u_bar, n_z_at_height(p_pre[2], N_Z_GRASP)), limits)

    b = _Builder(joints, jmap, limits, seed_q(jmap, spec.start_state), float(spec.start_state[5]))
    b.max_err = max(e1, e2)
    b.hold("idle", f["idle"])
    b.joint_move("reach", f["reach"], q_pre, GRIP_OPEN_PCT, grip_frac=0.5)
    b.cartesian("descend", f["descend"], p_grasp, spec.bar_yaw_table_rad, spec.bar_yaw_table_rad, N_Z_GRASP, N_Z_GRASP, base)
    grasp_index = len(b.rows)
    b.hold("close", f["close"], GRIP_HOLD_PCT)
    out = p_grasp[:2] / np.linalg.norm(p_grasp[:2])  # 베이스(월드 원점)에서 바깥쪽
    p_lift = p_grasp + np.append(out * lift_out_m, lift_m)
    b.cartesian("lift", f["lift"], p_lift, spec.bar_yaw_table_rad, spec.bar_yaw_table_rad, N_Z_GRASP, N_Z_GRASP, base)

    # 놓는 곳 위: 쥔 점이 (놓을 중심 + 긴 축 방향 쥔 자리)에 오도록. n은 옮기는 동안 바뀌므로 한 번 옮겨 본 뒤 다시 잡는다
    place_center = base.table_to_world(spec.place_table_xy_m)
    u_place = axis_world(base, spec.place_yaw_table_rad)
    place_grip_xy = place_center + u_place[:2] * spec.grip_along_m
    trial = _Builder(joints, jmap, limits, b.q, b.grip)
    place_above_z = RELEASE_FRAME_Z_M + PLACE_ABOVE_M  # 먼 쪽 놓는 곳은 높은 곳(12 cm)에서 손목 한계 밖이다
    trial.cartesian("transport", f["transport"], np.append(place_grip_xy, place_above_z), spec.bar_yaw_table_rad,
                    spec.place_yaw_table_rad, N_Z_GRASP, N_Z_RELEASE, base)
    above_place = frame_target_for_grip(place_grip_xy, jaw_normal(joints, trial.q), place_above_z)
    b.cartesian("transport", f["transport"], above_place, spec.bar_yaw_table_rad, spec.place_yaw_table_rad,
                N_Z_GRASP, N_Z_RELEASE, base)
    b.cartesian("lower", f["lower"], np.append(above_place[:2], RELEASE_FRAME_Z_M), spec.place_yaw_table_rad,
                spec.place_yaw_table_rad, N_Z_RELEASE, N_Z_RELEASE, base)
    release_index = len(b.rows)
    b.hold("open", f["open"], GRIP_RELEASE_PCT)
    b.cartesian("retreat", f["retreat"], np.append(above_place[:2], RELEASE_FRAME_Z_M + RETREAT_UP_M),
                spec.place_yaw_table_rad, spec.place_yaw_table_rad, N_Z_RELEASE, N_Z_RELEASE, base)
    b.joint_move("home", f["home"], seed_q(jmap, spec.start_state), GRIP_START_PCT)
    yaw_world = float(np.arctan2(u_bar[1], u_bar[0]))
    return Plan(np.array(b.rows, dtype=np.float32), b.phases, grasp_index, release_index, bar_center, yaw_world, b.max_err,
                b.err_by_phase)


MAX_STEP_DEG = 8.0  # 프레임(1/30 s)당 관절 변화 한도 — 넘으면 IK가 튄 것
# 쥐러 내려가기는 2 mm(막대 폭 20 mm를 턱 사이에 넣어야 한다), 놓으러 내려가기는 6 mm(놓는 곳 안쪽 109 × 137 mm)
CONTACT_PHASE_TOL_M = {"descend": 0.002, "lower": 0.006}


def plan_problems(plan: Plan, limits_deg: tuple[np.ndarray, np.ndarray] | None = None) -> list[str]:
    """버릴 계획인지: 문제 목록 (빈 목록이면 사용). 옮기는 도중 경로가 직선에서 벗어나는 것은 허용한다."""
    problems = []
    for phase, tol in CONTACT_PHASE_TOL_M.items():
        err = plan.ik_err_by_phase_m.get(phase, 0.0)
        if err > tol:
            problems.append(f"{phase} IK 오차 {err * 1000:.1f} mm")
    step = float(np.abs(np.diff(plan.actions[:, :5], axis=0)).max())
    if step > MAX_STEP_DEG:
        problems.append(f"프레임당 관절 변화 {step:.1f}°")
    if limits_deg is not None:
        lo, hi = limits_deg
        if np.any(plan.actions[:, :5] < lo - 1e-3) or np.any(plan.actions[:, :5] > hi + 1e-3):
            problems.append("관절 한계 밖")
    return problems


def limits_lerobot_deg(jmap: k.LeRobotJointMap, limits: dict[str, tuple[float, float]]) -> tuple[np.ndarray, np.ndarray]:
    lo = jmap.urdf_to_arm_deg({n: limits[n][0] for n in k.ARM_JOINTS})
    hi = jmap.urdf_to_arm_deg({n: limits[n][1] for n in k.ARM_JOINTS})
    return np.minimum(lo, hi), np.maximum(lo, hi)


# 넓은 표본(막대 ±65°, 먼 자리)에서는 실물 평균 쥔 자세 한 가지로 시작한 IK가 다른 손목 해로 빠지거나, 막대를 돌리는 방향
# (+/−)에 따라 놓을 때 손목이 한계에 걸린다(시드 48개 중 22개만 통과, 2026-12-21). 같은 막대를 여러 방법으로 계획해 보고
# 문제없는 첫 계획을 쓴다. 막대 축은 180° 대칭이라 yaw + π는 같은 막대다(돌리는 방향만 바뀐다).
# (쥐는 기울기 n_z, IK 시작 wrist_roll 더하기 deg). 먼 자리(Y 290 mm 이상)는 위로 80 + 바깥 20 mm 들기가 닿지 않아 옮기기
# 시작에서 elbow가 프레임당 10~19° 튄다 → 덜 들고 안쪽으로 당기는 들기를 둘째 후보로 둔다 (위, 바깥 m)
CANDIDATE_GRASPS = ((N_Z_GRASP, 0.0), (N_Z_GRASP, 90.0), (N_Z_GRASP, -90.0), (-0.1, 0.0))
CANDIDATE_LIFTS = ((LIFT_M, LIFT_OUT_M), (0.06, -0.02))


def plan_episode_best(joints, jmap: k.LeRobotJointMap, base: c.BasePose, spec: EpisodeSpec,
                      limits: dict[str, tuple[float, float]]) -> tuple[Plan, list[str]]:
    """후보 계획을 차례로 만들어 plan_problems가 없는 첫 계획을 돌려준다. 다 문제면 문제가 가장 적은 것."""
    limits_deg = limits_lerobot_deg(jmap, limits)
    best: tuple[Plan, list[str]] | None = None
    for flip in (0.0, np.pi):
        flipped = replace(spec, bar_yaw_table_rad=spec.bar_yaw_table_rad + flip)
        for n_z, roll in CANDIDATE_GRASPS:
            for lift_m, lift_out_m in CANDIDATE_LIFTS:
                seed = GRASP_SEED + np.array([0, 0, 0, 0, roll, 0])
                plan = plan_episode(joints, jmap, base, flipped, limits, grasp_seed=seed, n_z_grasp=n_z,
                                    lift_m=lift_m, lift_out_m=lift_out_m)
                problems = plan_problems(plan, limits_deg)
                if not problems:
                    return plan, []
                if best is None or len(problems) < len(best[1]):
                    best = (plan, problems)
    assert best is not None
    return best

