"""실물 어려운 조건 녹화(A·B 30회씩)에서 움직임을 숫자로 잰다 — "B가 더 자연스러웠다"는 관찰 확인용 (노트북 conda `lerobot`).

팔 5관절만 쓴다 (observation.state·action, deg, 30 fps). 에피소드마다 구해 정책별로 평균한다.
- 속도: |관절 속도| 평균 (deg/s)
- 가속도: |관절 가속도| 평균 (deg/s^2) — 엔코더 눈금 하나(약 0.09 deg)가 약 79 deg/s^2라 잡음이 크다
- 가속도/속도: 빠를수록 가속도도 커지는 것을 나눠 본 값 (1/s) — 느리면 잡음 때문에 커진다
- 계획 경계 튐: 100스텝마다 새 chunk로 넘어갈 때 목표가 한 프레임에 바뀐 최대 관절 각도 (deg), 에피소드 중앙값

실행: python so101_motion_stats.py [--root C:/Users/Admin/lerobot_datasets]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

FPS = 30.0
CHUNK_STEPS = 100
ARM_JOINTS = 5  # 그리퍼(%)는 단위가 달라 뺀다
SUCCESS_MAX_FRAMES = 1100  # 성공은 →로 일찍 끝난다, 실패는 40 s(약 1157프레임)를 채운다
POLICIES = {"act80k": "A 실물만", "mix80k": "B 실물+시뮬"}


def episode_stats(state_deg: np.ndarray, action_deg: np.ndarray) -> dict[str, float]:
    velocity = np.diff(state_deg, axis=0) * FPS
    goal_step = np.abs(np.diff(action_deg, axis=0)).max(axis=1)
    boundaries = np.arange(CHUNK_STEPS, len(action_deg), CHUNK_STEPS) - 1
    speed, accel = np.abs(velocity).mean(), np.abs(np.diff(velocity, axis=0) * FPS).mean()
    return {"속도": speed, "가속도": accel, "가속도/속도": accel / speed,
            "경계 튐": float(np.median(goal_step[boundaries]))}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.home() / "lerobot_datasets")
    root = parser.parse_args().root
    rows = []
    for policy, label in POLICIES.items():
        datasets = [d for c in ("rot30", "rot60", "edge") for d in sorted(root.glob(f"rollout_eval_so101_bar_v1_{policy}_{c}_*"))]
        for dataset in datasets:
            columns = ["episode_index", "frame_index", "observation.state", "action"]
            frames = pd.concat(pd.read_parquet(p, columns=columns) for p in sorted((dataset / "data").rglob("*.parquet")))
            for _, ep in frames.groupby("episode_index"):
                ep = ep.sort_values("frame_index")
                state, action = (np.stack(ep[c])[:, :ARM_JOINTS] for c in ("observation.state", "action"))
                rows.append({"정책": label, "일찍 끝남": len(ep) < SUCCESS_MAX_FRAMES, **episode_stats(state, action)})
    table = pd.DataFrame(rows)
    metrics = ["속도", "가속도", "가속도/속도", "경계 튐"]
    print(table.groupby("정책")[metrics].agg(["size", "mean"]).round(1).to_string())
    print(table.groupby(["일찍 끝남", "정책"])[metrics].agg(["size", "mean"]).round(1).to_string())


if __name__ == "__main__":
    main()
