"""실물 시연에서 '막대를 쥔 순간'과 '놓기 직전' 관절 상태를 뽑아 테스트 자료로 저장한다 (conda `lerobot` 환경).

그리퍼 값(0 닫힘 ~ 100 열림)은 모든 시연에서 닫힘(~2) → 열림(35~45) → 막대를 쥐고 약 17에서 멈춤 →
놓으려고 다시 열림(45~48) → 닫힘 순서였다. 첫 열림 뒤 'HOLD_MIN < 그리퍼 < HOLD_MAX'가 가장 길게 이어진 구간을
쥔 구간으로 보고, 그 시작 + GRASP_SETTLE_FRAMES 프레임을 '쥔 순간', 마지막 프레임을 '놓기 직전'으로 쓴다.

  python extract_grasp_events.py [--dataset-root ...] [--out ...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

DATASET_ROOT = Path.home() / "lerobot_datasets" / "so101_bar_v1"
OUT = Path(__file__).resolve().parents[1] / "so101core" / "tests" / "data" / "so101_bar_v1_grasp_release.json"
EXCLUDED_EPISODES = {6}  # LOG-016
OPENED_PCT = 30.0  # 이보다 크면 '열었다'
HOLD_MIN_PCT, HOLD_MAX_PCT = 10.0, 25.0  # 막대를 쥐면 약 17 %에서 멈춘다
GRASP_SETTLE_FRAMES = 5  # 닫히기 시작한 뒤 자리 잡을 때까지 (30 fps에서 0.17 s)


def grasp_release(state: np.ndarray) -> tuple[int, int]:
    """(T, 6) 상태(deg, 그리퍼 %) -> (쥔 순간, 놓기 직전) 프레임 번호."""
    g = state[:, 5]
    opened = int(np.argmax(g > OPENED_PCT))
    if g[opened] <= OPENED_PCT:
        raise ValueError("그리퍼를 연 적이 없다")
    idx = np.nonzero((g > HOLD_MIN_PCT) & (g < HOLD_MAX_PCT) & (np.arange(len(g)) > opened))[0]
    if len(idx) == 0:
        raise ValueError("쥔 구간이 없다")
    runs = np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1)
    run = max(runs, key=len)
    return int(run[0]) + GRASP_SETTLE_FRAMES, int(run[-1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset-root", type=Path, default=DATASET_ROOT)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    df = pd.concat(
        pd.read_parquet(p, columns=["observation.state", "episode_index"])
        for p in sorted((args.dataset_root / "data").rglob("*.parquet"))
    )
    episodes = []
    for ep in sorted(set(df.episode_index) - EXCLUDED_EPISODES):
        state = np.stack(df[df.episode_index == ep]["observation.state"].to_numpy()).astype(float)
        g, r = grasp_release(state)
        episodes.append({"episode_index": int(ep), "grasp_frame": g, "release_frame": r,
                         "grasp_state": state[g].round(3).tolist(), "release_state": state[r].round(3).tolist()})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": "lerobot dataset local/so101_bar_v1 (laptop), episodes except 6",
        "state_order": ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"],
        "units": "deg (LeRobot DEGREES), gripper % (0 closed, 100 open)",
        "episodes": episodes,
    }
    args.out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(episodes)}개 -> {args.out}")


if __name__ == "__main__":
    main()
