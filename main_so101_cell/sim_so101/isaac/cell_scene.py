"""SO-101 셀 장면 공용 부품: 책상·구역 테이프·조명, 카메라 (데스크톱 conda `isaacsim`, SimulationApp을 만든 뒤 import).

시연 재생(`replay_demo.py`)과 정면 카메라 확인(`render_front_check.py`)·시뮬 시연 생성이 같은 장면을 쓰도록 모았다.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from isaacsim.core.experimental.materials import PreviewSurfaceMaterial
from isaacsim.core.experimental.objects import Cube, DistantLight, DomeLight
from isaacsim.core.experimental.prims import GeomPrim, XformPrim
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
                              ("start", c.START_ZONE_OUTER_M, [0.05, 0.05, 0.05])):  # 실물은 두 구역 모두 검은 테이프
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


# --- 실물처럼 보이게: 검은 팔, 배경 벽·바닥, 에피소드마다 조명·색 무작위 (docs/07 3.2의 3단계) ---------------------
# 실물 정면 화면(12-21 평가 기준 화면): 위쪽 배경(행 0~170) 평균 밝기 0.21, 책상(행 200~480) 0.62. 12-09 시연은 0.26 / 0.64.
# 실물 팔로워는 검은 필라멘트다. 시뮬 URDF 기본 색(노랑)은 화면에서 가장 큰 물체라 그대로 두면 실물과 크게 다르다.
BACKDROP_TABLE_Y_M = -0.7  # 책상 앞 가장자리(팔 쪽) 너머의 방. 정면 카메라는 노트북에서 팔 쪽을 본다
BACKDROP_SIZE_M = (3.0, 0.02, 2.0)
FLOOR_Z_M = -0.75
# diffuseColor는 선형 값이라 화면(sRGB)보다 어둡게 적는다: 선형 0.03 ≈ 화면 0.19. 첫 시험(12-21)에서 팔 0.02~0.10은
# 자주·청록으로 보였고, 책상 0.70~0.86·배경 0.08~0.35는 실물(책상 0.62, 위쪽 0.21)보다 최대 0.2 밝았다
APPEARANCE_RANGES = {
    "robot_rgb": (0.008, 0.035),  # 검은 PLA
    "backdrop_rgb": (0.05, 0.20),
    "floor_rgb": (0.05, 0.25),
    "table_rgb": (0.50, 0.75),
    "bar_rgb": (0.60, 0.85),
    "dome_intensity": (350.0, 900.0),
    "key_intensity": (800.0, 2200.0),
    "key_tilt_deg": (20.0, 70.0),  # 수직에서 기울기
    "tint": 0.08,  # 채널별 곱하기 ±8 % (어두운 색에서 더하기로 흔들면 색이 바뀐다)
}
NOMINAL_KEY_AZIM_DEG = 0.0  # 평가용 고정 주광 방위 (임의값 — 실물 방 조명 방향은 재지 않았다)


def _material(path: str, rgb: list[float], roughness: float = 0.7) -> PreviewSurfaceMaterial:
    mat = PreviewSurfaceMaterial(path)
    mat.set_input_values("diffuseColor", [rgb])
    mat.set_input_values("roughness", [roughness])
    return mat


class Appearance:
    """배경 벽·바닥을 만들고, 팔·책상·막대·벽·바닥 재질과 조명을 묶어 둔다. randomize()로 에피소드마다 바꾼다."""

    def __init__(self, base: c.BasePose, robot_prim: str, bar_prim: str) -> None:
        yaw = base.table_x_yaw_in_world_rad
        wall = base.table_to_world(np.array([0.0, BACKDROP_TABLE_Y_M]))
        Cube("/World/backdrop", sizes=1.0, positions=[[wall[0], wall[1], FLOOR_Z_M + BACKDROP_SIZE_M[2] / 2]],
             orientations=[yaw_quat_wxyz(yaw)], scales=[list(BACKDROP_SIZE_M)])
        Cube("/World/floor", sizes=1.0, positions=[[0.0, 0.0, FLOOR_Z_M - 0.01]], scales=[[4.0, 4.0, 0.02]])
        self.targets = {"robot": robot_prim, "backdrop": "/World/backdrop", "floor": "/World/floor",
                        "table": "/World/table", "bar": bar_prim}
        self.materials = {}
        for name, prim in self.targets.items():
            self.materials[name] = _material(f"/World/looks/{name}", [0.5, 0.5, 0.5])
            XformPrim(prim).apply_visual_materials(self.materials[name])  # 하위 메시의 재질보다 강하게
        self.dome = DomeLight("/World/dome_light")
        self.key = DistantLight("/World/key_light")
        self.key_xform = XformPrim("/World/key_light")

    def randomize(self, rng: np.random.Generator) -> dict:
        r = APPEARANCE_RANGES
        colors = {}
        for name in self.targets:
            level = rng.uniform(*r[f"{name}_rgb"])
            colors[name] = np.clip(level * (1 + rng.uniform(-r["tint"], r["tint"], 3)), 0.0, 1.0).round(4).tolist()
        dome, key = rng.uniform(*r["dome_intensity"]), rng.uniform(*r["key_intensity"])
        tilt_deg, azim = rng.uniform(*r["key_tilt_deg"]), rng.uniform(0, 2 * np.pi)
        return self._apply(colors, dome, key, tilt_deg, azim)

    def nominal(self) -> dict:
        """정책 평가용 고정 겉모습: 각 범위의 가운데, 색조 없음, 주광은 NOMINAL_KEY_AZIM_DEG에서 범위 가운데 기울기."""
        r = APPEARANCE_RANGES
        colors = {name: [round(float(np.mean(r[f"{name}_rgb"])), 4)] * 3 for name in self.targets}
        return self._apply(colors, float(np.mean(r["dome_intensity"])), float(np.mean(r["key_intensity"])),
                           float(np.mean(r["key_tilt_deg"])), np.radians(NOMINAL_KEY_AZIM_DEG))

    def _apply(self, colors: dict[str, list[float]], dome: float, key: float, tilt_deg: float, azim: float) -> dict:
        for name, rgb in colors.items():
            self.materials[name].set_input_values("diffuseColor", [rgb])
        self.dome.set_intensities(float(dome))
        self.key.set_intensities(float(key))
        tilt = np.radians(tilt_deg)
        # DistantLight는 자기 −Z 방향으로 빛을 보낸다: z축을 위로 기울인 방향으로 돌린다
        q_azim = [float(np.cos(azim / 2)), 0.0, 0.0, float(np.sin(azim / 2))]
        q_tilt = [float(np.cos(tilt / 2)), float(np.sin(tilt / 2)), 0.0, 0.0]
        w1, x1, y1, z1 = q_azim
        w2, x2, y2, z2 = q_tilt
        q = [w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
             w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2]
        self.key_xform.set_world_poses(orientations=[q])
        chosen = dict(colors)
        chosen.update({"dome": round(float(dome)), "key": round(float(key)), "key_tilt_deg": round(float(tilt_deg), 1),
                       "key_azim_deg": round(float(np.degrees(azim)), 1)})
        return chosen

