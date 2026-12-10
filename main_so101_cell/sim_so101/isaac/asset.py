"""SO-101 URDF → Isaac USD 변환과 불러오기 (데스크톱 conda `isaacsim`, SimulationApp을 만든 뒤 import).

- URDF: 공식 카메라 판(`so101_new_calib_camera.urdf`)에서 관절 한계만 넓힌 사본(LOG-020). 없으면 만든다.
- 충돌 모양: 'Convex Decomposition'. 기본 'Convex Hull'은 고정 턱과 그리퍼 몸통 사이 빈 곳까지 메워 막대가 턱 사이에 못 들어간다.
  `collision_type`은 `collision_from_visuals=True`일 때만 쓰인다(변환기 소스 확인, LOG-021). 이 URDF는 충돌·보기 메시가 같은 파일이다.
- 불러올 때 `Physics=physx` 변형을 골라야 관절이 생긴다(LOG-019).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from isaacsim.asset.importer.urdf import URDFImporter, URDFImporterConfig
from isaacsim.core.experimental.utils import stage as stage_utils

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from so101core import kinematics as k  # noqa: E402

OFFICIAL_URDF = Path.home() / "tools/SO-ARM100/Simulation/SO101/so101_new_calib_camera.urdf"
WIDE_URDF = Path.home() / "isaac_runs/so101_urdf/so101_new_calib_camera_wide.urdf"
USD_ROOT = Path.home() / "isaac_runs" / "so101_usd"
COLLISION_TYPE = "Convex Decomposition"
IMPORT_STIFFNESS = 800.0  # Nm/rad — 변환 때 넣는 기본값. 셀은 불러온 뒤 set_dof_gains로 바꾼다
IMPORT_DAMPING = 40.0


def ensure_wide_urdf(official: Path = OFFICIAL_URDF, wide: Path = WIDE_URDF) -> Path:
    if not wide.exists():
        k.widen_urdf_limits(official, wide, k.calibrated_limits_rad(), mesh_dir=official.resolve().parent)
    return wide


def ensure_usd(urdf: Path, usd_root: Path = USD_ROOT, reimport: bool = False, tag: str = "decomp") -> Path:
    """URDF -> USD. 출력: <usd_root>/<tag>/<URDF 이름>/<URDF 이름>.usda (있으면 다시 만들지 않는다)."""
    out_dir = usd_root / tag
    top = out_dir / urdf.stem / f"{urdf.stem}.usda"
    if top.exists() and not reimport:
        return top
    if top.parent.exists():
        shutil.rmtree(top.parent)  # 변환기는 폴더가 있으면 '_1'을 붙여 새로 만든다 → 이전 변환 결과(Git 밖 생성물)를 지운다
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = URDFImporterConfig(
        urdf_path=str(urdf), usd_path=str(out_dir), merge_fixed_joints=False, fix_base=True,
        collision_from_visuals=True, collision_type=COLLISION_TYPE,
        joint_drive_type="force", joint_target_type="position",
        override_joint_stiffness=IMPORT_STIFFNESS, override_joint_damping=IMPORT_DAMPING, robot_type="Manipulator",
    )
    out = Path(URDFImporter(cfg).import_urdf())
    if out != top:
        raise RuntimeError(f"변환 결과 위치가 예상과 다르다: {out} (예상 {top})")
    return top


def add_robot(usd: Path, prim_path: str, position_m: list[float]) -> None:
    from isaacsim.core.experimental.prims import XformPrim

    stage_utils.add_reference_to_stage(str(usd), prim_path, variants=[("Physics", "physx")])
    XformPrim(prim_path, positions=[position_m], orientations=[[1.0, 0.0, 0.0, 0.0]], reset_xform_op_properties=True)
