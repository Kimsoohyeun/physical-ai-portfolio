"""SO-101 URDF → USD 변환, 그리고 Isaac 관절 자세가 so101core 정기구학과 같은지 확인한다 (데스크톱, conda `isaacsim`).

실행 (저장소 밖 폴더에서 — Isaac이 현재 폴더에 덤프 파일을 남길 수 있다):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_so101/isaac/import_check.py --headless

- URDF: 메시가 있는 공식 `~/tools/SO-ARM100/Simulation/SO101/so101_new_calib_camera.urdf`(손목 카메라 공식 마운트 판,
  저장소 사본과 같은 커밋)에서
  관절 한계만 실물 캘리브레이션 범위로 넓힌 사본(`tools/make_wide_urdf.py`, 없으면 여기서 만든다)을 쓴다.
  공식 한계(wrist_flex ±95°)로는 시연 프레임의 76 %를 못 낸다.
- USD는 `~/isaac_runs/so101_usd/`에 만든다 (Git 밖).
- 판정: 시험 자세마다 Isaac이 실제로 간 관절각을 so101core 정기구학에 넣은 gripper_link 자세와 Isaac의 gripper_link 자세의
  위치 차이 < POS_TOL_M, 회전 차이 < ROT_TOL_DEG. 그리고 한계에 걸려 잘린 자세를 놓치지 않도록
  명령 자세가 모두 Isaac 관절 한계 안이고, 관절별 추종 오차(명령 − 실제) < TRACK_TOL_DEG 이어야 한다.
  시험 자세 = 0 자세, 실물 시연 3개의 쥔 순간·놓기 직전(LeRobot deg → URDF rad), 관절 한계 안 임의 자세 5개.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from isaacsim import SimulationApp

parser = argparse.ArgumentParser()
parser.add_argument("--headless", action="store_true")
parser.add_argument("--official-urdf", type=Path,
                    default=Path.home() / "tools/SO-ARM100/Simulation/SO101/so101_new_calib_camera.urdf")
parser.add_argument("--urdf", type=Path, default=Path.home() / "isaac_runs/so101_urdf/so101_new_calib_camera_wide.urdf")
parser.add_argument("--usd-dir", type=Path, default=Path.home() / "isaac_runs" / "so101_usd")
parser.add_argument("--reimport", action="store_true", help="USD가 있어도 다시 만든다")
args, _ = parser.parse_known_args()

t_start = time.time()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402  (SimulationApp 뒤에 import)
import numpy as np  # noqa: E402
from isaacsim.asset.importer.urdf import URDFImporter, URDFImporterConfig  # noqa: E402
from isaacsim.core.experimental.prims import Articulation, RigidPrim  # noqa: E402
from isaacsim.core.experimental.utils import stage as stage_utils  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402

SIM_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM_ROOT))
from so101core import kinematics as k  # noqa: E402

ROBOT_PRIM = "/World/so101"
DRIVE_STIFFNESS = 800.0  # Nm/rad — 자세 비교용으로 단단하게 (실물 서보 값 맞추기는 다음 단계)
DRIVE_DAMPING = 40.0
SETTLE_STEPS = 30  # 순간이동 뒤 물리 스텝 (0.5 s @ 60 Hz)
POS_TOL_M = 0.002
ROT_TOL_DEG = 1.0
TRACK_TOL_DEG = 3.0  # 강한 구동 이득에서 중력 처짐만 남아야 한다
N_RANDOM = 5
DEMO_EPISODES = 3


def import_usd() -> Path:
    if not args.urdf.exists():
        k.widen_urdf_limits(args.official_urdf, args.urdf, k.calibrated_limits_rad(),
                            mesh_dir=args.official_urdf.resolve().parent)
    # 변환기는 <usd-dir>/<로봇 이름>/<로봇 이름>.usda 에 최상위 파일을 쓰고, payloads/ 아래에 나머지를 둔다
    top = args.usd_dir / args.urdf.stem / f"{args.urdf.stem}.usda"
    if top.exists() and not args.reimport:
        return top
    args.usd_dir.mkdir(parents=True, exist_ok=True)
    cfg = URDFImporterConfig(
        urdf_path=str(args.urdf), usd_path=str(args.usd_dir), merge_fixed_joints=False, fix_base=True,
        joint_drive_type="force", joint_target_type="position",
        override_joint_stiffness=DRIVE_STIFFNESS, override_joint_damping=DRIVE_DAMPING, robot_type="Manipulator",
    )
    return Path(URDFImporter(cfg).import_urdf())


def test_poses(joints: dict[str, k.Joint]) -> list[tuple[str, dict[str, float]]]:
    poses: list[tuple[str, dict[str, float]]] = [("zero", {})]
    jmap = k.LeRobotJointMap.from_calibration()
    data = json.loads((SIM_ROOT / "so101core/tests/data/so101_bar_v1_grasp_release.json").read_text(encoding="utf-8"))
    for e in data["episodes"][:DEMO_EPISODES]:
        for tag in ("grasp", "release"):
            state = np.array(e[f"{tag}_state"])
            q = jmap.arm_to_urdf_rad(state)
            q["gripper"] = jmap.gripper_to_urdf_rad(state[5])
            poses.append((f"ep{e['episode_index']}_{tag}", q))
    rng = np.random.default_rng(0)
    revolute = {j.name: j for j in joints.values() if j.kind == "revolute"}
    for i in range(N_RANDOM):
        poses.append((f"random{i}", {n: float(rng.uniform(j.lower_rad, j.upper_rad)) * 0.8 for n, j in revolute.items()}))
    return poses


def rot_deg(a: np.ndarray, b: np.ndarray) -> float:
    c = (np.trace(a.T @ b) - 1) / 2
    return float(np.degrees(np.arccos(np.clip(c, -1, 1))))


def quat_wxyz_to_matrix(q: np.ndarray) -> np.ndarray:
    w, x, y, z = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def main() -> None:
    usd = import_usd()
    print(f"[check] USD {usd} ({time.time() - t_start:.1f}s)", flush=True)
    SimulationManager.setup_simulation(dt=1 / 60, device="cpu")
    stage_utils.create_new_stage(template="empty")
    # 변환 결과는 물리 변형(variant)을 고르지 않으면 'none'이라 관절이 없다
    stage_utils.add_reference_to_stage(str(usd), ROBOT_PRIM, variants=[("Physics", "physx")])
    robot = Articulation(ROBOT_PRIM)
    app_utils.play()
    simulation_app.update()

    names = list(robot.dof_names)
    link_paths = robot.link_paths[0]
    gripper_path = next(p for p in link_paths if p.endswith("/gripper_link"))
    gripper = RigidPrim(gripper_path)
    camera_paths = [p for p in link_paths if p.endswith(f"/{k.WRIST_CAMERA_LINK}")]
    camera = RigidPrim(camera_paths[0]) if camera_paths else None
    print(f"[check] dof {names}", flush=True)
    print(f"[check] links {[p.rsplit('/', 1)[-1] for p in link_paths]}", flush=True)
    lims = robot.get_dof_limits()
    lims = [np.asarray(x.numpy() if hasattr(x, "numpy") else x).reshape(-1) for x in lims]

    joints = k.load_urdf(args.urdf)
    limit_err = max(
        max(abs(lims[0][names.index(j.name)] - j.lower_rad), abs(lims[1][names.index(j.name)] - j.upper_rad))
        for j in joints.values() if j.kind == "revolute"
    )
    rows = []
    for tag, q in test_poses(joints):
        vec = np.array([q.get(n, 0.0) for n in names], dtype=np.float32)[None, :]
        in_limits = bool(np.all(vec[0] >= lims[0] - 1e-5) and np.all(vec[0] <= lims[1] + 1e-5))
        robot.set_dof_positions(vec)
        robot.set_dof_position_targets(vec)
        for _ in range(SETTLE_STEPS):
            simulation_app.update()
        pos, quat = gripper.get_world_poses()
        pos = np.asarray(pos.numpy() if hasattr(pos, "numpy") else pos).reshape(3)
        quat = np.asarray(quat.numpy() if hasattr(quat, "numpy") else quat).reshape(4)
        got_q = np.asarray(robot.get_dof_positions().numpy()).reshape(-1)
        # 기구학 비교는 Isaac이 실제로 간 관절각으로 한다 (중력·구동 이득에 따른 추종 오차는 따로 적는다)
        want = k.link_poses(joints, dict(zip(names, got_q.astype(float))))["gripper_link"]
        cam_err_mm = None
        if camera is not None:
            cpos, _ = camera.get_world_poses()
            cpos = np.asarray(cpos.numpy() if hasattr(cpos, "numpy") else cpos).reshape(3)
            cwant = k.link_pose(joints, dict(zip(names, got_q.astype(float))), k.WRIST_CAMERA_LINK)
            cam_err_mm = float(np.linalg.norm(cpos - cwant[:3, 3]) * 1000)
        rows.append({
            "camera_pos_err_mm": cam_err_mm,
            "pose": tag,
            "pos_err_mm": float(np.linalg.norm(pos - want[:3, 3]) * 1000),
            "rot_err_deg": rot_deg(quat_wxyz_to_matrix(quat), want[:3, :3]),
            "in_limits": in_limits,
            "dof_track_err_deg": {n: round(float(np.degrees(got_q[i] - vec[0][i])), 2) for i, n in enumerate(names)},
        })
        print(f"[check] {rows[-1]}", flush=True)

    camera_missing = k.WRIST_CAMERA_LINK in joints and camera is None  # 카메라 판 URDF인데 Isaac에 link가 없음
    ok = not camera_missing and all(
        r["pos_err_mm"] < POS_TOL_M * 1000 and r["rot_err_deg"] < ROT_TOL_DEG and r["in_limits"]
        and (r["camera_pos_err_mm"] is None or r["camera_pos_err_mm"] < POS_TOL_M * 1000)
        and max(abs(v) for v in r["dof_track_err_deg"].values()) < TRACK_TOL_DEG
        for r in rows
    )
    summary = {"usd": str(usd), "camera_missing": camera_missing, "dof_names": names, "limit_err_rad": float(limit_err), "rows": rows, "pass": ok}
    out = args.usd_dir / "import_check.json"
    out.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"[check] limit_err_rad {limit_err:.2e}  {'PASS' if ok else 'FAIL'}  -> {out}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # fastShutdown이 켜져 있어 close()가 먼저 프로세스를 끝내면 traceback이 안 보인다
        import traceback

        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        raise
    finally:
        simulation_app.close()
