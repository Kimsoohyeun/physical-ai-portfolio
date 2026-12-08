"""원시 시연 `.npz` 폴더 → LeRobot 0.7.1 데이터셋 변환 (데스크톱 conda `lerobot` 환경 전용).

Isaac Sim과 LeRobot의 conda 환경이 다르므로 수집(`isaac/record_demos.py`)과 변환(이 파일)을 분리했다.

실행 예:
    ~/miniforge3/envs/lerobot/bin/python ~/Project/main_so101_cell/sim_p2/convert_to_lerobot.py \
        --raw-dir ~/isaac_runs/p2_demos_raw \
        --out-dir ~/lerobot_datasets/p2_franka_block_200 \
        --repo-id local/p2_franka_block_200
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import yaml
from lerobot.datasets.lerobot_dataset import LeRobotDataset

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p2core.demo_format import STATE_ACTION_DIM, STATE_ACTION_NAMES, validate_raw_episode  # noqa: E402

DEFAULT_CONFIG = Path(__file__).resolve().parent / "config" / "p2.yaml"


def build_features(resolution_hw: tuple[int, int]) -> dict:
    h_px, w_px = resolution_hw
    names = list(STATE_ACTION_NAMES)
    return {
        "observation.images.top": {
            "dtype": "video",
            "shape": (h_px, w_px, 3),
            "names": ["height", "width", "channel"],
        },
        "observation.state": {
            "dtype": "float32",
            "shape": (STATE_ACTION_DIM,),
            "names": names,
        },
        "action": {
            "dtype": "float32",
            "shape": (STATE_ACTION_DIM,),
            "names": names,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, required=True, help="record_demos.py가 만든 .npz 폴더")
    parser.add_argument("--out-dir", type=Path, required=True, help="LeRobot 데이터셋을 저장할 폴더 (저장소 밖)")
    parser.add_argument("--repo-id", type=str, default="local/p2_franka_block")
    parser.add_argument("--max-episodes", type=int, default=0, help=">0이면 앞에서 이만큼만 변환 (50/100/200 실험용)")
    parser.add_argument("--overwrite", action="store_true", help="out-dir이 이미 있으면 지우고 다시 만든다")
    args = parser.parse_args()

    cfg = yaml.safe_load(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    dc = cfg["demo_collection"]
    fps = int(dc["control_hz"])
    task_text = str(dc["task_text"])
    expected_hw = tuple(cfg["camera"]["resolution_hw"])

    npz_files = sorted(args.raw_dir.glob("ep_*.npz"))
    if not npz_files:
        raise FileNotFoundError(f"시연 파일(ep_*.npz)을 찾지 못했다: {args.raw_dir}")
    if args.max_episodes > 0:
        npz_files = npz_files[: args.max_episodes]

    if args.out_dir.exists():
        if not args.overwrite:
            raise FileExistsError(f"이미 존재한다: {args.out_dir} (--overwrite로 덮어쓰기 가능)")
        shutil.rmtree(args.out_dir)

    dataset = LeRobotDataset.create(
        repo_id=args.repo_id,
        fps=fps,
        features=build_features(expected_hw),
        root=args.out_dir,
        robot_type="franka",
        use_videos=True,
    )

    t0 = time.time()
    total_frames = 0
    state_min = np.full(STATE_ACTION_DIM, np.inf, dtype=np.float32)
    state_max = np.full(STATE_ACTION_DIM, -np.inf, dtype=np.float32)

    for idx, path in enumerate(npz_files):
        with np.load(path) as data:
            images = data["images"]
            states = data["states"]
            actions = data["actions"]
        validate_raw_episode(images, states, actions, expected_hw=expected_hw)

        for t in range(len(images)):
            dataset.add_frame({
                "observation.images.top": images[t],
                "observation.state": states[t],
                "action": actions[t],
                "task": task_text,
            })
        dataset.save_episode()

        total_frames += len(images)
        state_min = np.minimum(state_min, states.min(axis=0))
        state_max = np.maximum(state_max, states.max(axis=0))
        if (idx + 1) % 10 == 0 or idx + 1 == len(npz_files):
            print(
                f"[convert] {idx + 1}/{len(npz_files)} episodes ({total_frames} frames, {time.time() - t0:.1f}s)",
                flush=True,
            )

    dataset.finalize()
    print(f"[convert] finalized: {args.out_dir}")
    print(f"[convert] episodes={len(npz_files)} total_frames={total_frames} fps={fps}")
    print(f"[convert] state_min={np.round(state_min, 4).tolist()}")
    print(f"[convert] state_max={np.round(state_max, 4).tolist()}")


if __name__ == "__main__":
    main()
