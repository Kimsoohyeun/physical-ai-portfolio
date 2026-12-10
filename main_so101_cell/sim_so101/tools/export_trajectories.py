"""시연 관절 궤적(action·state)을 npz로 뽑는다 — Isaac 환경(conda `isaacsim`)에는 pyarrow가 없어서다.

데스크톱 (conda `lerobot`):
    ~/miniforge3/envs/lerobot/bin/python ~/Project/main_so101_cell/sim_so101/tools/export_trajectories.py

출력: ~/isaac_runs/so101_traj/so101_bar_v1.npz (Git 밖)
  ep<N>_action, ep<N>_state: (T, 6) float32, LeRobot 단위 (deg × 5, 그리퍼 %), 30 fps
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATASET_ROOT = Path.home() / "lerobot_datasets" / "so101_bar_v1"
OUT = Path.home() / "isaac_runs" / "so101_traj" / "so101_bar_v1.npz"
EXCLUDED_EPISODES = {6}  # LOG-016


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset-root", type=Path, default=DATASET_ROOT)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    df = pd.concat(
        pd.read_parquet(p, columns=["action", "observation.state", "episode_index", "frame_index"])
        for p in sorted((args.dataset_root / "data").rglob("*.parquet"))
    )
    arrays: dict[str, np.ndarray] = {}
    for ep in sorted(set(df.episode_index) - EXCLUDED_EPISODES):
        d = df[df.episode_index == ep].sort_values("frame_index")
        arrays[f"ep{ep}_action"] = np.stack(d["action"].to_numpy()).astype(np.float32)
        arrays[f"ep{ep}_state"] = np.stack(d["observation.state"].to_numpy()).astype(np.float32)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **arrays)
    print(f"{len(arrays) // 2}개 에피소드 -> {args.out}")


if __name__ == "__main__":
    main()
