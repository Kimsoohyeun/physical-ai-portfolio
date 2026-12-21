"""시뮬 정면 카메라를 실물 기준 사진과 겹쳐 본다 (데스크톱, conda `isaacsim`).

카메라 자세·초점은 `so101core.front_camera.estimate()`(기준 사진의 테이프 모서리 + 책상 앞 가장자리)로 구하고,
팔은 기준 사진과 같은 순간(시연 25번 첫 프레임 state), 막대는 그 시연의 접근 경로로 추정한 시작 자리에 둔다.
테이프·책상만으로 맞춘 카메라에 팔·막대가 겹치면 베이스 자리 맞춤(`cell.fit_base_pose`)까지 확인된다.

실행 (저장소 밖 폴더에서):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_so101/isaac/render_front_check.py --headless
출력: ~/isaac_runs/so101_front_check/{sim,blend,edges}_f<프레임>.png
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
parser.add_argument("--episode", type=int, default=25, help="기준 사진을 만든 시연 (front_ref_ep25_...)")
parser.add_argument("--traj", type=Path, default=Path.home() / "isaac_runs/so101_traj/so101_bar_v1.npz")
parser.add_argument("--frame", type=int, default=0, help="팔 자세를 가져올 프레임 (0 = 기준 사진과 같은 순간)")
parser.add_argument("--real", type=Path, default=None, help="겹칠 실물 사진 (기본: 기준 사진)")
parser.add_argument("--wrist-focal-px", type=float, default=381.0, help="손목 카메라 초점(px, 폭 640 기준). 381 = 수평 화각 80°")
parser.add_argument("--out", type=Path, default=Path.home() / "isaac_runs" / "so101_front_check")
args, _ = parser.parse_known_args()

t_start = time.time()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
import numpy as np  # noqa: E402
from isaacsim.core.experimental.objects import Cube  # noqa: E402
from isaacsim.core.experimental.prims import Articulation, RigidPrim  # noqa: E402
from isaacsim.core.experimental.utils import stage as stage_utils  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

SIM_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset  # noqa: E402
import cell_scene as scene  # noqa: E402
from so101core import cell as c  # noqa: E402
from so101core import front_camera as fc  # noqa: E402
from so101core import kinematics as k  # noqa: E402

REFERENCE_PNG = SIM_ROOT.parent / "real_so101" / "camera_reference" / "front_ref_ep25_so101_bar_v1.png"
RENDER_WARMUP_UPDATES = 20  # RTX가 첫 몇 프레임은 덜 그린 화면을 준다
# 손목 카메라: wrist_camera_link의 +z가 손끝을 본다(쥔 순간 FK, cos 0.98). 화면 x·y 방향과 화각은 모른다 →
# 광축 둘레 0/90/180/270° 네 가지와 --wrist-focal-px로 그려 실물 손목 화면과 견준다
WRIST_ROLLS_DEG = (0, 90, 180, 270)
WRIST_LENS_FRONT_M = 0.027  # 카메라 메시(wrist_camera_so101_v1.stl)의 렌즈 끝이 링크 z = 26.3 mm → 그 앞에 시점을 둔다


def main() -> None:
    joints = k.load_urdf(k.CAMERA_URDF_PATH)
    jmap = k.LeRobotJointMap.from_calibration()
    fx = json.loads((SIM_ROOT / "so101core/tests/data/so101_bar_v1_grasp_release.json").read_text(encoding="utf-8"))
    events = {e["episode_index"]: e for e in fx["episodes"]}
    base = c.fit_base_pose(joints, jmap, np.array([e["grasp_state"] for e in fx["episodes"]]),
                           np.array([e["release_state"] for e in fx["episodes"]]))
    state = np.load(args.traj)[f"ep{args.episode}_state"].astype(float)
    bar_pos, bar_yaw = c.bar_start_pose_from_approach(joints, jmap, state, events[args.episode]["grasp_frame"], clearance_m=0.0)

    cam = fc.estimate()
    cam_pos, r_world_from_cv = cam.world_pose(base)
    print(f"[front] focal {cam.focal_px:.0f} px (hfov {cam.hfov_deg:.1f} deg), table pos mm {np.round(cam.position_table_m * 1000, 0).tolist()}, "
          f"world pos mm {np.round(cam_pos * 1000, 0).tolist()}, fit rms points {cam.point_rms_px:.1f} px edge {cam.edge_rms_px:.1f} px", flush=True)

    usd = asset.ensure_usd(asset.ensure_wide_urdf())
    SimulationManager.setup_simulation(dt=1 / 60, device="cpu")
    stage_utils.create_new_stage(template="empty")
    scene.build_cell(base)
    asset.add_robot(usd, "/World/so101", [0.0, 0.0, c.BASE_ORIGIN_HEIGHT_M])
    Cube("/World/bar", sizes=1.0, positions=[bar_pos.tolist()], orientations=[scene.yaw_quat_wxyz(bar_yaw)],
         scales=[list(c.BAR_SIZE_M)], colors=[[0.75, 0.75, 0.75]])
    RigidPrim("/World/bar", masses=[0.1])
    sensor = scene.make_camera("/World/front_cam", cam_pos, r_world_from_cv @ scene.CV_TO_USD_CAMERA, cam.focal_px)
    q_frame = jmap.arm_to_urdf_rad(state[args.frame])
    q_frame["gripper"] = jmap.gripper_to_urdf_rad(float(state[args.frame, 5]))
    wrist = k.link_pose(joints, q_frame, k.WRIST_CAMERA_LINK)
    wrist_pos = wrist[:3, 3] + wrist[:3, 2] * WRIST_LENS_FRONT_M + np.array([0.0, 0.0, c.BASE_ORIGIN_HEIGHT_M])
    wrist_sensors = {}
    for roll in WRIST_ROLLS_DEG:
        a = np.radians(roll)
        r_roll = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1.0]])
        r_cv = wrist[:3, :3] @ r_roll  # (가정) 링크 축 = OpenCV 축을 광축 둘레로 roll만큼 돌린 것
        wrist_sensors[roll] = scene.make_camera(f"/World/wrist_cam_{roll}", wrist_pos, r_cv @ scene.CV_TO_USD_CAMERA,
                                                args.wrist_focal_px)
    robot = Articulation("/World/so101")
    app_utils.play()
    simulation_app.update()

    names = list(robot.dof_names)
    q = jmap.arm_to_urdf_rad(state[args.frame])
    q["gripper"] = jmap.gripper_to_urdf_rad(float(state[args.frame, 5]))
    dof = np.array([q[n] for n in names], dtype=np.float32)[None, :]
    robot.set_dof_positions(dof)
    robot.set_dof_position_targets(dof)
    simulation_app.update()
    app_utils.pause()  # 렌더하는 동안 팔이 처지지 않게
    for _ in range(RENDER_WARMUP_UPDATES):
        simulation_app.update()
    data, _ = sensor.get_data("rgb")
    sim = Image.fromarray(data.numpy()[..., :3].astype(np.uint8))
    args.out.mkdir(parents=True, exist_ok=True)
    tag = f"f{args.frame}"
    sim.save(args.out / f"sim_{tag}.png")
    ref = Image.open(args.real or REFERENCE_PNG).convert("RGB")
    Image.blend(ref, sim, 0.5).save(args.out / f"blend_{tag}.png")
    # 윤곽선 겹치기: 실물 = 빨강, 시뮬 = 초록
    e_ref = np.asarray(ref.convert("L").filter(ImageFilter.FIND_EDGES)) > 40
    e_sim = np.asarray(sim.convert("L").filter(ImageFilter.FIND_EDGES)) > 40
    over = (np.asarray(ref.convert("L"), dtype=np.float32)[..., None] * 0.4).repeat(3, axis=2).astype(np.uint8)
    over[e_ref] = [255, 40, 40]
    over[e_sim] = [40, 255, 40]
    over[e_ref & e_sim] = [255, 255, 0]
    Image.fromarray(over).save(args.out / f"edges_{tag}.png")
    for roll, ws in wrist_sensors.items():
        wd, _ = ws.get_data("rgb")
        Image.fromarray(wd.numpy()[..., :3].astype(np.uint8)).save(args.out / f"wrist_{tag}_roll{roll}.png")
    print(f"[front] saved -> {args.out} ({time.time() - t_start:.0f}s)", flush=True)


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
