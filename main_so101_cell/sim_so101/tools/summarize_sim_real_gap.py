"""SO-101 평가의 시뮬(JSONL) ↔ 실물(CSV) 격차표를 만든다 (저장소 루트 `.venv`).

시뮬: `results/so101_sim/<정책>.jsonl` (`isaac/evaluate_policy.py` 출력, 정책마다 100회)
실물: `real_so101/eval/*.csv` — 어려운 조건은 notes 앞부분(rot30 시계, edge 노트북 쪽 ...)으로 조건을 나눈다.
가장자리 왼쪽·오른쪽은 시뮬 ±X와 짝을 확인하지 않았으므로 40 mm 하나로 묶는다.

실행: .venv/Scripts/python main_so101_cell/sim_so101/tools/summarize_sim_real_gap.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "main_so101_cell" / "sim_p2"))
from p2core.metrics import wilson_interval  # noqa: E402

SIM_DIR = REPO / "results" / "so101_sim"
REAL_DIR = REPO / "main_so101_cell" / "real_so101" / "eval"
REAL_FILES = {
    "act80k": ("2026-12-21_act80k.csv", "2026-12-22_act80k_hard.csv"),
    "mix80k": ("2026-12-22_mix80k_base.csv", "2026-12-22_mix80k_hard.csv"),
}
SIM_ROWS = {"base": "기본", "rot30_cw": "30° 시계", "rot30_ccw": "30° 반시계", "rot60_cw": "60° 시계",
            "rot60_ccw": "60° 반시계", "edge_xneg40": "가장자리 40 mm", "edge_xpos40": "가장자리 40 mm",
            "outside_laptop30": "바깥 30 mm"}
REAL_PREFIXES = {"rot30 시계": "30° 시계", "rot30 반시계": "30° 반시계", "rot60 시계": "60° 시계",
                 "rot60 반시계": "60° 반시계", "edge 왼쪽": "가장자리 40 mm", "edge 오른쪽": "가장자리 40 mm",
                 "edge 노트북 쪽": "바깥 30 mm"}
ABORTED = "ABORTED"  # 준비 중 중단 — 실물 집계(so101_eval_summary.py)와 같이 시도 수에서 뺀다
ROWS = list(dict.fromkeys(SIM_ROWS.values()))


def load_sim(policy: str) -> dict[str, list[str]]:
    outcomes: dict[str, list[str]] = {row: [] for row in ROWS}
    for line in (SIM_DIR / f"{policy}.jsonl").read_text(encoding="utf-8").splitlines():
        trial = json.loads(line)
        outcomes[SIM_ROWS[trial["condition"]]].append("SUCCESS" if trial["success"] else trial["failure"])
    return outcomes


def real_condition(notes: str) -> str:
    matches = [row for prefix, row in REAL_PREFIXES.items() if notes.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError(f"조건을 알 수 없는 notes: {notes!r}")
    return matches[0]


def load_real(policy: str) -> dict[str, list[str]]:
    outcomes: dict[str, list[str]] = {row: [] for row in ROWS}
    base_file, hard_file = REAL_FILES[policy]
    with (REAL_DIR / base_file).open(encoding="utf-8-sig", newline="") as fh:
        outcomes["기본"] = [r["outcome"] for r in csv.DictReader(fh) if r["outcome"] != ABORTED]
    with (REAL_DIR / hard_file).open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["outcome"] != ABORTED:
                outcomes[real_condition(r["notes"])].append(r["outcome"])
    return outcomes


def cell(results: list[str], with_interval: bool = False) -> str:
    k, n = results.count("SUCCESS"), len(results)
    text = f"{k}/{n} ({100 * k / n:.0f} %"
    if with_interval:
        low, high = wilson_interval(k, n)
        text += f", 95 % {100 * low:.0f}~{100 * high:.0f} %"
    return text + ")"


def main() -> None:
    data = {(p, w): load(p) for p in REAL_FILES for w, load in (("시뮬", load_sim), ("실물", load_real))}
    keys = list(data)
    print("| 조건 | " + " | ".join(f"{p} {w}" for p, w in keys) + " |\n" + "|---" * (len(keys) + 1) + "|")
    for row in ROWS:
        print(f"| {row} | " + " | ".join(cell(data[k][row]) for k in keys) + " |")
    hard = {k: [o for row in ROWS if row != "기본" for o in data[k][row]] for k in keys}
    print("| 어려운 조건 합계 | " + " | ".join(cell(hard[k], True) for k in keys) + " |")
    print()
    for k in keys:
        print(k, "어려운 조건 실패 유형:", dict(Counter(o for o in hard[k] if o != "SUCCESS")))


if __name__ == "__main__":
    main()
