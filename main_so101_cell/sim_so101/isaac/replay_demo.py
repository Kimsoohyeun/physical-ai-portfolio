"""실물 시연의 관절 명령(action)을 Isaac SO-101 셀에서 그대로 재생해, 막대를 집어 옮기는지 본다 (데스크톱, conda `isaacsim`).

먼저 (conda `lerobot`): tools/export_trajectories.py  → ~/isaac_runs/so101_traj/so101_bar_v1.npz
실행 (저장소 밖 폴더에서):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_so101/isaac/replay_demo.py --headless --episodes 0 1 2 3 4

- 셀: 책상 윗면 z = 0, 로봇 base_link는 월드 원점 위 2.4 mm. 두 구역은 시연으로 맞춘 베이스 자세(`cell.fit_base_pose`)로
  책상 좌표에서 옮긴다(보기용, 충돌 없음).
- 막대 시작 자세는 에피소드마다 그 시연의 접근 경로와 쥔 순간 턱 방향으로 추정(`cell.bar_start_pose_from_approach`) — 베이스 맞춤과 무관.
- 재생: 30 fps, 프레임마다 물리 2스텝(60 Hz). 팔 5관절은 기본으로 state(실물 팔로워가 실제로 간 자세)를 목표로 준다.
  실물 팔로워는 리더(action)를 p95 기준 5~6° 늦게·낮게 따라가서, action을 그대로 따르면 실물이 가지 않은 곳을 지나 막대를 민다.
  그리퍼는 action: 쥔 동안 리더는 약 2 %, 팔로워는 막대에 막혀 약 17 %다. 그 차이가 쥐는 힘이다.
- 판정(이번 단계 완료 기준): 막대가 3 cm 이상 들리고(p2core LIFT), 끝 위치가 그 시연의 놓기 직전 손끝에서 2 cm 안.
  끝 위치가 놓는 곳 안쪽인지는 베이스 맞춤에 달려 따로 적는다.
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
parser.add_argument("--episodes", type=int, nargs="+", default=[0, 1, 2, 3, 4])
parser.add_argument("--traj", type=Path, default=Path.home() / "isaac_runs/so101_traj/so101_bar_v1.npz")
parser.add_argument("--out", type=Path, default=Path.home() / "isaac_runs" / "so101_replay")
parser.add_argument("--bar-mass-kg", type=float, default=0.10)
parser.add_argument("--reimport", action="store_true")
parser.add_argument("--arm-source", choices=["state", "action"], default="state",
                    help="팔 관절 목표: state = 실물 팔로워가 실제로 간 자세(기본), action = 리더 팔 값")
parser.add_argument("--probe", action="store_true",
                    help="정지 시험: 쥔 순간 자세에서 턱을 열고 막대를 턱 사이에 둔 뒤 밀려나는지, 닫고 들면 따라오는지")
parser.add_argument("--snap", action="store_true", help="쥐기 전후 프레임을 앞·옆 카메라로 저장 (느려진다)")
parser.add_argument("--gripper-closed-deg", type=float, default=-10.0,  # = kinematics.GRIPPER_CLOSED_URDF_DEG (import 전이라 숫자로)
                    help="그리퍼 0 %%의 URDF 각도(°). 민감도 시험: −19.5면 17 %% = 3° = 막대 높이 턱 간격 20 mm (미검증)")
parser.add_argument("--snap-offsets", type=int, nargs="+", default=[-60, -20, 0, 15], help="쥔 순간 기준 프레임")
args, _ = parser.parse_known_args()

t_start = time.time()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
import numpy as np  # noqa: E402
from isaacsim.core.experimental.objects import Cube, DistantLight, DomeLight  # noqa: E402
from isaacsim.core.experimental.prims import Articulation, GeomPrim, RigidPrim  # noqa: E402
from isaacsim.core.experimental.utils import stage as stage_utils  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from isaacsim.sensors.experimental.rtx import CameraSensor, RtxCamera  # noqa: E402
from PIL import Image  # noqa: E402

SIM_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset  # noqa: E402
from so101core import cell as c  # noqa: E402
from so101core import kinematics as k  # noqa: E402

ROBOT_PRIM = "/World/so101"
BAR_PRIM = "/World/bar"
PHYSICS_DT_S = 1 / 60
STEPS_PER_FRAME = 2  # 30 fps 시연
SETTLE_STEPS = 30
END_SETTLE_STEPS = 30
TABLE_SIZE_M = (1.2, 0.8, 0.04)  # 책상 좌표 X −0.6~0.6, Y 0~0.8
ZONE_VIS_THICK_M = 0.0004  # 테이프 보기용 (충돌 없음)
# 구동: (가정) 실물 STS3215 12 V 판 정지 토크 약 2.9 Nm(30 kg·cm). LeRobot이 그리퍼에 Max_Torque_Limit 50 %를 쓴다.
ARM_STIFFNESS, ARM_DAMPING, ARM_MAX_EFFORT_NM = 1000.0, 40.0, 2.9  # 재생은 목표를 바짝 따라야 한다
GRIPPER_STIFFNESS, GRIPPER_DAMPING, GRIPPER_MAX_EFFORT_NM = 20.0, 1.0, 1.45
BAR_START_CLEARANCE_M = 0.0  # 접근하며 고정 턱이 가장 멀리 간 곳에서 막대를 이만큼 더 띄운다
LIFT_MIN_M = 0.03  # p2core judge LIFT
RELEASE_TOL_M = 0.02


def yaw_quat_wxyz(yaw: float) -> list[float]:
    return [float(np.cos(yaw / 2)), 0.0, 0.0, float(np.sin(yaw / 2))]


def to_np(x) -> np.ndarray:
    return np.asarray(x.numpy() if hasattr(x, "numpy") else x)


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


SNAP_RES_HW = (480, 640)
RENDER_WARMUP_UPDATES = 5


def look_at_quat_wxyz(eye: np.ndarray, target: np.ndarray, up=(0.0, 0.0, 1.0)) -> list[float]:
    """USD 카메라(−Z를 보고 +Y가 화면 위)가 eye에서 target을 보도록 하는 회전."""
    f = target - eye
    f = f / np.linalg.norm(f)
    r = np.cross(f, up)
    r = r / np.linalg.norm(r)
    u = np.cross(r, f)
    m = np.column_stack([r, u, -f])
    w = np.sqrt(max(1e-12, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    return [float(w), float((m[2, 1] - m[1, 2]) / (4 * w)), float((m[0, 2] - m[2, 0]) / (4 * w)),
            float((m[1, 0] - m[0, 1]) / (4 * w))]


def make_camera(path: str, eye: np.ndarray, target: np.ndarray) -> CameraSensor:
    up = (0.0, 1.0, 0.0) if abs(eye[2] - target[2]) > 0.9 * np.linalg.norm(eye - target) else (0.0, 0.0, 1.0)
    cam = RtxCamera(path, positions=[eye.tolist()], orientations=[look_at_quat_wxyz(eye, target, up)])
    h_ap = 20.955  # mm, Franka 셀과 같음 → 초점 14 mm면 수평 화각 약 73°
    cam.camera.set_apertures(horizontal_apertures=[h_ap], vertical_apertures=[h_ap * SNAP_RES_HW[0] / SNAP_RES_HW[1]])
    cam.camera.set_focal_lengths([14.0])
    cam.camera.set_clipping_ranges(0.01, 5.0)
    return CameraSensor(cam, resolution=SNAP_RES_HW, annotators=["rgb"])


def snap(sensors: dict[str, CameraSensor], tag: str) -> None:
    # 렌더용 update가 물리를 진행시키지 않도록 잠깐 멈춘다 (멈추지 않으면 사진을 찍을 때마다 재생 결과가 달라졌다)
    app_utils.pause()
    for _ in range(RENDER_WARMUP_UPDATES):
        simulation_app.update()
    for name, sensor in sensors.items():
        data, _ = sensor.get_data("rgb")
        if data is not None and data.numpy().size:
            Image.fromarray(data.numpy()[..., :3].astype(np.uint8)).save(args.out / f"{tag}_{name}.png")
    app_utils.play()


def to_dof(names: list[str], jmap: k.LeRobotJointMap, row: np.ndarray, gripper_pct: float | None = None) -> np.ndarray:
    q = jmap.arm_to_urdf_rad(row)
    q["gripper"] = jmap.gripper_to_urdf_rad(float(row[5] if gripper_pct is None else gripper_pct), args.gripper_closed_deg)
    return np.array([q[n] for n in names], dtype=np.float32)[None, :]


PROBE_OPEN_PCT = 40.0


def probe(robot, bar, names, gi, joints, jmap, traj, events) -> None:
    """콜라이더가 턱 사이를 메우는지 본다. 팔은 움직이지 않으므로 막대가 1~2 mm 넘게 밀리면 메운 것이다."""
    for ep in args.episodes:
        e = events[ep]
        state = traj[f"ep{ep}_state"]
        g = state[e["grasp_frame"]].astype(float)
        q_open = to_dof(names, jmap, g, gripper_pct=PROBE_OPEN_PCT)
        robot.set_dof_positions(q_open)
        robot.set_dof_position_targets(q_open)
        robot.set_dof_velocities(np.zeros_like(q_open))
        center = c.grasp_center_world_m(joints, jmap, g, width_m=c.BAR_SIZE_M[1] + 0.01)
        bar_pos = np.array([center[0], center[1], c.BAR_SIZE_M[2] / 2])
        _, yaw = c.bar_start_pose(joints, jmap, g)
        bar.set_world_poses(positions=[bar_pos.tolist()], orientations=[yaw_quat_wxyz(yaw)])
        bar.set_velocities(np.zeros((1, 3)), np.zeros((1, 3)))
        for _ in range(SETTLE_STEPS):
            simulation_app.update()
        p1 = to_np(bar.get_world_poses()[0]).reshape(3)
        err1 = np.degrees(to_np(robot.get_dof_positions()).reshape(-1) - q_open[0])
        q_close = to_dof(names, jmap, g, gripper_pct=1.7)
        robot.set_dof_position_targets(q_close)
        for _ in range(SETTLE_STEPS):
            simulation_app.update()
        grip_closed = float(np.degrees(to_np(robot.get_dof_positions()).reshape(-1)[gi]))
        q_lift = q_close.copy()
        q_lift[0, names.index("shoulder_lift")] -= np.radians(8.0)
        robot.set_dof_position_targets(q_lift)
        for _ in range(SETTLE_STEPS * 2):
            simulation_app.update()
        p2 = to_np(bar.get_world_poses()[0]).reshape(3)
        print(f"[probe] ep{ep}: bar pushed while open {np.linalg.norm(p1[:2] - bar_pos[:2]) * 1000:.1f} mm "
              f"(z {p1[2] * 1000:.1f}), arm err deg {np.round(err1[:5], 1).tolist()}, gripper closed at {grip_closed:.1f} deg, "
              f"bar z after lift {p2[2] * 1000:.1f} mm (start {bar_pos[2] * 1000:.1f})", flush=True)


def main() -> None:
    joints = k.load_urdf(k.CAMERA_URDF_PATH)
    jmap = k.LeRobotJointMap.from_calibration()
    fx = json.loads((SIM_ROOT / "so101core/tests/data/so101_bar_v1_grasp_release.json").read_text(encoding="utf-8"))
    events = {e["episode_index"]: e for e in fx["episodes"]}
    base = c.fit_base_pose(joints, jmap, np.array([e["grasp_state"] for e in fx["episodes"]]),
                           np.array([e["release_state"] for e in fx["episodes"]]))
    traj = np.load(args.traj)

    usd = asset.ensure_usd(asset.ensure_wide_urdf(), reimport=args.reimport)
    print(f"[replay] USD {usd} ({time.time() - t_start:.1f}s)", flush=True)
    SimulationManager.setup_simulation(dt=PHYSICS_DT_S, device="cpu")
    stage_utils.create_new_stage(template="empty")
    build_cell(base)
    asset.add_robot(usd, ROBOT_PRIM, [0.0, 0.0, c.BASE_ORIGIN_HEIGHT_M])
    Cube(BAR_PRIM, sizes=1.0, positions=[[0.2, 0.0, 0.1]], scales=[list(c.BAR_SIZE_M)], colors=[[0.9, 0.5, 0.1]])
    GeomPrim(BAR_PRIM, apply_collision_apis=True)
    bar = RigidPrim(BAR_PRIM, masses=[args.bar_mass_kg])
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
    print(f"[replay] link masses kg {dict(zip(robot.link_names, np.round(to_np(robot.get_link_masses()).reshape(-1), 4).tolist()))}", flush=True)
    gk, gd = robot.get_dof_gains()
    print(f"[replay] gains K {np.round(to_np(gk).reshape(-1), 2).tolist()} D {np.round(to_np(gd).reshape(-1), 2).tolist()} "
          f"max effort {np.round(to_np(robot.get_dof_max_efforts()).reshape(-1), 2).tolist()} drive {robot.get_dof_drive_types()}", flush=True)

    args.out.mkdir(parents=True, exist_ok=True)
    if args.probe:
        probe(robot, bar, names, gi, joints, jmap, traj, events)
        return
    rows = []
    for ep in args.episodes:
        action, state = traj[f"ep{ep}_action"], traj[f"ep{ep}_state"]
        e = events[ep]
        bar_pos, bar_yaw = c.bar_start_pose_from_approach(joints, jmap, state.astype(float), e["grasp_frame"],
                                                          clearance_m=BAR_START_CLEARANCE_M)
        q0 = to_dof(names, jmap, state[0])
        robot.set_dof_positions(q0)
        robot.set_dof_position_targets(q0)
        robot.set_dof_velocities(np.zeros_like(q0))
        bar.set_world_poses(positions=[bar_pos.tolist()], orientations=[yaw_quat_wxyz(bar_yaw)])
        bar.set_velocities(np.zeros((1, 3)), np.zeros((1, 3)))
        for _ in range(SETTLE_STEPS):
            simulation_app.update()
        start_pos = to_np(bar.get_world_poses()[0]).reshape(3).copy()
        start_z = float(start_pos[2])

        sensors = {}
        if args.snap:
            tgt = np.array([bar_pos[0], bar_pos[1], 0.03])
            sensors = {"front": make_camera(f"/World/snap_front_{ep}", tgt + np.array([0.40, 0.05, 0.15]), tgt),
                       "side": make_camera(f"/World/snap_side_{ep}", tgt + np.array([0.0, -0.45, 0.20]), tgt)}
        snap_frames = {e["grasp_frame"] + o: o for o in args.snap_offsets}
        bar_z, grip_deg, track = [], [], []
        bar_at_grasp = start_pos
        grasp_dbg = {}
        for f in range(len(action)):
            arm_rows = state if args.arm_source == "state" else action
            target = to_dof(names, jmap, arm_rows[f], gripper_pct=float(action[f, 5]))
            robot.set_dof_position_targets(target)
            for _ in range(STEPS_PER_FRAME):
                simulation_app.update()
            bar_z.append(float(to_np(bar.get_world_poses()[0]).reshape(3)[2]))
            q_now = to_np(robot.get_dof_positions()).reshape(-1)
            grip_deg.append(float(np.degrees(q_now[gi])))
            track.append(np.degrees(q_now - target[0]))
            if f == e["grasp_frame"] - 10:
                bar_at_grasp = to_np(bar.get_world_poses()[0]).reshape(3).copy()
            if f == e["grasp_frame"] + 5:
                q_sim = dict(zip(names, q_now.astype(float)))
                fr = k.link_pose(joints, q_sim, "gripper_frame_link")
                gc = fr[:3, 3] + k.link_pose(joints, q_sim, "gripper_link")[:3, :3] @ c.FIXED_JAW_INNER_NORMAL_GRIPPER * (c.BAR_SIZE_M[1] / 2)
                gc = gc + np.array([0.0, 0.0, c.BASE_ORIGIN_HEIGHT_M])
                bp, bq = bar.get_world_poses()
                bp, bq = to_np(bp).reshape(3), to_np(bq).reshape(4)
                u = np.array([np.cos(bar_yaw), np.sin(bar_yaw)])
                # 막대 긴 축(로컬 x)의 월드 방향에서 기울기
                w_, x_, y_, z_ = bq
                ax = np.array([1 - 2 * (y_ * y_ + z_ * z_), 2 * (x_ * y_ + z_ * w_), 2 * (x_ * z_ - y_ * w_)])
                grasp_dbg["after_grasp"] = {
                    "grip_offset_along_bar_mm": round(float((gc[:2] - bp[:2]) @ u) * 1000, 1),
                    "grip_height_above_bar_center_mm": round(float(gc[2] - bp[2]) * 1000, 1),
                    "bar_tilt_deg": round(float(np.degrees(np.arcsin(np.clip(abs(ax[2]), 0, 1)))), 1),
                    "bar_moved_from_start_mm": round(float(np.linalg.norm(bp[:2] - start_pos[:2])) * 1000, 1),
                    "bar_center_z_mm": round(float(bp[2]) * 1000, 1),
                    "gripper_deg": round(float(np.degrees(q_now[gi])), 1),
                }
            if f == e["grasp_frame"]:
                q_sim = dict(zip(names, q_now.astype(float)))
                tcp_sim = k.link_pose(joints, q_sim, "gripper_frame_link")[:3, 3] + [0, 0, c.BASE_ORIGIN_HEIGHT_M]
                grasp_dbg = {"tcp_sim_mm": (tcp_sim * 1000).round(1).tolist(),
                             "tcp_real_mm": (c.tcp_world_m(joints, jmap, state[f]) * 1000).round(1).tolist(),
                             "dof_err_deg": dict(zip(names, np.round(track[-1], 1).tolist()))}
            if sensors and f in snap_frames:
                snap(sensors, f"ep{ep}_grasp{snap_frames[f]:+d}")
        for _ in range(END_SETTLE_STEPS):
            simulation_app.update()
        end_pos = to_np(bar.get_world_poses()[0]).reshape(3)

        release_tcp = c.grasp_center_world_m(joints, jmap, np.array(e["release_state"]))
        hold = slice(e["grasp_frame"] + 10, e["release_frame"] - 10)
        real_hold_deg = float(np.degrees(jmap.gripper_to_urdf_rad(float(np.mean(state[hold, 5])))))
        row = {
            "episode": ep,
            "lift_m": round(max(bar_z) - start_z, 4),
            "end_to_release_tcp_m": round(float(np.linalg.norm(end_pos[:2] - release_tcp[:2])), 4),
            "end_in_place_inner": c.in_rect_table(base, end_pos[:2], c.inner_rect(c.PLACE_ZONE_OUTER_M)),
            "end_table_xy_mm": (base.world_to_table(end_pos[:2]) * 1000).round(1).tolist(),
            "hold_gripper_deg_sim": round(float(np.mean(grip_deg[hold])), 2),
            "hold_gripper_deg_real": round(real_hold_deg, 2),
            "grasp_dbg": grasp_dbg,
            "bar_moved_before_grasp_m": round(float(np.linalg.norm(bar_at_grasp[:2] - start_pos[:2])), 4),
            "max_track_err_deg": {n: round(float(np.abs(np.array(track)[:, i]).max()), 1) for i, n in enumerate(names) if n != "gripper"},
        }
        row["pass"] = row["lift_m"] >= LIFT_MIN_M and row["end_to_release_tcp_m"] < RELEASE_TOL_M
        rows.append(row)
        print(f"[replay] {row}", flush=True)

    summary = {"usd": str(usd), "bar_mass_kg": args.bar_mass_kg, "arm_source": args.arm_source,
               "base_yaw_deg": round(float(np.degrees(base.yaw_rad)), 2), "base_t_mm": (base.t_m * 1000).round(1).tolist(),
               "rows": rows, "pass": all(r["pass"] for r in rows)}
    (args.out / "replay_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"[replay] {'PASS' if summary['pass'] else 'FAIL'} {sum(r['pass'] for r in rows)}/{len(rows)} "
          f"-> {args.out / 'replay_summary.json'} ({time.time() - t_start:.0f}s)", flush=True)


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
