"""규칙 기반 SO-101 시연을 Isaac에서 실행하며 기록한다 (데스크톱, conda `isaacsim`). 시뮬 시연 200개용.

계획은 `so101core.scripted`(실물 시연 29개 통계 기준), 셀·카메라는 `cell_scene`·`so101core.front_camera`.
프레임(30 fps)마다: 정면·손목 영상과 시뮬 관절(state)을 읽고 → 계획의 관절 목표(action)를 주고 → 물리 2스텝.
실물 데이터셋과 같은 단위(deg × 5, 그리퍼 %)로 적는다. 성공한 시연만 저장한다.

실행 (저장소 밖 폴더에서):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_so101/isaac/record_scripted.py --headless --episodes 1 --out-dir ~/isaac_runs/so101_sim_raw
출력: <out-dir>/ep_<번호>_seed_<시드>.npz + manifest.jsonl (시도마다 한 줄: 계획 문제·판정·막대 위치)
  npz: state, action (T, 6) float32 / front_jpg, wrist_jpg: JPEG 바이트를 이어 붙인 uint8 + *_offsets (T+1,)

가정·미검증 (실측 전 임시값):
- 막대 무게 30 g (사용자: 3D 프린팅, 속이 비어 아주 가벼움 — 12.21). 재질 마찰은 Isaac 기본값.
- 손목 카메라: 공식 URDF 위치(렌즈 앞 27 mm), 광축 = 링크 +z, roll 0, 수평 화각 80°. 실물은 더 가깝거나 화각이 좁아 보인다(12.21 비교).
- 시뮬 팔은 목표를 바짝 따른다. 실물 팔로워는 리더보다 5~6° 늦다 — state·action 관계가 다르다.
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
parser.add_argument("--episodes", type=int, default=1, help="저장할 성공 시연 수")
parser.add_argument("--seed0", type=int, default=0)
parser.add_argument("--max-attempts", type=int, default=0, help="0이면 episodes × 3")
parser.add_argument("--out-dir", type=Path, default=Path.home() / "isaac_runs" / "so101_sim_raw")
parser.add_argument("--bar-mass-kg", type=float, default=0.03)
# 900 px(수평 화각 39°): 12-21 실물 시연 손목 화면과 견줘 쥔 막대가 화면 폭 절반 남짓, 턱 끝만 아래 가운데에 보인다.
# 381 px(80°)에서는 막대가 23 %, 턱 몸통이 크게 보였다. 실물 카메라 화각·위치 실측 전 (미검증)
parser.add_argument("--wrist-focal-px", type=float, default=900.0, help="손목 카메라 초점(px, 폭 640 기준)")
parser.add_argument("--jpeg-quality", type=int, default=95)
parser.add_argument("--wide-frac", type=float, default=0.7,
                    help="넓은 표본(막대 ±65°, 가장자리·바깥) 비율 — docs/07_SO101_EVAL_REDESIGN.md")
parser.add_argument("--no-randomize", action="store_true", help="팔 색·배경·조명·정면 카메라 흔들기를 끈다")
args, _ = parser.parse_known_args()

t_start = time.time()
simulation_app = SimulationApp({"headless": args.headless})

import cv2  # noqa: E402
import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
import numpy as np  # noqa: E402
from isaacsim.core.experimental.objects import Cube  # noqa: E402
from isaacsim.core.experimental.prims import Articulation, GeomPrim, RigidPrim  # noqa: E402
from isaacsim.core.experimental.utils import stage as stage_utils  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from isaacsim.core.experimental.prims import XformPrim  # noqa: E402
from isaacsim.sensors.experimental.rtx import CameraSensor  # noqa: E402

SIM_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset  # noqa: E402
import cell_scene as scene  # noqa: E402
from cell_scene import to_np, yaw_quat_wxyz  # noqa: E402
from so101core import cell as c  # noqa: E402
from so101core import front_camera as fc  # noqa: E402
from so101core import kinematics as k  # noqa: E402
from so101core import scripted as sc  # noqa: E402

ROBOT_PRIM = "/World/so101"
BAR_PRIM = "/World/bar"
PHYSICS_DT_S = 1 / 60
STEPS_PER_FRAME = 2  # 30 fps
SETTLE_STEPS = 30
END_SETTLE_STEPS = 45
CAMERA_TICK_HZ = 30.0
# 구동은 replay_demo.py와 같다 (가정: STS3215 정지 토크 약 2.9 Nm, 그리퍼 50 %)
ARM_STIFFNESS, ARM_DAMPING, ARM_MAX_EFFORT_NM = 1000.0, 40.0, 2.9
GRIPPER_STIFFNESS, GRIPPER_DAMPING, GRIPPER_MAX_EFFORT_NM = 20.0, 1.0, 1.45
WRIST_LENS_FRONT_M = 0.027  # 카메라 메시 렌즈 끝 (render_front_check.py)
LIFT_MIN_M = 0.03  # p2core judge LIFT
# 정면 카메라 흔들기: 실물 노트북은 세션마다 다시 놓는다. 12-09 시연과 12-21 평가 화면은 눈으로 봐도 구도가 다르다
# → 위치 ±20 mm, 각도 ±2°
FRONT_JITTER_POS_M, FRONT_JITTER_ROT_DEG = 0.020, 2.0
BAR_ON_TABLE_MAX_Z_M = c.BAR_SIZE_M[2] / 2 + 0.01  # 놓은 뒤 막대 중심 높이 (세워져 있으면 20 mm)


def wrist_camera_pose(joints, q: dict[str, float]) -> tuple[np.ndarray, list[float]]:
    """손목 카메라 월드 자세 (위치, USD 쿼터니언). 로봇 USD는 인스턴스라 링크 아래에 카메라를 붙일 수 없어서
    매 프레임 시뮬 관절값으로 정기구학을 풀어 옮긴다 (numpy FK ↔ Isaac 0.68 mm, import_check 12.10)."""
    link = k.link_pose(joints, q, k.WRIST_CAMERA_LINK)
    pos = link[:3, 3] + link[:3, 2] * WRIST_LENS_FRONT_M + np.array([0.0, 0.0, c.BASE_ORIGIN_HEIGHT_M])
    return pos, scene.matrix_to_quat_wxyz(link[:3, :3] @ scene.CV_TO_USD_CAMERA)  # (가정) 링크 축 = OpenCV 축, roll 0


def make_sensors(base: c.BasePose) -> dict[str, CameraSensor]:
    cam = fc.estimate()
    pos, r_cv = cam.world_pose(base)
    front = scene.make_camera("/World/front_cam", pos, r_cv @ scene.CV_TO_USD_CAMERA, cam.focal_px)
    FRONT_NOMINAL.update({"pos": np.asarray(pos, dtype=float), "r": r_cv @ scene.CV_TO_USD_CAMERA})
    wrist = scene.make_camera("/World/wrist_cam", np.zeros(3), np.eye(3), args.wrist_focal_px)
    print(f"[rec] front focal {cam.focal_px:.0f} px, wrist focal {args.wrist_focal_px:.0f} px (FK로 매 프레임 이동)", flush=True)
    return {"front": front, "wrist": wrist}


FRONT_NOMINAL: dict = {}


def jitter_front_camera(rng: np.random.Generator) -> dict:
    """정면 카메라를 기준 자세에서 조금 옮기고 돌린다 (작은 각 회전: 축 무작위, 크기 ±1°)."""
    dpos = rng.uniform(-FRONT_JITTER_POS_M, FRONT_JITTER_POS_M, 3)
    axis = rng.normal(size=3)
    axis /= np.linalg.norm(axis)
    ang = np.radians(rng.uniform(-FRONT_JITTER_ROT_DEG, FRONT_JITTER_ROT_DEG))
    kx = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    r_jit = np.eye(3) + np.sin(ang) * kx + (1 - np.cos(ang)) * kx @ kx
    pos = FRONT_NOMINAL["pos"] + dpos
    XformPrim("/World/front_cam").set_world_poses(positions=[pos.tolist()],
                                                  orientations=[scene.matrix_to_quat_wxyz(r_jit @ FRONT_NOMINAL["r"])])
    return {"front_dpos_mm": (dpos * 1000).round(1).tolist(), "front_rot_deg": round(float(np.degrees(ang)), 2)}


def move_wrist_camera(ctx: dict) -> None:
    q = dict(zip(ctx["names"], to_np(ctx["robot"].get_dof_positions()).reshape(-1).astype(float)))
    pos, quat = wrist_camera_pose(ctx["joints"], q)
    ctx["wrist_xform"].set_world_poses(positions=[pos.tolist()], orientations=[quat])


def grab(sensor: CameraSensor) -> np.ndarray | None:
    data, _ = sensor.get_data("rgb")
    if data is None or not data.numpy().size:
        return None
    return data.numpy()[..., :3].astype(np.uint8)


def jpeg_pack(frames: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """RGB 프레임들 → (JPEG 바이트 이어 붙임 uint8, 경계 (T+1,) int64)."""
    chunks = [cv2.imencode(".jpg", f[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, args.jpeg_quality])[1].ravel() for f in frames]
    offsets = np.concatenate([[0], np.cumsum([len(ch) for ch in chunks])]).astype(np.int64)
    return np.concatenate(chunks).astype(np.uint8), offsets


def to_dof(names: list[str], jmap: k.LeRobotJointMap, row: np.ndarray) -> np.ndarray:
    q = jmap.arm_to_urdf_rad(row.astype(float))
    q["gripper"] = jmap.gripper_to_urdf_rad(float(row[5]))
    return np.array([q[n] for n in names], dtype=np.float32)[None, :]


def judge(base: c.BasePose, start_z: float, bar_z_max: float, end_pos: np.ndarray) -> dict:
    lifted = bar_z_max - start_z >= LIFT_MIN_M
    in_place = c.in_rect_table(base, end_pos[:2], c.inner_rect(c.PLACE_ZONE_OUTER_M))
    on_table = end_pos[2] < BAR_ON_TABLE_MAX_Z_M
    return {"lifted": bool(lifted), "in_place_inner": bool(in_place), "on_table": bool(on_table),
            "success": bool(lifted and in_place and on_table)}


def run_episode(ctx: dict, plan: sc.Plan) -> tuple[dict, dict]:
    robot, bar, names, jmap, sensors, base = (ctx[x] for x in ("robot", "bar", "names", "jmap", "sensors", "base"))
    q0 = to_dof(names, jmap, plan.actions[0])
    robot.set_dof_positions(q0)
    robot.set_dof_position_targets(q0)
    robot.set_dof_velocities(np.zeros_like(q0))
    bar.set_world_poses(positions=[plan.bar_start_world_m.tolist()], orientations=[yaw_quat_wxyz(plan.bar_yaw_world_rad)])
    bar.set_velocities(np.zeros((1, 3)), np.zeros((1, 3)))
    for _ in range(SETTLE_STEPS):
        move_wrist_camera(ctx)
        simulation_app.update()
    start_z = float(to_np(bar.get_world_poses()[0]).reshape(3)[2])
    frames = {"front": [], "wrist": []}
    states, bar_poses, bar_z_max = [], [], start_z
    for row in plan.actions:
        imgs = {name: grab(s) for name, s in sensors.items()}
        if any(v is None for v in imgs.values()):
            raise RuntimeError("카메라 영상이 비었다 (렌더 준비 전)")
        for name, img in imgs.items():
            frames[name].append(img)
        q = dict(zip(names, to_np(robot.get_dof_positions()).reshape(-1).astype(float)))
        states.append(jmap.urdf_to_state(q))
        robot.set_dof_position_targets(to_dof(names, jmap, row))
        for _ in range(STEPS_PER_FRAME):
            move_wrist_camera(ctx)  # 마지막 렌더는 물리 1스텝(1/60 s) 전 자세의 카메라로 찍힌다
            simulation_app.update()
        bar_pos, bar_quat = (to_np(x).reshape(-1) for x in bar.get_world_poses())
        bar_poses.append(np.concatenate([bar_pos, bar_quat]))
        bar_z_max = max(bar_z_max, float(bar_pos[2]))
    for _ in range(END_SETTLE_STEPS):
        simulation_app.update()
    end_pos = to_np(bar.get_world_poses()[0]).reshape(3)
    result = judge(base, start_z, bar_z_max, end_pos)
    result.update({"lift_m": round(bar_z_max - start_z, 4), "end_table_mm": (base.world_to_table(end_pos[:2]) * 1000).round(1).tolist(),
                   "end_z_mm": round(float(end_pos[2]) * 1000, 1)})
    data = {"state": np.array(states, dtype=np.float32), "action": plan.actions, "frames": frames,
            "bar_pose": np.array(bar_poses, dtype=np.float32)}  # (T, 7) 월드 m + 쿼터니언 wxyz, 쥐기 진단용
    return result, data


def setup() -> dict:
    joints = k.load_urdf(k.CAMERA_URDF_PATH)
    jmap = k.LeRobotJointMap.from_calibration()
    fx = json.loads((SIM_ROOT / "so101core/tests/data/so101_bar_v1_grasp_release.json").read_text(encoding="utf-8"))
    base = c.fit_base_pose(joints, jmap, np.array([e["grasp_state"] for e in fx["episodes"]]),
                           np.array([e["release_state"] for e in fx["episodes"]]))
    usd = asset.ensure_usd(asset.ensure_wide_urdf())
    SimulationManager.setup_simulation(dt=PHYSICS_DT_S, device="cpu")
    stage_utils.create_new_stage(template="empty")
    scene.build_cell(base)
    asset.add_robot(usd, ROBOT_PRIM, [0.0, 0.0, c.BASE_ORIGIN_HEIGHT_M])
    Cube(BAR_PRIM, sizes=1.0, positions=[[0.2, 0.0, 0.1]], scales=[list(c.BAR_SIZE_M)], colors=[[0.75, 0.75, 0.75]])
    GeomPrim(BAR_PRIM, apply_collision_apis=True)
    bar = RigidPrim(BAR_PRIM, masses=[args.bar_mass_kg])
    sensors = make_sensors(base)
    look = None if args.no_randomize else scene.Appearance(base, ROBOT_PRIM, BAR_PRIM)
    wrist_xform = XformPrim("/World/wrist_cam")
    robot = Articulation(ROBOT_PRIM)
    app_utils.play()
    simulation_app.update()
    names = list(robot.dof_names)
    gi = names.index("gripper")
    stiff = np.full(len(names), ARM_STIFFNESS, dtype=np.float32)
    damp = np.full(len(names), ARM_DAMPING, dtype=np.float32)
    effort = np.full(len(names), ARM_MAX_EFFORT_NM, dtype=np.float32)
    stiff[gi], damp[gi], effort[gi] = GRIPPER_STIFFNESS, GRIPPER_DAMPING, GRIPPER_MAX_EFFORT_NM
    robot.set_dof_gains(stiff[None, :], damp[None, :])
    robot.set_dof_max_efforts(effort[None, :])
    for _ in range(10):  # 카메라 렌더 준비
        simulation_app.update()
    limits = k.calibrated_limits_rad()
    return {"joints": joints, "jmap": jmap, "base": base, "robot": robot, "bar": bar, "names": names, "wrist_xform": wrist_xform,
            "sensors": sensors, "limits": limits, "limits_deg": sc.limits_lerobot_deg(jmap, limits), "look": look}


def save_episode(index: int, seed: int, data: dict) -> str:
    name = f"ep_{index:04d}_seed_{seed:05d}.npz"
    packed = {}
    for cam, frames in data["frames"].items():
        packed[f"{cam}_jpg"], packed[f"{cam}_offsets"] = jpeg_pack(frames)
    np.savez(args.out_dir / name, state=data["state"], action=data["action"], bar_pose=data["bar_pose"], seed=np.int64(seed),
             **packed)
    return name


def main() -> None:
    ctx = setup()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest = args.out_dir / "manifest.jsonl"
    saved = len(list(args.out_dir.glob("ep_*.npz")))
    max_attempts = args.max_attempts or args.episodes * 3
    seed = args.seed0
    for _ in range(max_attempts):
        if saved >= args.episodes:
            break
        rng = np.random.default_rng(seed)
        spec = sc.sample_spec(rng, wide_frac=args.wide_frac)
        t_plan = time.time()
        plan, problems = sc.plan_episode_best(ctx["joints"], ctx["jmap"], ctx["base"], spec, ctx["limits"])
        entry = {"seed": seed, "frames": len(plan.actions), "problems": problems, "plan_s": round(time.time() - t_plan, 1),
                 "bar_table_mm": (spec.bar_table_xy_m * 1000).round(1).tolist(),
                 "bar_yaw_deg": round(float(np.degrees(spec.bar_yaw_table_rad)), 1),
                 "place_table_mm": (spec.place_table_xy_m * 1000).round(1).tolist()}
        if not entry["problems"]:
            if ctx["look"] is not None:
                entry["look"] = ctx["look"].randomize(rng)
                entry["look"].update(jitter_front_camera(rng))
            result, data = run_episode(ctx, plan)
            entry.update(result)
            if result["success"]:
                entry["file"] = save_episode(saved, seed, data)
                saved += 1
        with manifest.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        print(f"[rec] seed {seed}: {entry} ({time.time() - t_start:.0f}s)", flush=True)
        seed += 1
    print(f"[rec] saved {saved} -> {args.out_dir} ({time.time() - t_start:.0f}s)", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback

        traceback.print_exc()  # fastShutdown이 traceback 출력 전에 끝내지 않게 (LOG-019)
        sys.stdout.flush()
        sys.stderr.flush()
        raise
    finally:
        simulation_app.close()
