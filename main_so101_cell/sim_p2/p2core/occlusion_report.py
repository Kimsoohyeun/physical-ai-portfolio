"""탑뷰 가림 측정(`isaac/occlusion_probe.py`)과 ACT 평가 기록을 시드로 맞춰, 가림이 실패를 설명하나 본다. 순수 파이썬.

질문: ACT 성공률이 블록 y에 따라 달라지는 것(79% → 35%)이 "잡기 전에 블록이 얼마나 오래 가려지나"로 설명되나?
- 블라인드 시간 `blind_s` = 닫기 시작 시각 − (그 전에 블록이 마지막으로 `visible_thresh` 이상 보인 시각) [s].
  클수록 정책이 블록을 보지 못한 채 오래 움직였다는 뜻이다.
- 지표마다 3분위 구간별 ACT 성공률과 점이연 상관(성공 0/1과의 피어슨 상관)을 낸다.

실행 (저장소 루트):
    PYTHONPATH=main_so101_cell/sim_p2 .venv/bin/python main_so101_cell/sim_p2/p2core/occlusion_report.py
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from p2core.records import read_jsonl  # noqa: E402

TIMELINE_DT_S: float = 0.1  # probe의 timeline_10hz 간격


def blind_time_s(timeline: Sequence[float], close_t_s: float, dt_s: float = TIMELINE_DT_S,
                 visible_thresh: float = 0.5) -> float:
    """timeline[k]는 시각 (k+1)·dt_s의 보이는 비율(0~1). 닫기 시작 전 마지막으로 thresh 이상 보인 뒤 흐른 시간 [s].

    닫기 전에 한 번도 thresh 이상 보이지 않았으면 close_t_s 전체를 블라인드로 본다.
    """
    if close_t_s < 0:
        raise ValueError(f"close_t_s={close_t_s}")
    last_seen = 0.0
    for k, frac in enumerate(timeline):
        t = (k + 1) * dt_s
        if t > close_t_s + 1e-9:
            break
        if frac >= visible_thresh:
            last_seen = t
    return close_t_s - last_seen


def point_biserial(x: Sequence[float], success: Sequence[bool]) -> float:
    """연속값 x와 성공(0/1)의 피어슨 상관. 분산이 0이면 nan."""
    if len(x) != len(success) or len(x) < 2:
        raise ValueError("길이가 같고 2개 이상이어야 한다")
    n = len(x)
    y = [1.0 if s else 0.0 for s in success]
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return float("nan")
    return sxy / math.sqrt(sxx * syy)


def tertile_rows(x: Sequence[float], success: Sequence[bool]) -> list[tuple[float, float, int, int]]:
    """x를 크기순으로 3등분 → [(구간 최솟값, 최댓값, 성공 수, 개수)]. 같은 값이 경계에 걸리면 순서대로 나눈다."""
    order = sorted(range(len(x)), key=lambda i: x[i])
    n = len(order)
    cuts = [0, round(n / 3), round(2 * n / 3), n]
    rows = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        idx = order[a:b]
        if not idx:
            continue
        rows.append((x[idx[0]], x[idx[-1]], sum(success[i] for i in idx), len(idx)))
    return rows


def build_report(probe_path: Path, act_path: Path, visible_thresh: float = 0.5) -> str:
    probe = {}
    for line in probe_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            probe[r["seed"]] = r
    act = {r.seed: r.success for r in read_jsonl(act_path)}
    seeds = sorted(s for s in probe if s in act and probe[s]["close_t_s"] is not None)
    if not seeds:
        raise ValueError("시드가 맞는 기록이 없다")
    succ = [act[s] for s in seeds]
    metrics = {
        "블록 y [cm]": [probe[s]["y_m"] * 100 for s in seeds],
        "블라인드 시간 [s]": [blind_time_s(probe[s]["timeline_10hz"], probe[s]["close_t_s"], visible_thresh=visible_thresh)
                         for s in seeds],
        "닫기 직전 1 s 평균 보임 [%]": [probe[s]["visible_window_mean"] * 100 for s in seeds],
        "닫기 시작 시각 [s]": [probe[s]["close_t_s"] for s in seeds],
    }
    out = [f"# 탑뷰 가림 vs ACT 성공 ({len(seeds)}개 시드, 규칙 기반 궤적으로 측정, 보임 기준 {visible_thresh:.0%})", ""]
    out += ["| 지표 | 성공과의 상관 r | 3분위 구간별 ACT 성공 |", "|---|---|---|"]
    for name, x in metrics.items():
        r = point_biserial(x, succ)
        cells = ", ".join(f"{lo:.2f}~{hi:.2f}: {k}/{n}" for lo, hi, k, n in tertile_rows(x, succ))
        out.append(f"| {name} | {r:+.2f} | {cells} |")
    ry = point_biserial(metrics["블록 y [cm]"], [b > sorted(metrics["블라인드 시간 [s]"])[len(seeds) // 2]
                                                  for b in metrics["블라인드 시간 [s]"]])
    out += ["", f"참고: y와 '블라인드 시간이 중앙값보다 긺'의 상관 r = {ry:+.2f}",
            "해석: |r|이 y보다 크고 구간별 성공률 차이가 더 뚜렷하면 가림이 y 효과를 설명한다고 본다. "
            "규칙 궤적은 ACT 궤적의 대리값이다."]
    return "\n".join(out) + "\n"


def main() -> None:
    repo = Path(__file__).resolve().parents[3]
    p = argparse.ArgumentParser()
    p.add_argument("--probe", type=Path, default=repo / "results/p2/analysis/occlusion_rule_base.jsonl")
    p.add_argument("--act", type=Path, default=repo / "results/p2/act_base.jsonl")
    p.add_argument("--visible-thresh", type=float, default=0.5)
    p.add_argument("--out", type=Path, default=repo / "results/p2/analysis/occlusion_vs_act.md")
    a = p.parse_args()
    text = build_report(a.probe, a.act, a.visible_thresh)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
