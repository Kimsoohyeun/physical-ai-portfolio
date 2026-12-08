"""P2 Isaac 작업 셀: Franka + 테이블 + 부품(STL) + 트레이 + 고정 탑뷰 카메라 + 조명 (06 문서 2절).

데스크톱 Isaac Sim 6.2 환경(conda `isaacsim`)에서만 import 한다. `SimulationApp`을 먼저 만든 뒤 import 할 것.
시드 → 초기 상태 계산은 `p2core.episode`(순수 모듈)가 하고, 이 파일은 그 결과를 장면에 옮기기만 한다.

사용하는 API는 Isaac Sim 6 신규 계열(`isaacsim.core.experimental.*`, `isaacsim.sensors.experimental.rtx`).
설치된 패키지의 skills(isaac-camera, manipulation-ik)와 robot_motion 예제 코드로 확인했다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from isaacsim.core.experimental.objects import Cube, DistantLight, DomeLight
from isaacsim.core.experimental.prims import Articulation, GeomPrim, RigidPrim, XformPrim
from isaacsim.core.experimental.utils import stage as stage_utils
from isaacsim.core.simulation_manager import SimulationManager
from isaacsim.sensors.experimental.rtx import CameraSensor, RtxCamera
from isaacsim.storage.native import get_assets_root_path
from pxr import Gf, Sdf, UsdGeom, UsdShade, Vt

from p2core.episode import EpisodeConfig
from p2core.geometry import distant_light_quat_wxyz, quat_from_axis_angle_wxyz, table_to_world, yaw_quat_wxyz
from p2core.stl_mesh import load_centered_mesh

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "p2.yaml"

PART_ROOT = "/World/parts"
CAMERA_PATH = "/World/top_camera"
_IMAGE_UP_TO_YAW_DEG = {"+X": -90.0, "-X": 90.0, "+Y": 0.0, "-Y": 180.0}


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


@dataclass
class PartPrim:
    path: str
    rigid: RigidPrim
    half_height_m: float


class P2Scene:
    """장면을 한 번 만들고, 에피소드마다 `apply_episode`로 부품·조명·로봇만 바꾼다."""

    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.area_center = tuple(cfg["work_area"]["center_world_m"])
        self.parts: dict[str, PartPrim] = {}
        self.distractor_pool: dict[str, list[PartPrim]] = {}
        self.active_distractors: dict[str, PartPrim] = {}
        self.robot: Articulation | None = None
        self.key_light: DistantLight | None = None
        self.camera_sensor: CameraSensor | None = None

    # ---------- 만들기 (play 전에 한 번) ----------
    def build(self, with_distractors: bool = False) -> None:
        phys = self.cfg["physics"]
        SimulationManager.setup_simulation(dt=phys["dt_s"], device=phys["device"])
        stage_utils.create_new_stage(template="empty")  # 기본 조명·바닥이 섞이지 않게 빈 장면에서 시작
        self._build_table()
        self._build_tray()
        self._build_lights()
        self._build_robot()
        self._build_part("block")
        if with_distractors:
            self._build_distractor_pool()
        self._build_camera()

    def _build_table(self) -> None:
        t = self.cfg["table"]
        sx, sy, sz = t["size_m"]
        cx, cy = t["center_xy_m"]
        # Cube(sizes=1) + scales: 크기 1 m 상자를 늘려서 상판을 만든다 (robot_motion 예제와 같은 방식)
        Cube("/World/table", sizes=1.0, positions=[cx, cy, -sz / 2.0], scales=[sx, sy, sz], colors=[t["color_rgb"]])
        GeomPrim("/World/table", apply_collision_apis=True)  # 강체 아님 = 고정된 충돌체

    def _build_tray(self) -> None:
        tr = self.cfg["tray"]
        cx, cy = tr["center_table_m"]
        hx, hy = tr["inner_half_m"]
        h, w = tr["wall_height_m"], tr["wall_thickness_m"]
        center = table_to_world(cx, cy, h / 2.0, self.area_center)
        # 벽 4개: (이름, 중심 오프셋 x, y, 크기 x, y)
        walls = [
            ("x_pos", hx + w / 2, 0.0, w, 2 * hy + 2 * w),
            ("x_neg", -hx - w / 2, 0.0, w, 2 * hy + 2 * w),
            ("y_pos", 0.0, hy + w / 2, 2 * hx, w),
            ("y_neg", 0.0, -hy - w / 2, 2 * hx, w),
        ]
        for name, ox, oy, sx, sy in walls:
            path = f"/World/tray/wall_{name}"
            Cube(path, sizes=1.0, positions=[center[0] + ox, center[1] + oy, center[2]], scales=[sx, sy, h],
                 colors=[tr["color_rgb"]])
            GeomPrim(path, apply_collision_apis=True)

    def _build_lights(self) -> None:
        lc = self.cfg["lighting"]
        DomeLight("/World/dome_light").set_intensities(lc["dome_light_intensity"])
        self.key_light = DistantLight("/World/key_light")
        self.key_light.set_enabled_color_temperatures(True)

    def _build_robot(self) -> None:
        rc = self.cfg["robot"]
        assets_root = get_assets_root_path()
        if assets_root is None:
            raise RuntimeError("Isaac 에셋 루트를 찾지 못했다 (isaac-sim-assets skill 참고)")
        variants = [tuple(v) for v in rc["variants"]]
        stage_utils.add_reference_to_stage(assets_root + rc["asset_path"], rc["prim_path"], variants=variants)
        XformPrim(rc["prim_path"], positions=rc["base_position_m"], orientations=[1.0, 0.0, 0.0, 0.0],
                  reset_xform_op_properties=True)
        self.robot = Articulation(rc["prim_path"])

    def _build_part(
        self, name: str, prim_name: str | None = None, color_rgb: list[float] | None = None,
        start_world: np.ndarray | None = None, register_target: bool = True,
    ) -> PartPrim:
        pc = self.cfg["part"]
        mesh = load_centered_mesh(REPO_ROOT / pc["stl_dir"] / f"{name}.stl")
        path = f"{PART_ROOT}/{prim_name or name}"
        stage = stage_utils.get_current_stage(backend="usd")
        UsdGeom.Xform.Define(stage, path)
        geom = UsdGeom.Mesh.Define(stage, f"{path}/mesh")
        geom.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float, v)) for v in mesh.vertices_m]))
        geom.CreateFaceVertexCountsAttr(Vt.IntArray([3] * len(mesh.faces)))
        geom.CreateFaceVertexIndicesAttr(Vt.IntArray([int(i) for i in mesh.faces.reshape(-1)]))
        geom.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)  # 각진 부품: 부드럽게 만들지 않는다
        self._bind_color(stage, geom.GetPrim(), f"{path}/material", color_rgb or pc["color_rgb"])

        collider = GeomPrim(f"{path}/mesh", apply_collision_apis=True)
        collider.set_collision_approximations("convexHull")
        half_h = float(mesh.size_m[2]) / 2.0
        # 처음 위치를 작업 영역 중심 위로 둔다 (원점에 두면 로봇 받침과 겹친 채로 물리가 시작된다)
        start = start_world if start_world is not None else table_to_world(
            0.0, 0.0, half_h + pc["drop_clearance_m"], self.area_center
        )
        rigid = RigidPrim(path, densities=pc["density_kg_m3"], positions=[start.tolist()], reset_xform_op_properties=True)
        part_prim = PartPrim(path, rigid, half_h)
        if register_target:
            self.parts[name] = part_prim
        return part_prim

    def _build_distractor_pool(self) -> None:
        """방해물 조건(P2 5단계): 카메라·로봇 밖 대기 선반에 방해물 풀을 미리 생성한다."""
        pc = self.cfg["part"]
        pool_n = int(pc.get("distractor_pool_per_type", 3))
        colors = pc.get("distractor_colors_rgb", {})
        # 카메라 시야·로봇 도달 범위 밖(x=2.0, y=2.0)에 대기 선반 생성
        Cube("/World/distractor_shelf", sizes=1.0, positions=[2.0, 2.0, -0.02], scales=[1.5, 1.5, 0.04],
             colors=[[0.3, 0.3, 0.3]])
        GeomPrim("/World/distractor_shelf", apply_collision_apis=True)
        slot = 0
        for ptype in ("disc", "washer", "rod"):
            self.distractor_pool[ptype] = []
            for k in range(pool_n):
                park = np.array([1.6 + 0.12 * (slot % 5), 1.6 + 0.12 * (slot // 5), 0.01], dtype=np.float64)
                prim = self._build_part(
                    ptype, prim_name=f"distractor_{ptype}_{k}",
                    color_rgb=colors.get(ptype), start_world=park, register_target=False,
                )
                self.distractor_pool[ptype].append(prim)
                slot += 1

    @staticmethod
    def _bind_color(stage, prim, mat_path: str, rgb: list[float]) -> None:
        material = UsdShade.Material.Define(stage, mat_path)
        shader = UsdShade.Shader.Define(stage, f"{mat_path}/shader")
        shader.CreateIdAttr("UsdPreviewSurface")
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*rgb))
        shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.8)  # 무광 PLA
        material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
        UsdShade.MaterialBindingAPI.Apply(prim).Bind(material)

    def _build_camera(self) -> None:
        cc = self.cfg["camera"]
        pos = table_to_world(*cc["position_table_m"], self.area_center)
        # USD 카메라는 -Z를 바라보고 화면 위쪽이 +Y. 회전 없이도 아래를 본다 → z축으로만 돌려 화면 위쪽을 맞춘다
        yaw_deg = _IMAGE_UP_TO_YAW_DEG[cc["image_up_world_axis"]]
        quat = quat_from_axis_angle_wxyz((0.0, 0.0, 1.0), math.radians(yaw_deg))
        cam = RtxCamera(CAMERA_PATH, tick_rate=cc["tick_rate_hz"], positions=[pos.tolist()], orientations=[quat.tolist()])
        h_px, w_px = cc["resolution_hw"]
        h_ap = cc["horizontal_aperture"]
        focal = h_ap / 2.0 / math.tan(math.radians(cc["horizontal_fov_deg"]) / 2.0)
        cam.camera.set_apertures(horizontal_apertures=[h_ap], vertical_apertures=[h_ap * h_px / w_px])  # 정사각 픽셀
        cam.camera.set_focal_lengths([focal])
        cam.camera.set_clipping_ranges(*cc["clipping_m"])
        self.camera_sensor = CameraSensor(cam, resolution=(h_px, w_px), annotators=["rgb"])

    # ---------- play 뒤 ----------
    def init_after_play(self) -> None:
        """관절 기본 자세를 정한다 (play 뒤에 물리 뷰가 생겨야 관절 이름을 읽을 수 있다)."""
        rc = self.cfg["robot"]
        names = list(self.robot.dof_names)
        q = np.zeros(len(names), dtype=np.float32)
        for joint, value in rc["home_joint_positions_rad"].items():
            q[names.index(joint)] = value
        self.robot.set_default_state(
            positions=rc["base_position_m"], orientations=[1.0, 0.0, 0.0, 0.0],
            dof_positions=q, dof_velocities=np.zeros_like(q), dof_efforts=np.zeros_like(q),
        )

    def apply_episode(self, ep: EpisodeConfig) -> None:
        """시드로 만든 초기 상태를 장면에 옮긴다: 로봇 기본 자세, 부품 자세, 조명."""
        self.robot.reset_to_default_state()
        self.robot.set_dof_position_targets(self.robot.get_dof_positions())
        self.active_distractors = {}
        if ep.distractors:
            if not self.distractor_pool:
                raise RuntimeError("방해물 조건을 쓰려면 scene.build(with_distractors=True)로 생성해야 한다")
            used_per_type: dict[str, int] = {}
            for idx, d in enumerate(ep.distractors):
                k = used_per_type.get(d.part, 0)
                used_per_type[d.part] = k + 1
                prim = self.distractor_pool[d.part][k]
                dz = prim.half_height_m + self.cfg["part"]["drop_clearance_m"]
                dpos = table_to_world(d.pose.x_m, d.pose.y_m, dz, self.area_center)
                prim.rigid.set_world_poses(positions=[dpos.tolist()], orientations=[yaw_quat_wxyz(d.pose.yaw_rad).tolist()])
                prim.rigid.set_velocities(linear_velocities=[[0.0, 0.0, 0.0]], angular_velocities=[[0.0, 0.0, 0.0]])
                self.active_distractors[f"{d.part}_{idx}"] = prim
            # 쓰지 않는 풀 부품은 대기 선반으로 돌려놓는다
            slot = 0
            for ptype, prims in self.distractor_pool.items():
                used_n = used_per_type.get(ptype, 0)
                for prim in prims[used_n:]:
                    park = [1.6 + 0.12 * (slot % 5), 1.6 + 0.12 * (slot // 5), prim.half_height_m + 0.002]
                    prim.rigid.set_world_poses(positions=[park], orientations=[[1.0, 0.0, 0.0, 0.0]])
                    prim.rigid.set_velocities(linear_velocities=[[0.0, 0.0, 0.0]], angular_velocities=[[0.0, 0.0, 0.0]])
                    slot += 1
        elif self.distractor_pool:
            slot = 0
            for prims in self.distractor_pool.values():
                for prim in prims:
                    park = [1.6 + 0.12 * (slot % 5), 1.6 + 0.12 * (slot // 5), prim.half_height_m + 0.002]
                    prim.rigid.set_world_poses(positions=[park], orientations=[[1.0, 0.0, 0.0, 0.0]])
                    prim.rigid.set_velocities(linear_velocities=[[0.0, 0.0, 0.0]], angular_velocities=[[0.0, 0.0, 0.0]])
                    slot += 1
        part = self.parts[ep.target.part]
        p = ep.target.pose
        z = part.half_height_m + self.cfg["part"]["drop_clearance_m"]
        pos = table_to_world(p.x_m, p.y_m, z, self.area_center)
        part.rigid.set_world_poses(positions=[pos.tolist()], orientations=[yaw_quat_wxyz(p.yaw_rad).tolist()])
        part.rigid.set_velocities(linear_velocities=[[0.0, 0.0, 0.0]], angular_velocities=[[0.0, 0.0, 0.0]])

        lt, lc = ep.lighting, self.cfg["lighting"]
        self.key_light.set_intensities(lc["key_light_intensity"] * lt.intensity_scale)
        self.key_light.set_color_temperatures(lt.color_temp_k)
        self.key_light.set_world_poses(orientations=[distant_light_quat_wxyz(lt.azimuth_deg, lt.elevation_deg).tolist()])

    def part_pose_table(self, name: str = "block") -> np.ndarray:
        """부품 자세 (7,) = 테이블 좌표 xyz (m) + 쿼터니언 wxyz. 판정(`judge.py`) 입력과 같은 형태."""
        return self.prim_pose_table(self.parts[name])

    def prim_pose_table(self, prim: PartPrim) -> np.ndarray:
        pos, quat = prim.rigid.get_world_poses()
        pos = pos.numpy()[0] - np.asarray(self.area_center)
        return np.concatenate([pos, quat.numpy()[0]])

    def capture_rgb(self) -> np.ndarray | None:
        """탑뷰 RGB (H, W, 3) uint8. 아직 프레임이 없으면 None."""
        data, _info = self.camera_sensor.get_data("rgb")
        if data is None:
            return None
        img = data.numpy()
        return img[..., :3].astype(np.uint8) if img.size else None
