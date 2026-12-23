"""학습된 ACT를 Isaac SO-101 셀에서 평가한다 (데스크톱, conda `isaacsim`). 시뮬 ↔ 실물 격차표용.

먼저 다른 터미널에서 추론 서버(conda `lerobot`)를 띄운다: `sim_so101/policy_server.py --ckpt ... --port 5560`.
셀·카메라·구동은 `record_scripted.py`를 그대로 불러 쓴다(같은 setup). 그래서 그 스크립트의 인자도 받는다.
겉모습은 시뮬 시연의 무작위 범위 가운데로 고정한다(`cell_scene.Appearance.nominal`: 검은 팔, 어두운 배경), 정면 카메라는 기준 자세.
`--no-randomize`를 주면 URDF 기본 겉모습(노란 팔·밝은 배경)이 되어 실물과 크게 다르다 — 쓰지 않는다.

실물 lerobot-rollout과 맞춘 것:
- 시작 자세: 시연 첫 프레임 평균(`so101_preflight.DEMO_START_POSE`) — LOG-031을 고친 실물 실행기와 같다 (실물에서는 B 기본 15회만 해당, 어려운 조건 30회는 고치기 전)
- 목표 제한: 매 프레임 목표를 지금 자세에서 ±MAX_RELATIVE_TARGET 안으로 자른다 (`--robot.max_relative_target=10`)
- 30 fps, 40 s(1200프레임) 제한. 성공이 보이면 일찍 끝낸다(실물에서 사람이 → 누른 것에 해당)
- 손목 영상: 시뮬 시연 변환 때와 같은 흐림·잡음(`so101core.wrist_degrade`), 에피소드마다 σ 하나
판정: `p2core.judge.judge_episode` (실물·P2와 같은 실패 유형), 놓는 구역 안쪽 테이프 사각형, 책상 좌표.

실행 (저장소 밖 폴더에서):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_so101/isaac/evaluate_policy.py --headless \
        --policy-name act80k --port 5560 --out ~/isaac_runs/so101_eval/act80k.jsonl [--only base --count 1]
출력: 시도마다 JSONL 한 줄, 조건마다 첫 시도의 첫 프레임 PNG(부호 확인용), --save-video면 프레임 npz
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import record_scripted as rs  # SimulationApp을 띄우고 셀 도구를 준다 (인자는 parse_known_args로 같이 읽힌다)

import cv2  # noqa: E402
import numpy as np  # noqa: E402

SIM_ROOT = Path(__file__).resolve().parents[1]
CELL_ROOT = SIM_ROOT.parent
sys.path.insert(0, str(CELL_ROOT / "real_so101" / "tools"))
sys.path.insert(0, str(CELL_ROOT / "sim_p2"))
from so101core.wrist_degrade import WRIST_BLUR_SIGMA_PX, WRIST_NOISE_STD, degrade_wrist  # noqa: E402
from p2core import judge as pj  # noqa: E402
from so101_preflight import DEMO_START_POSE  # noqa: E402
from so101core import cell as c  # noqa: E402
from so101core import eval_conditions as ec  # noqa: E402
from so101core import policy_link as pl  # noqa: E402
from so101core import scripted as sc  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--policy-name", required=True, help="결과에 적을 이름 (act80k, mix80k ...)")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=5560)
parser.add_argument("--out", type=Path, required=True, help="결과 JSONL (있으면 이어 쓴다: 이미 있는 시드는 건너뜀)")
parser.add_argument("--only", nargs="*", default=None, help="이 조건만 (eval_conditions.DEFAULT_COUNTS 이름)")
parser.add_argument("--count", type=int, default=0, help="조건마다 시도 수 (0이면 DEFAULT_COUNTS)")
parser.add_argument("--max-frames", type=int, default=1200)
parser.add_argument("--start-poses", type=Path, default=None,
                    help="시작 자세 JSON {\"poses\": [[6개 값], ...]} — 시드 순서로 돌려 쓴다 (없으면 시연 평균 START_POSE)")
parser.add_argument("--save-video", action="store_true", help="시도마다 정면·손목 프레임 저장 (JPEG npz, 느리다)")
args, _ = parser.parse_known_args()

MAX_RELATIVE_TARGET = 10.0  # LeRobot 단위 (관절 deg, 그리퍼 %) — 실물 평가 명령과 같다
RELEASED_GRIPPER_PCT = 20.0  # 끝에서 그리퍼가 이만큼 열려 있으면 "놓았다" (쥔 값 실물 17 %·시뮬 5 %, 놓기 49 %)
SUCCESS_HOLD_FRAMES = 30  # 놓는 구역 안 책상 위에 1 s 가만히 있으면 성공으로 보고 일찍 끝낸다
STILL_SPEED_M_S = 0.01
START_POSE = np.array([DEMO_START_POSE[j][0] for j in
                       ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")], dtype=np.float32)


def load_start_poses(path: Path | None) -> np.ndarray:
    """(N, 6) LeRobot 단위. 실물에서 처진 채 시작한 자세(LOG-031)를 시뮬에서 되살릴 때 파일로 준다."""
    if path is None:
        return START_POSE[None]
    poses = np.array(json.loads(path.read_text(encoding="utf-8"))["poses"], dtype=np.float32)
    if poses.ndim != 2 or poses.shape[1] != START_POSE.size:
        raise ValueError(f"{path}: poses는 (N, {START_POSE.size})이어야 한다, 받은 shape {poses.shape}")
    return poses


def place_tray() -> pj.TrayRegion:
    x0, y0, x1, y1 = c.inner_rect(c.PLACE_ZONE_OUTER_M)
    return pj.TrayRegion((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, floor_z_m=0.0)


def bar_table_xyz(base: c.BasePose, world_xyz: np.ndarray) -> np.ndarray:
    return np.append(base.world_to_table(world_xyz[:2]), world_xyz[2])


def clamp_relative(goal: np.ndarray, present: np.ndarray) -> np.ndarray:
    return present + np.clip(goal - present, -MAX_RELATIVE_TARGET, MAX_RELATIVE_TARGET)


def reset_scene(ctx: dict, trial: ec.Trial, start_pose: np.ndarray) -> None:
    robot, bar, base = ctx["robot"], ctx["bar"], ctx["base"]
    q0 = rs.to_dof(ctx["names"], ctx["jmap"], start_pose)
    robot.set_dof_positions(q0)
    robot.set_dof_position_targets(q0)
    robot.set_dof_velocities(np.zeros_like(q0))
    u = sc.axis_world(base, trial.bar_yaw_table_rad)
    pos = np.append(base.table_to_world(trial.bar_table_xy_m), c.BAR_SIZE_M[2] / 2)
    bar.set_world_poses(positions=[pos.tolist()], orientations=[rs.yaw_quat_wxyz(float(np.arctan2(u[1], u[0])))])
    bar.set_velocities(np.zeros((1, 3)), np.zeros((1, 3)))
    for _ in range(rs.SETTLE_STEPS):
        rs.move_wrist_camera(ctx)
        rs.simulation_app.update()


def placed_still(base: c.BasePose, tray: pj.TrayRegion, traj: list[np.ndarray]) -> bool:
    if len(traj) < SUCCESS_HOLD_FRAMES:
        return False
    recent = np.array(traj[-SUCCESS_HOLD_FRAMES:])
    end = recent[-1]
    resting = abs(end[2] - c.BAR_SIZE_M[2] / 2) <= pj.REST_TOLERANCE_M
    speed = np.linalg.norm(recent[-1] - recent[0]) / (SUCCESS_HOLD_FRAMES / 30)
    return tray.contains(end[0], end[1]) and resting and speed < STILL_SPEED_M_S


def run_trial(ctx: dict, client: pl.PolicyClient, trial: ec.Trial, tray: pj.TrayRegion, snapshot_dir: Path | None,
              start_pose: np.ndarray) -> dict:
    robot, bar, names, jmap, sensors, base = (ctx[x] for x in ("robot", "bar", "names", "jmap", "sensors", "base"))
    rng = np.random.default_rng(trial.seed + 777)
    sigma = float(rng.uniform(*WRIST_BLUR_SIGMA_PX))
    reset_scene(ctx, trial, start_pose)
    client.reset()
    traj, infer_ms, clamped, video = [], [], 0, {"front": [], "wrist": []}
    lifted_once, start_z = False, None
    state = None
    t0 = time.time()
    for frame in range(args.max_frames):
        imgs = {name: rs.grab(s) for name, s in sensors.items()}
        if any(v is None for v in imgs.values()):
            raise RuntimeError("카메라 영상이 비었다 (렌더 준비 전)")
        degraded, _sigma = degrade_wrist([imgs["wrist"]], rng, (sigma, sigma), WRIST_NOISE_STD)
        imgs["wrist"] = degraded[0]
        if frame == 0 and snapshot_dir is not None:
            for name, img in imgs.items():
                cv2.imwrite(str(snapshot_dir / f"{trial.condition}_{name}.png"), img[..., ::-1])
        if args.save_video:
            for name, img in imgs.items():
                video[name].append(img)
        q = dict(zip(names, rs.to_np(robot.get_dof_positions()).reshape(-1).astype(float)))
        state = jmap.urdf_to_state(q).astype(np.float32)
        goal, ms = client.step(imgs, state)
        infer_ms.append(ms)
        target = clamp_relative(goal, state)
        clamped += int(np.any(np.abs(goal - state) > MAX_RELATIVE_TARGET))
        robot.set_dof_position_targets(rs.to_dof(names, jmap, target))
        for _ in range(rs.STEPS_PER_FRAME):
            rs.move_wrist_camera(ctx)
            rs.simulation_app.update()
        pos = bar_table_xyz(base, rs.to_np(bar.get_world_poses()[0]).reshape(3))
        start_z = pos[2] if start_z is None else start_z
        traj.append(pos)
        lifted_once = lifted_once or pos[2] - start_z >= pj.LIFT_HEIGHT_M
        if lifted_once and placed_still(base, tray, traj):
            break
    for _ in range(rs.END_SETTLE_STEPS):
        rs.simulation_app.update()
    traj.append(bar_table_xyz(base, rs.to_np(bar.get_world_poses()[0]).reshape(3)))
    gripper_pct = float(state[5]) if state is not None else 0.0
    outcome = pj.judge_episode(np.array(traj), c.BAR_SIZE_M[2], tray, gripper_released=gripper_pct >= RELEASED_GRIPPER_PCT)
    if args.save_video:
        save_video(trial, video)
    return {"policy": args.policy_name, "group": trial.group, "condition": trial.condition, "index": trial.index,
            "seed": trial.seed, "success": outcome.success, "failure": outcome.failure.value if outcome.failure else None,
            "lifted": outcome.lifted, "max_lift_mm": round(outcome.max_lift_m * 1000, 1), "frames": frame + 1,
            "sim_time_s": round((frame + 1) / 30, 1), "wall_s": round(time.time() - t0, 1),
            "bar_start_table_mm": (trial.bar_table_xy_m * 1000).round(1).tolist(),
            "bar_yaw_deg": round(float(np.degrees(trial.bar_yaw_table_rad)), 1),
            "bar_end_table_mm": (traj[-1] * 1000).round(1).tolist(), "end_gripper_pct": round(gripper_pct, 1),
            "wrist_sigma_px": round(sigma, 2), "clamped_frac": round(clamped / (frame + 1), 3),
            "infer_ms_mean": round(float(np.mean(infer_ms)), 1), "start_pose": np.round(start_pose.astype(float), 1).tolist()}


def save_video(trial: ec.Trial, video: dict[str, list[np.ndarray]]) -> None:
    """정면·손목 프레임을 JPEG로 묶어 npz로 저장한다 (isaacsim 환경의 cv2는 mp4를 쓰지 못한다 — 12-23 확인).
    형식은 record_scripted 시연과 같다: <cam>_jpg (이어 붙인 바이트), <cam>_offsets (T+1,)."""
    out_dir = args.out.parent / f"{args.policy_name}_video"
    out_dir.mkdir(parents=True, exist_ok=True)
    packed = {}
    for cam, frames in video.items():
        packed[f"{cam}_jpg"], packed[f"{cam}_offsets"] = rs.jpeg_pack(frames)
    np.savez(out_dir / f"{trial.condition}_{trial.index:02d}_seed{trial.seed}.npz", **packed)


def select_trials() -> list[ec.Trial]:
    counts = dict(ec.DEFAULT_COUNTS)
    if args.only:
        unknown = set(args.only) - set(counts)
        if unknown:
            raise SystemExit(f"모르는 조건: {sorted(unknown)} (가능: {list(counts)})")
        counts = {k: v for k, v in counts.items() if k in args.only}
    if args.count:
        counts = {k: args.count for k in counts}
    # 시드는 조건 순서·수와 무관하게 고정되도록 전체 기본 목록에서 고른다 (A·B 짝 비교)
    full = ec.make_trials({k: max(v, counts.get(k, 0)) for k, v in ec.DEFAULT_COUNTS.items()})
    return [t for t in full if t.condition in counts and t.index < counts[t.condition]]


def main() -> None:
    if rs.args.no_randomize:
        raise SystemExit("--no-randomize는 노란 팔·밝은 배경이라 실물과 다르다. 빼고 돌린다 (겉모습은 nominal로 고정)")
    ctx = rs.setup()
    print(f"[eval] 겉모습 고정 {ctx['look'].nominal()}", flush=True)
    tray = place_tray()
    start_poses = load_start_poses(args.start_poses)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if args.out.exists():
        done = {json.loads(line)["seed"] for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()}
    snapshot_dir = args.out.parent / f"{args.policy_name}_first_frames"
    snapshot_dir.mkdir(exist_ok=True)
    client = pl.PolicyClient(args.host, args.port)
    print(f"[eval] server {client.ping()!r}", flush=True)
    trials = select_trials()
    seen_conditions = set()
    for i, trial in enumerate(trials):
        if trial.seed in done:
            seen_conditions.add(trial.condition)
            continue
        snap = None if trial.condition in seen_conditions else snapshot_dir
        seen_conditions.add(trial.condition)
        result = run_trial(ctx, client, trial, tray, snap, start_poses[trial.seed % len(start_poses)])
        with args.out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(result, ensure_ascii=False) + "\n")
        print(f"[eval] {i + 1}/{len(trials)} {result} ({time.time() - rs.t_start:.0f}s)", flush=True)
    client.close()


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
        rs.simulation_app.close()
