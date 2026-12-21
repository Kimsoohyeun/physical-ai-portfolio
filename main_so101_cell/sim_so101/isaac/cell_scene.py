"""SO-101 셀 장면 공용 부품: 책상·구역 테이프·조명, 카메라 (데스크톱 conda `isaacsim`, SimulationApp을 만든 뒤 import).

시연 재생(`replay_demo.py`)과 정면 카메라 확인(`render_front_check.py`)·시뮬 시연 생성이 같은 장면을 쓰도록 모았다.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from isaacsim.core.experimental.objects import Cube, DistantLight, DomeLight
from isaacsim.core.experimental.prims import GeomPrim
from isaacsim.sensors.experimental.rtx import CameraSensor, RtxCamera

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from so101core import cell as c  # noqa: E402

TABLE_SIZE_M = (1.2, 0.8, 0.04)  # 책상 좌표 X −0.6~0.6, Y 0~0.8
ZONE_VIS_THICK_M = 0.0004  # 테이프 보기용 (충돌 없음)
IMAGE_HW = (480, 640)  # 실물 데이터셋 observation.images.* 와 같다
H_APERTURE_MM = 20.955  # USD 기본 수평 조리개. 초점거리(mm) = 초점거리(px) × 조리개 / 화면 폭
# USD 카메라는 −Z를 보고 +Y가 화면 위다. OpenCV 카메라(z 앞, y 아래)와 y·z 부호가 반대
CV_TO_USD_CAMERA = np.diag([1.0, -1.0, -1.0])


def yaw_quat_wxyz(yaw: float) -> list[float]:
    return [float(np.cos(yaw / 2)), 0.0, 0.0, float(np.sin(yaw / 2))]


def to_np(x) -> np.ndarray:
    return np.asarray(x.numpy() if hasattr(x, "numpy") else x)


def matrix_to_quat_wxyz(m: np.ndarray) -> list[float]:
    """회전 행렬 (3, 3) → 쿼터니언 [w, x, y, z]."""
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = np.sqrt(tr + 1.0) * 2
        q = [s / 4, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [(m[2, 1] - m[1, 2]) / s, s / 4, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s]
    elif m[1, 1] > m[2, 2]:
        s = np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, s / 4, (m[1, 2] + m[2, 1]) / s]
    else:
        s = np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, s / 4]
    return [float(v) for v in q]


def look_at_rotation(eye: np.ndarray, target: np.ndarray, up=(0.0, 0.0, 1.0)) -> np.ndarray:
    """USD 카메라 축 → 월드 축 (3, 3): eye에서 target을 본다."""
    f = target - eye
    f = f / np.linalg.norm(f)
    r = np.cross(f, up)
    r = r / np.linalg.norm(r)
    return np.column_stack([r, np.cross(r, f), -f])


def build_cell(base: c.BasePose) -> None:
    table_yaw = base.table_x_yaw_in_world_rad
    center = base.table_to_world(np.array([0.0, TABLE_SIZE_M[1] / 2]))
    Cube("/World/table", sizes=1.0, positions=[[center[0], center[1], -TABLE_SIZE_M[2] / 2]],
         orientations=[yaw_quat_wxyz(table_yaw)], scales=[list(TABLE_SIZE_M)], colors=[[0.80, 0.78, 0.74]])
    GeomPrim("/World/table", apply_collision_apis=True)
    for name, rect, color in (("place", c.PLACE_ZONE_OUTER_M, [0.05, 0.05, 0.05]),
                              ("start", c.START_ZONE_OUTER_M, [0.55, 0.55, 0.55])):
        x0, x1, y0, y1 = rect
        t = c.TAPE_WIDTH_M
        strips = {  # 바깥 테두리를 테이프 폭으로 4줄
            "front": ((x0 + x1) / 2, y0 + t / 2, x1 - x0, t), "back": ((x0 + x1) / 2, y1 - t / 2, x1 - x0, t),
            "left": (x0 + t / 2, (y0 + y1) / 2, t, y1 - y0), "right": (x1 - t / 2, (y0 + y1) / 2, t, y1 - y0),
        }
        for side, (cx, cy, sx, sy) in strips.items():
            w = base.table_to_world(np.array([cx, cy]))
            Cube(f"/World/zones/{name}_{side}", sizes=1.0, positions=[[w[0], w[1], ZONE_VIS_THICK_M / 2]],
                 orientations=[yaw_quat_wxyz(table_yaw)], scales=[[sx, sy, ZONE_VIS_THICK_M]], colors=[color])
    DomeLight("/World/dome_light").set_intensities(600.0)
    DistantLight("/World/key_light").set_intensities(1500.0)


def make_camera(path: str, position: np.ndarray, r_world_from_usd_cam: np.ndarray, focal_px: float,
                image_hw: tuple[int, int] = IMAGE_HW) -> CameraSensor:
    """핀홀 카메라. focal_px는 화면 폭 image_hw[1] 기준 픽셀 초점거리, 주점은 화면 가운데."""
    cam = RtxCamera(path, positions=[np.asarray(position, dtype=float).tolist()],
                    orientations=[matrix_to_quat_wxyz(r_world_from_usd_cam)])
    cam.camera.set_apertures(horizontal_apertures=[H_APERTURE_MM], vertical_apertures=[H_APERTURE_MM * image_hw[0] / image_hw[1]])
    cam.camera.set_focal_lengths([focal_px * H_APERTURE_MM / image_hw[1]])
    cam.camera.set_clipping_ranges(0.01, 5.0)
    return CameraSensor(cam, resolution=image_hw, annotators=["rgb"])
