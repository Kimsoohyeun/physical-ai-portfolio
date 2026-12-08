"""P2 3단계: 규칙 기반 ①-a 성공 시연 200개 수집 → 원시 `.npz` 저장 (06 문서 5-②). 데스크톱 Isaac 전용.

실행 (저장소 밖 폴더에서, 오래 걸리므로 tmux 안에서):
    # 먼저 5개 연기 시험
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_p2/isaac/record_demos.py --headless --num-episodes 5 --out-dir ~/isaac_runs/p2_demos_smoke

    # 본 수집 200개 (중단돼도 같은 --out-dir로 다시 실행하면 이어서 수집)
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_p2/isaac/record_demos.py --headless --num-episodes 200 --out-dir ~/isaac_runs/p2_demos_raw

- 시드는 학습 전용 범위(0 ~ 99,999, `Condition.BASE`)만 사용한다. 평가 시드(1,000,000~)와 절대 겹치지 않는다.
- 60 Hz 물리에서 30 Hz(2스텝마다)로 탑뷰 RGB (480, 640, 3) uint8 + 상태 (8,) + 행동 (8,)을 기록한다.
- 성공 판정(`p2core.judge`)을 통과한 에피소드만 저장한다.
- LeRobot 데이터셋 변환은 별도 conda 환경(`lerobot`)에서 `convert_to_lerobot.py`로 수행한다.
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
parser.add_argument("--num-episodes", type=int, default=200, help="모을 성공 시연 개수")
parser.add_argument("--start-seed", type=int, default=0, help="학습 시드 시작 번호 (0 ~ 99,999)")
parser.add_argument("--out-dir", type=Path, default=Path.home() / "isaac_runs" / "p2_demos_raw")
parser.add_argument("--no-variation", action="store_true", help="디버깅용: 궤적 무작위화 끄기")
args, _ = parser.parse_known_args()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from isaac.episode_runner import tray_region  # noqa: E402
from isaac.rule_policy import RulePickPlace, enable_examples_extension  # noqa: E402
from isaac.scene import P2Scene, load_config  # noqa: E402
from p2core.demo_format import (  # noqa: E402
    extract_8d_vector,
    sample_demo_variation,
    validate_raw_episode,
)
from p2core.episode import Condition, TRAIN_SEED_MAX, make_episode, seed_split  # noqa: E402
from p2core.geometry import table_to_world  # noqa: E402
from p2core.judge import judge_episode  # noqa: E402


def load_existing_manifest(manifest_path: Path) -> tuple[int, set[int]]:
    """이미 저장된 성공 에피소드 수와 사용된 시드 집합을 읽는다 (중단 후 재개용)."""
    if not manifest_path.exists():
        return 0, set()
    used_seeds: set[int] = set()
    saved_count = 0
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        used_seeds.add(int(row["seed"]))
        if row.get("saved"):
            saved_count += 1
    return saved_count, used_seeds


def record_one_episode(sim_app, scene: P2Scene, policy: RulePickPlace, seed: int, cfg: dict, use_variation: bool):
    """시드 1개를 실행해 (성공 여부, outcome, duration_s, images, states, actions, variation_dict)를 반환한다."""
    if seed_split(seed) != "train":
        raise ValueError(f"시연 수집은 학습 시드만 허용한다: {seed}")

    dt = cfg["physics"]["dt_s"]
    ec = cfg["episode"]
    dc = cfg["demo_collection"]
    stride = max(1, int(round((1.0 / dt) / dc["control_hz"])))
    arm_names = list(dc["arm_joint_names"])
    finger_names = list(dc["finger_joint_names"])

    ep = make_episode(seed, Condition.BASE)
    scene.apply_episode(ep)

    dof_names = list(scene.robot.dof_names)
    if use_variation:
        var = sample_demo_variation(seed, dc)
        q0 = scene.robot.get_dof_positions().numpy().copy()
        for name, dq in zip(arm_names, var.home_jitter_rad):
            q0[0, dof_names.index(name)] += dq
        scene.robot.set_dof_positions(q0)
        scene.robot.set_dof_position_targets(q0)
        policy.controller._approach_height = var.approach_height_m
        policy.controller._lift_height = var.lift_height_m
        place_dx, place_dy = var.place_dx_m, var.place_dy_m
        var_meta = {
            "approach_height_m": round(var.approach_height_m, 4),
            "lift_height_m": round(var.lift_height_m, 4),
            "place_dx_m": round(place_dx, 4),
            "place_dy_m": round(place_dy, 4),
        }
    else:
        policy.controller._approach_height = float(cfg["rule_policy"]["approach_height_m"])
        policy.controller._lift_height = float(cfg["rule_policy"]["lift_height_m"])
        place_dx, place_dy = 0.0, 0.0
        var_meta = {"approach_height_m": policy.controller._approach_height, "lift_height_m": policy.controller._lift_height,
                    "place_dx_m": 0.0, "place_dy_m": 0.0}

    for _ in range(ec["settle_steps"]):
        sim_app.update()

    part = scene.parts[ep.target.part]
    start = scene.part_pose_table(ep.target.part)
    area = tuple(cfg["work_area"]["center_world_m"])
    tray_c = cfg["tray"]["center_table_m"]
    place_world = table_to_world(tray_c[0] + place_dx, tray_c[1] + place_dy, part.half_height_m, area)
    policy.reset(table_to_world(*start[:3], area), ep.target.pose.yaw_rad, place_world)

    max_steps = int(round(ec["time_limit_s"] / dt))
    post_done_steps = int(round(ec["post_done_settle_s"] / dt))

    traj = [start]
    images: list[np.ndarray] = []
    states: list[np.ndarray] = []
    actions: list[np.ndarray] = []

    step_idx = 0
    done_at: float | None = None
    while step_idx < max_steps and done_at is None and not policy.failed:
        # 제어 주기(30 Hz) 시작: 현재 관측(이미지 + 관절 상태)을 먼저 읽는다
        img = scene.capture_rgb()
        state = extract_8d_vector(scene.robot.get_dof_positions().numpy()[0], dof_names, arm_names, finger_names)

        # 제어 1틱 = 물리 stride(2)스텝
        for _ in range(stride):
            if step_idx >= max_steps or done_at is not None or policy.failed:
                break
            policy.step(dt)
            sim_app.update()
            step_idx += 1
            traj.append(scene.part_pose_table(ep.target.part))
            if policy.done:
                done_at = step_idx * dt

        # 이 30 Hz 틱 동안 정책이 지시한 목표 관절 위치를 action으로 기록
        action = extract_8d_vector(scene.robot.get_dof_position_targets().numpy()[0], dof_names, arm_names, finger_names)
        if img is not None:
            images.append(img)
            states.append(state)
            actions.append(action)

    # 판정 전 안정화 시간(episode_runner.py와 동일)
    for _ in range(post_done_steps):
        sim_app.update()
        traj.append(scene.part_pose_table(ep.target.part))

    traj_arr = np.asarray(traj)
    final_xyz = table_to_world(*traj_arr[-1, :3], area)
    fingers_open = bool(np.all(policy.finger_positions_m() >= ec["gripper_open_min_m"]))
    away = float(np.linalg.norm(policy.grasp_point_world() - final_xyz)) >= ec["gripper_clear_min_m"]
    outcome = judge_episode(traj_arr, 2.0 * part.half_height_m, tray_region(cfg), fingers_open and away)
    duration_s = round(done_at if done_at is not None else step_idx * dt, 3)

    imgs_arr = np.asarray(images, dtype=np.uint8)
    states_arr = np.asarray(states, dtype=np.float32)
    actions_arr = np.asarray(actions, dtype=np.float32)
    return outcome, duration_s, imgs_arr, states_arr, actions_arr, var_meta


def main() -> None:
    enable_examples_extension()
    cfg = load_config()
    scene = P2Scene(cfg)
    scene.build()
    app_utils.play()
    simulation_app.update()
    scene.init_after_play()
    scene.robot.reset_to_default_state()
    simulation_app.update()
    policy = RulePickPlace(cfg, cfg["robot"]["prim_path"], ["/World/parts", "/World/table"])

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.out_dir / "manifest.jsonl"
    saved_count, used_seeds = load_existing_manifest(manifest_path)
    expected_hw = tuple(cfg["camera"]["resolution_hw"])

    print(f"[demo] target={args.num_episodes} already_saved={saved_count} out_dir={args.out_dir}", flush=True)
    t_start = time.time()
    attempted_now = 0
    seed = args.start_seed

    while saved_count < args.num_episodes:
        if seed > TRAIN_SEED_MAX:
            raise RuntimeError(f"학습 시드 범위({TRAIN_SEED_MAX})를 초과했다")
        if seed in used_seeds:
            seed += 1
            continue

        outcome, duration_s, imgs, states, actions, var_meta = record_one_episode(
            simulation_app, scene, policy, seed, cfg, use_variation=not args.no_variation
        )
        attempted_now += 1
        saved = False
        ep_file = None
        if outcome.success:
            validate_raw_episode(imgs, states, actions, expected_hw=expected_hw)
            ep_file = f"ep_{saved_count:04d}_seed_{seed:05d}.npz"
            np.savez_compressed(
                args.out_dir / ep_file,
                images=imgs,
                states=states,
                actions=actions,
                seed=np.int64(seed),
                duration_s=np.float32(duration_s),
            )
            saved_count += 1
            saved = True

        row = {
            "seed": seed,
            "saved": saved,
            "file": ep_file,
            "frames": int(len(images := imgs)),
            "duration_s": duration_s,
            "failure": outcome.failure.value if outcome.failure else None,
            **var_meta,
        }
        with manifest_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        used_seeds.add(seed)

        elapsed = time.time() - t_start
        print(
            f"[demo] saved {saved_count}/{args.num_episodes} (seed={seed} ok={outcome.success} "
            f"failure={row['failure']} frames={row['frames']} dur={duration_s}s "
            f"elapsed={elapsed:.0f}s {elapsed / attempted_now:.1f}s/ep)",
            flush=True,
        )
        seed += 1

    print(f"[demo] done: {saved_count} episodes saved in {args.out_dir}", flush=True)


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
