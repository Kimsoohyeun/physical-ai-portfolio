"""쿼터니언·좌표 변환 (Isaac 없이 도는 순수 함수).

쿼터니언 순서는 Isaac Sim 6 API와 같은 **wxyz** (w가 앞). 각도 단위는 함수 이름에 적는다(_rad / _deg).
"""

from __future__ import annotations

import math

import numpy as np


def quat_from_axis_angle_wxyz(axis: tuple[float, float, float], angle_rad: float) -> np.ndarray:
    a = np.asarray(axis, dtype=np.float64)
    a = a / np.linalg.norm(a)
    half = angle_rad / 2.0
    return np.array([math.cos(half), *(a * math.sin(half))], dtype=np.float64)


def quat_mul_wxyz(q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
    """q1 ⊗ q2 — q2를 먼저 돌리고 그다음 q1을 돌린 회전."""
    w1, x1, y1, z1 = q1
    w2, x2, y2, z2 = q2
    return np.array(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ],
        dtype=np.float64,
    )


def rotate_vec_wxyz(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    """쿼터니언 q로 벡터 v를 돌린다."""
    qv = np.array([0.0, *v], dtype=np.float64)
    q_conj = q * np.array([1.0, -1.0, -1.0, -1.0])
    return quat_mul_wxyz(quat_mul_wxyz(q, qv), q_conj)[1:]


def yaw_quat_wxyz(yaw_rad: float) -> np.ndarray:
    """z축(위쪽) 회전. 부품의 yaw를 Isaac 자세로 바꿀 때 쓴다."""
    return quat_from_axis_angle_wxyz((0.0, 0.0, 1.0), yaw_rad)


def distant_light_quat_wxyz(azimuth_deg: float, elevation_deg: float) -> np.ndarray:
    """멀리 있는 광원(태양형)의 자세.

    USD DistantLight는 자기 좌표의 -Z 방향으로 빛을 쏜다. 광원이 방위각 azimuth(+X에서 반시계),
    고도 elevation(테이블 면에서 위로)에 있을 때, 광원의 +Z가 그 광원 쪽을 가리키게 돌린다:
    먼저 y축으로 (90° - 고도)만큼 기울이고, 그다음 z축으로 방위각만큼 돌린다.
    """
    tilt = quat_from_axis_angle_wxyz((0.0, 1.0, 0.0), math.radians(90.0 - elevation_deg))
    spin = quat_from_axis_angle_wxyz((0.0, 0.0, 1.0), math.radians(azimuth_deg))
    return quat_mul_wxyz(spin, tilt)


def table_to_world(x_m: float, y_m: float, z_m: float, area_center_world_m: tuple[float, float, float]) -> np.ndarray:
    """테이블 좌표(작업 영역 A 중심 = 원점, `episode.py`) → Isaac 월드 좌표. 축 방향은 같고 원점만 옮긴다."""
    cx, cy, cz = area_center_world_m
    return np.array([x_m + cx, y_m + cy, z_m + cz], dtype=np.float64)
