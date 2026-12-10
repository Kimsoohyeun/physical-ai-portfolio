"""SO-101 실물 셀(CELL_LAYOUT.md)을 시뮬 월드 좌표로 옮기는 순수 계산. numpy만 쓴다.

좌표계
- 책상 좌표(table, CELL_LAYOUT): X = 책상 앞 가장자리를 따라 베이스 쪽 +, X = 0은 놓는 곳 오른쪽 바깥 가장자리,
  Y = 앞 가장자리에서 안쪽 +, Z = 위. 오른손 좌표계.
- 시뮬 월드(world): 책상 윗면 z = 0, x·y축은 URDF base_link와 같고 원점은 base_link 바로 아래 책상 면.
  base_link 원점은 책상 면에서 BASE_ORIGIN_HEIGHT_M 위다(베이스 메시 바닥이 원점보다 2.4 mm 아래).

베이스가 책상 위 어디에 어느 방향으로 있는지는 실측이 없어 시연으로 구한다(`fit_base_pose`):
시연 29개의 쥔 곳 평균 = 시작 구역 중심, 놓은 곳 평균 = 놓는 곳 중심으로 보고 두 점 강체 맞춤.
방향(yaw)은 따로 확인된다 — 막대는 긴 쪽을 책상 앞 가장자리와 나란히 놓았으므로(ROLLOUT.md),
쥔 순간 턱이 닫히는 방향에 수직인 수평선이 책상 X축이어야 한다(`bar_axis_angle_rad`, 테스트).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from so101core import kinematics as k

MM = 1e-3
BASE_ORIGIN_HEIGHT_M = 0.0024  # 공식 base_link 메시 최저점이 z = −2.4 mm (베이스가 책상 면에 닿음)
BAR_SIZE_M = (0.18, 0.02, 0.04)  # 길이(책상 X와 나란히), 폭(턱이 잡는 쪽), 높이 — 4 × 2 × 18 cm 막대를 옆으로 눕힘
TAPE_WIDTH_M = 0.019

# CELL_LAYOUT.md 2절, 책상 좌표 (x_min, x_max, y_min, y_max), m
PLACE_ZONE_OUTER_M = (-147 * MM, 0.0, 81 * MM, 256 * MM)
START_ZONE_OUTER_M = (50 * MM, 255 * MM, 252 * MM, 342 * MM)
BASE_PLATE_CORNER_M = (126 * MM, 88 * MM)  # 격자판의 존 쪽 모서리 (±8 mm)

# gripper_frame_link는 고정 턱 안쪽 면 위에 있다(gripper_link 좌표 x = −7.9 mm, 메시로 확인). 쥔 물체의 중심은 거기서
# 턱이 열리는 쪽(gripper_link +x)으로 물체 폭의 절반만큼 떨어져 있다.
FIXED_JAW_INNER_NORMAL_GRIPPER = np.array([1.0, 0.0, 0.0])
FIXED_JAW_TIP_BELOW_FRAME_M = 0.0063  # 고정 턱 메시 최저점(z −104.4 mm)이 gripper_frame(−98.1 mm)보다 아래
LOW_MARGIN_M = 0.005  # 턱 끝이 막대 윗면보다 이만큼 위까지는 '막대 높이에 있다'로 본다 (곡면·자세 기울기 여유)

# moving_jaw link 좌표의 턱 끝 근처 한 점 (메시 범위 y −82~10 mm, z −5~43 mm에서 끝쪽). 열림 방향 계산용
JAW_TIP_LOCAL_M = np.array([0.0, -0.075, 0.02])


def inner_rect(outer: tuple[float, float, float, float], tape_m: float = TAPE_WIDTH_M) -> tuple[float, float, float, float]:
    x0, x1, y0, y1 = outer
    return (x0 + tape_m, x1 - tape_m, y0 + tape_m, y1 - tape_m)


def rect_center(rect: tuple[float, float, float, float]) -> np.ndarray:
    return np.array([(rect[0] + rect[1]) / 2, (rect[2] + rect[3]) / 2])


def rot2(yaw_rad: float) -> np.ndarray:
    c, s = np.cos(yaw_rad), np.sin(yaw_rad)
    return np.array([[c, -s], [s, c]])


@dataclass(frozen=True)
class BasePose:
    """table_xy = R(yaw) @ world_xy + t. 단위 m, rad."""

    yaw_rad: float
    t_m: np.ndarray  # (2,)

    def table_to_world(self, table_xy: np.ndarray) -> np.ndarray:
        return rot2(self.yaw_rad).T @ (np.asarray(table_xy, dtype=float) - self.t_m)

    def world_to_table(self, world_xy: np.ndarray) -> np.ndarray:
        return rot2(self.yaw_rad) @ np.asarray(world_xy, dtype=float) + self.t_m

    @property
    def table_x_yaw_in_world_rad(self) -> float:
        """책상 +X축이 월드에서 가리키는 방향(rad)."""
        return -self.yaw_rad


def jaw_open_direction(joints: dict[str, k.Joint]) -> np.ndarray:
    """gripper_link 좌표에서 턱이 열리는 방향 (3,) 단위벡터 (gripper 각도가 커질 때 턱 끝이 움직이는 쪽)."""
    jaw = joints["moving_jaw_so101_v1_link"]

    def tip(angle: float) -> np.ndarray:
        m = np.eye(4)
        m[:3, :3] = k.axis_angle_matrix(jaw.axis, angle)
        return (jaw.origin @ m @ np.append(JAW_TIP_LOCAL_M, 1.0))[:3]

    d = tip(0.4) - tip(0.3)
    return d / np.linalg.norm(d)


def bar_axis_angle_rad(joints: dict[str, k.Joint], jmap: k.LeRobotJointMap, grasp_state: np.ndarray) -> float:
    """쥔 순간 자세에서 막대 긴 축의 월드 방향(rad, −π/2~π/2). 턱 열림 방향에 수직인 수평선."""
    q = jmap.arm_to_urdf_rad(grasp_state)
    d = k.link_pose(joints, q, "gripper_link")[:3, :3] @ jaw_open_direction(joints)
    angle = float(np.arctan2(d[0], -d[1]))  # (−d_y, d_x)의 각도 = 수평 투영을 90° 돌린 방향
    return (angle + np.pi / 2) % np.pi - np.pi / 2


def tcp_world_m(joints: dict[str, k.Joint], jmap: k.LeRobotJointMap, state: np.ndarray) -> np.ndarray:
    """LeRobot 상태 -> 손끝(gripper_frame_link) 월드 위치 (3,) m (책상 면 z = 0)."""
    return jmap.state_to_tcp_m(joints, state) + np.array([0.0, 0.0, BASE_ORIGIN_HEIGHT_M])


def grasp_center_world_m(joints: dict[str, k.Joint], jmap: k.LeRobotJointMap, state: np.ndarray,
                         width_m: float = BAR_SIZE_M[1]) -> np.ndarray:
    """폭 width_m 물체를 쥐었을 때 물체 중심의 월드 위치 (3,) m = 고정 턱 안쪽 면에서 폭의 절반만큼 턱 사이로."""
    q = jmap.arm_to_urdf_rad(state)
    g = k.link_pose(joints, q, "gripper_link")
    frame = k.link_pose(joints, q, "gripper_frame_link")[:3, 3]
    center = frame + g[:3, :3] @ FIXED_JAW_INNER_NORMAL_GRIPPER * (width_m / 2)
    return center + np.array([0.0, 0.0, BASE_ORIGIN_HEIGHT_M])


def bar_start_pose(joints: dict[str, k.Joint], jmap: k.LeRobotJointMap, grasp_state: np.ndarray,
                   clearance_m: float = 0.0) -> tuple[np.ndarray, float]:
    """시연 한 개를 재생할 때 막대 시작 자세: (중심 월드 위치 (3,) m, yaw rad).

    xy = 그 시연의 쥔 순간 두 턱 사이 가운데, z = 막대 높이의 절반(책상 위), yaw = 그 시연의 턱 방향에서 구한 긴 축.
    베이스 맞춤(fit_base_pose)과 무관하게 정한다 — 재생 시험이 셀 배치 오차에 흔들리지 않게.
    clearance_m: 쥔 뒤 자세에서는 막대가 고정 턱에 붙어 있으므로, 시작 위치를 턱 사이 쪽으로 그만큼 더 띄운다.
    """
    center = grasp_center_world_m(joints, jmap, grasp_state, width_m=BAR_SIZE_M[1] + 2 * clearance_m)
    return np.array([center[0], center[1], BAR_SIZE_M[2] / 2]), bar_axis_angle_rad(joints, jmap, grasp_state)


def bar_start_pose_from_approach(joints: dict[str, k.Joint], jmap: k.LeRobotJointMap, states: np.ndarray,
                                 grasp_frame: int, clearance_m: float = 0.005) -> tuple[np.ndarray, float]:
    """시연 궤적에서 막대의 '처음' 자리를 추정한다: (중심 월드 위치 (3,) m, yaw rad).

    쥔 순간 자세는 움직이는 턱이 막대를 고정 턱 쪽으로 밀어 붙인 뒤다. 실물 시연 ep0에서는 팔이 낮게 내려와 있던
    동안(쥐기 70~30프레임 전) 고정 턱 안쪽 면이 최종 막대 자리 안으로 4 mm 들어가 있었다 → 그때 막대는 움직이는 턱 쪽에 더
    가 있었다. 그래서 고정 턱 끝이 막대 윗면(+여유)보다 낮게 있던 프레임들에서 고정 턱 면이 턱 사이 방향(n)으로 가장 멀리 간 곳 + 폭 절반 +
    clearance를 막대 중심으로 둔다. n에 수직인 성분과 yaw는 쥔 순간 값을 쓴다.
    """
    center, yaw = bar_start_pose(joints, jmap, states[grasp_frame])
    q = jmap.arm_to_urdf_rad(states[grasp_frame])
    n = k.link_pose(joints, q, "gripper_link")[:3, :3] @ FIXED_JAW_INNER_NORMAL_GRIPPER
    n_xy = n[:2] / np.linalg.norm(n[:2])
    faces = np.array([tcp_world_m(joints, jmap, s) for s in states[: grasp_frame + 1]])
    # 고정 턱 끝은 기준점보다 6.3 mm 아래 → 끝이 막대 윗면 + 여유보다 낮았던 프레임 (ep0: 기준점 43 mm, 끝 37 mm에서 막대 모서리에 얹힘)
    low = faces[:, 2] - FIXED_JAW_TIP_BELOW_FRAME_M < BAR_SIZE_M[2] + LOW_MARGIN_M
    reach = float(np.max(faces[low, :2] @ n_xy)) if low.any() else float(faces[-1, :2] @ n_xy)
    along = reach + BAR_SIZE_M[1] / 2 + clearance_m
    xy = center[:2] + (along - center[:2] @ n_xy) * n_xy
    return np.array([xy[0], xy[1], center[2]]), yaw


def fit_base_pose(joints: dict[str, k.Joint], jmap: k.LeRobotJointMap,
                  grasp_states: np.ndarray, release_states: np.ndarray) -> BasePose:
    """시연의 쥔 곳·놓은 곳 평균을 두 구역 중심에 맞춘다 (배율 없는 강체, 최소제곱)."""
    g = np.mean([grasp_center_world_m(joints, jmap, s)[:2] for s in grasp_states], axis=0)
    r = np.mean([grasp_center_world_m(joints, jmap, s)[:2] for s in release_states], axis=0)
    table = np.array([rect_center(START_ZONE_OUTER_M), rect_center(PLACE_ZONE_OUTER_M)])
    yaw, t = k.fit_planar_pose(np.array([g, r]), table)
    return BasePose(yaw_rad=yaw, t_m=t)


def zone_corners_world(base: BasePose, rect: tuple[float, float, float, float]) -> np.ndarray:
    """책상 좌표 직사각형 -> 월드 꼭짓점 (4, 2) m, 반시계."""
    x0, x1, y0, y1 = rect
    return np.array([base.table_to_world(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def in_rect_table(base: BasePose, world_xy: np.ndarray, rect: tuple[float, float, float, float]) -> bool:
    x, y = base.world_to_table(world_xy)
    return bool(rect[0] <= x <= rect[1] and rect[2] <= y <= rect[3])
