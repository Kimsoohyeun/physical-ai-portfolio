"""시뮬 규칙 시연(`isaac/record_scripted.py`의 npz) → LeRobot 데이터셋 (데스크톱 conda `lerobot`).

실물 데이터셋과 합칠 수 있도록(LeRobot `merge`: fps·robot_type·features가 같아야 한다) 특징 정의와 작업 문장을
실물 데이터셋(`so101_bar_v1_29ep`)의 meta에서 그대로 가져온다. 영상 인코딩 설정은 달라도 합칠 수 있다.

실행:
    ~/miniforge3/envs/lerobot/bin/python ~/Project/main_so101_cell/sim_so101/tools/convert_scripted_to_lerobot.py \
        --raw-dir ~/isaac_runs/so101_sim_raw --out-dir ~/lerobot_datasets/so101_bar_sim
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from lerobot.datasets.lerobot_dataset import LeRobotDataset

REAL_ROOT = Path.home() / "lerobot_datasets" / "so101_bar_v1_29ep"
DEFAULT_FEATURE_KEYS = {"timestamp", "frame_index", "episode_index", "index", "task_index"}  # create()가 넣는다
CAMERAS = ("front", "wrist")
# 실물 손목 카메라는 렌즈가 가까워 배경이 흐리고 센서 잡음이 있다. 12-21 눈 비교: 가우시안 σ 3 px(640×480)이면
# 케이블·테이프 테두리 흐림이 실물과 비슷하고 σ 6부터는 너무 흐리다 → 에피소드마다 σ를 이 범위에서 뽑는다
WRIST_BLUR_SIGMA_PX = (1.5, 4.0)
WRIST_NOISE_STD = 3.0  # 0~255 단위


def real_schema(real_root: Path) -> tuple[dict, int, str, str]:
    """(features, fps, robot_type, task) — 실물 데이터셋 meta에서."""
    info = json.loads((real_root / "meta" / "info.json").read_text(encoding="utf-8"))
    features = {}
    for key, feat in info["features"].items():
        if key in DEFAULT_FEATURE_KEYS:
            continue
        features[key] = {"dtype": feat["dtype"], "shape": tuple(feat["shape"]), "names": feat["names"]}
    tasks = pd.read_parquet(real_root / "meta" / "tasks.parquet")
    if len(tasks) != 1:
        raise ValueError(f"작업 문장이 하나가 아니다: {list(tasks.index)}")
    return features, int(info["fps"]), str(info["robot_type"]), str(tasks.index[0])


def decode_frames(data: np.lib.npyio.NpzFile, cam: str) -> list[np.ndarray]:
    """JPEG 이어 붙인 바이트 → RGB uint8 (480, 640, 3) 목록."""
    buf, offsets = data[f"{cam}_jpg"], data[f"{cam}_offsets"]
    frames = []
    for i in range(len(offsets) - 1):
        bgr = cv2.imdecode(buf[offsets[i]:offsets[i + 1]], cv2.IMREAD_COLOR)
        frames.append(bgr[..., ::-1].copy())
    return frames


def degrade_wrist(frames: list[np.ndarray], rng: np.random.Generator, sigma_range: tuple[float, float],
                  noise_std: float) -> tuple[list[np.ndarray], float]:
    """시뮬 손목 영상 (RGB uint8) → 실물처럼 흐림 + 잡음. 에피소드 안에서는 σ 하나 (실물 초점은 고정)."""
    if sigma_range[1] <= 0:
        return frames, 0.0
    sigma = float(rng.uniform(*sigma_range))
    out = []
    for f in frames:
        blurred = cv2.GaussianBlur(f, (0, 0), sigma).astype(np.float32)
        out.append(np.clip(blurred + rng.normal(0.0, noise_std, f.shape), 0, 255).astype(np.uint8))
    return out, sigma


def check_episode(states: np.ndarray, actions: np.ndarray, frames: dict[str, list[np.ndarray]], hw: tuple[int, int]) -> None:
    t = len(states)
    if states.shape != (t, 6) or actions.shape != (t, 6):
        raise ValueError(f"state/action 모양: {states.shape}, {actions.shape}")
    for cam, fr in frames.items():
        if len(fr) != t or fr[0].shape != (*hw, 3):
            raise ValueError(f"{cam} 영상: {len(fr)}장, {fr[0].shape} (기대 {t}장, {(*hw, 3)})")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True, help="저장소 밖")
    parser.add_argument("--repo-id", default="local/so101_bar_sim")
    parser.add_argument("--real-root", type=Path, default=REAL_ROOT)
    parser.add_argument("--max-episodes", type=int, default=0)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--wrist-blur", type=float, nargs=2, default=WRIST_BLUR_SIGMA_PX, metavar=("MIN", "MAX"),
                        help="손목 영상 가우시안 σ 범위 px (0 0이면 끔)")
    args = parser.parse_args()

    features, fps, robot_type, task = real_schema(args.real_root)
    hw = tuple(features["observation.images.front"]["shape"][:2])
    files = sorted(args.raw_dir.glob("ep_*.npz"))
    if args.max_episodes > 0:
        files = files[: args.max_episodes]
    if not files:
        raise FileNotFoundError(f"ep_*.npz가 없다: {args.raw_dir}")
    if args.out_dir.exists():
        if not args.overwrite:
            raise FileExistsError(f"이미 있다: {args.out_dir} (--overwrite)")
        shutil.rmtree(args.out_dir)

    ds = LeRobotDataset.create(repo_id=args.repo_id, fps=fps, features=features, root=args.out_dir,
                               robot_type=robot_type, use_videos=True)
    t0, total = time.time(), 0
    for i, path in enumerate(files):
        with np.load(path) as data:
            states, actions = data["state"], data["action"]
            frames = {cam: decode_frames(data, cam) for cam in CAMERAS}
            rng = np.random.default_rng(int(data["seed"]))
        frames["wrist"], sigma = degrade_wrist(frames["wrist"], rng, tuple(args.wrist_blur), WRIST_NOISE_STD)
        check_episode(states, actions, frames, hw)
        for t in range(len(states)):
            ds.add_frame({"observation.state": states[t], "action": actions[t], "task": task,
                          **{f"observation.images.{cam}": frames[cam][t] for cam in CAMERAS}})
        ds.save_episode()
        total += len(states)
        print(f"[convert] {i + 1}/{len(files)} {path.name} wrist σ {sigma:.1f} ({total} frames, {time.time() - t0:.0f}s)",
              flush=True)
    ds.finalize()
    print(f"[convert] {args.out_dir}: {len(files)} episodes, {total} frames, fps {fps}, robot_type {robot_type}, task '{task}'")


if __name__ == "__main__":
    main()
