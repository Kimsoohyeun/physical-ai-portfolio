"""실물 평가 결과표(`real_so101/eval/*.csv`) 집계 — 시뮬과 같은 `p2core` 형식·지표로 낸다.

결과표 열: episode_index, outcome, lifted, notes (ROLLOUT.md 판정 기준)
- outcome: SUCCESS | GRASP_MISS | PUSHED_AWAY | SLIP | PLACE_MISS | TIMEOUT | ABORTED, 빈칸 = 아직 안 적음
- lifted: y | n | 빈칸. 빈칸이면 outcome에서 정한다(p2core 판정 순서상 SUCCESS·SLIP·PLACE_MISS·TIMEOUT은 들었고,
  GRASP_MISS·PUSHED_AWAY는 못 들었다). 적은 값이 outcome과 어긋나면 오류.
- ABORTED와 빈칸은 성공률 계산에서 빼고 개수만 따로 보인다.

사용 (루트 .venv로 충분):
  python so101_eval_summary.py ../eval/2026-12-21_act80k.csv [다른 결과표 ...]
  python so101_eval_summary.py A.csv B.csv --jsonl ../eval/real.jsonl   # p2core report.py로 시뮬과 같이 볼 때
  # 사이클 시간(성공 에피소드 길이)은 lerobot 환경에서 평가 데이터셋을 줄 때만:
  python so101_eval_summary.py A.csv --dataset-root C:/Users/Admin/lerobot_datasets/eval_so101_bar_v1_act80k
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sim_p2"))
from p2core.judge import FailureType  # noqa: E402
from p2core.metrics import summarize, to_markdown  # noqa: E402
from p2core.records import EpisodeRecord, write_jsonl  # noqa: E402

REAL_CONDITION: str = "real"
SUCCESS, ABORTED = "SUCCESS", "ABORTED"
NOT_LIFTED: frozenset[str] = frozenset({FailureType.GRASP_MISS.value, FailureType.PUSHED_AWAY.value})
USED_FAILURES: frozenset[str] = frozenset(f.value for f in FailureType) - {FailureType.WRONG_OBJECT.value}
REQUIRED_COLUMNS: tuple[str, ...] = ("episode_index", "outcome", "lifted", "notes")
DATASET_FPS: float = 30.0


@dataclass(frozen=True)
class SheetResult:
    method: str
    records: list[EpisodeRecord]  # 판정이 적힌 시도 (ABORTED 제외)
    aborted: list[int]  # episode_index
    blank: list[int]  # 아직 안 적은 episode_index


def method_name(csv_path: Path) -> str:
    """`2026-12-10_act80k.csv` -> `act80k` (날짜 앞부분을 뗀다). 날짜가 없으면 파일 이름 그대로."""
    stem = csv_path.stem
    head, _, rest = stem.partition("_")
    return rest if rest and head[:4].isdigit() else stem


def parse_lifted(text: str, outcome: str, row_no: int) -> bool:
    expected = outcome not in NOT_LIFTED
    value = text.strip().lower()
    if not value:
        return expected
    if value not in ("y", "n"):
        raise ValueError(f"{row_no}행: lifted는 y/n/빈칸이어야 한다 (받은 값 {text!r})")
    lifted = value == "y"
    if lifted != expected:
        raise ValueError(f"{row_no}행: outcome {outcome}인데 lifted={value} — 판정 기준과 어긋난다")
    return lifted


def read_sheet(csv_path: Path, durations_s: dict[int, float] | None = None, method: str | None = None) -> SheetResult:
    """결과표 하나를 EpisodeRecord 목록으로. 엑셀 저장(utf-8-sig)과 일반 utf-8 모두 읽는다."""
    method = method or method_name(csv_path)
    records: list[EpisodeRecord] = []
    aborted: list[int] = []
    blank: list[int] = []
    seen: set[int] = set()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = set(REQUIRED_COLUMNS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{csv_path}: 열이 없다 {sorted(missing)}")
        for row_no, row in enumerate(reader, start=2):  # 1행은 머리글
            episode = int(row["episode_index"])
            if episode in seen:
                raise ValueError(f"{csv_path}:{row_no} episode_index {episode}가 두 번 있다")
            seen.add(episode)
            outcome = row["outcome"].strip().upper()
            if not outcome:
                blank.append(episode)
                continue
            if outcome == ABORTED:
                aborted.append(episode)
                continue
            if outcome != SUCCESS and outcome not in USED_FAILURES:
                raise ValueError(f"{csv_path}:{row_no} 모르는 outcome {outcome!r}")
            records.append(
                EpisodeRecord(
                    method=method,
                    condition=REAL_CONDITION,
                    seed=episode,  # 실물은 시드 대신 시도 번호
                    success=outcome == SUCCESS,
                    failure=None if outcome == SUCCESS else outcome,
                    lifted=parse_lifted(row["lifted"], outcome, row_no),
                    duration_s=(durations_s or {}).get(episode, math.nan),
                    policy_ckpt=method,
                )
            )
    return SheetResult(method, records, aborted, blank)


def episode_durations_s(dataset_root: Path) -> dict[int, float]:
    """평가 데이터셋의 에피소드 길이(s). `→`는 성공일 때만 누르므로 성공 에피소드 길이 = 사이클 시간."""
    import pandas as pd  # lerobot 환경에만 있다

    frames = pd.concat(
        pd.read_parquet(p, columns=["episode_index"]) for p in sorted((dataset_root / "data").rglob("*.parquet"))
    )
    counts = frames.groupby("episode_index").size()
    return {int(ep): float(n) / DATASET_FPS for ep, n in counts.items()}


def fisher_exact_two_sided(a_success: int, a_n: int, b_success: int, b_n: int) -> float:
    """독립된 두 묶음의 성공률 차이 검정(양측 정확 검정). 실물은 시도끼리 짝이 없어 McNemar 대신 쓴다."""
    if not (0 <= a_success <= a_n and 0 <= b_success <= b_n) or a_n + b_n == 0:
        raise ValueError(f"잘못된 입력 {a_success}/{a_n}, {b_success}/{b_n}")
    total_success = a_success + b_success
    n = a_n + b_n

    def prob(k: int) -> float:  # 초기하분포: A 쪽 성공이 k일 확률
        return math.comb(a_n, k) * math.comb(b_n, total_success - k) / math.comb(n, total_success)

    observed = prob(a_success)
    lo, hi = max(0, total_success - b_n), min(a_n, total_success)
    # 관측보다 같거나 덜 그럴듯한 표를 모두 더한다 (부동소수 비교 여유 1e-9)
    return min(1.0, sum(p for k in range(lo, hi + 1) if (p := prob(k)) <= observed * (1 + 1e-9)))


def report_markdown(sheets: Sequence[SheetResult]) -> str:
    records = [r for s in sheets for r in s.records]
    lines: list[str] = []
    if records:
        # 데이터셋을 안 주면 사이클 시간이 NaN이라 평균도 NaN -> "-"로 보인다
        lines.append(to_markdown(summarize(records)).replace("nan s", "-"))
    for s in sheets:
        extra = []
        if s.aborted:
            extra.append(f"중단 {len(s.aborted)}개 {s.aborted}")
        if s.blank:
            extra.append(f"미기록 {len(s.blank)}개")
        if extra:
            lines.append(f"- {s.method}: " + ", ".join(extra) + " (성공률에서 뺌)")
    if len(sheets) >= 2:
        lines.append("")
        lines.append("| 비교 | 성공 A | 성공 B | Fisher 정확 검정 p (양측) |")
        lines.append("|---|---|---|---|")
        for i, a in enumerate(sheets):
            for b in sheets[i + 1:]:
                a_ok, b_ok = sum(r.success for r in a.records), sum(r.success for r in b.records)
                a_n, b_n = len(a.records), len(b.records)
                if a_n and b_n:
                    p = fisher_exact_two_sided(a_ok, a_n, b_ok, b_n)
                    lines.append(f"| {a.method} vs {b.method} | {a_ok}/{a_n} | {b_ok}/{b_n} | {p:.3f} |")
    return "\n".join(lines) if lines else "적힌 결과가 없다."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path, nargs="+", help="실물 평가 결과표")
    parser.add_argument("--dataset-root", type=Path, action="append", default=[],
                        help="결과표 순서대로 평가 데이터셋 폴더 (사이클 시간, lerobot 환경 필요)")
    parser.add_argument("--jsonl", type=Path, help="p2core EpisodeRecord jsonl로도 저장")
    args = parser.parse_args(argv)
    if args.dataset_root and len(args.dataset_root) != len(args.csv):
        parser.error("--dataset-root는 결과표마다 하나씩, 같은 순서로 준다")

    roots = args.dataset_root or [None] * len(args.csv)
    sheets = [read_sheet(path, episode_durations_s(root) if root else None) for path, root in zip(args.csv, roots)]
    print(report_markdown(sheets))
    if args.jsonl:
        write_jsonl(args.jsonl, [r for s in sheets for r in s.records])
        print(f"\njsonl 저장: {args.jsonl}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
