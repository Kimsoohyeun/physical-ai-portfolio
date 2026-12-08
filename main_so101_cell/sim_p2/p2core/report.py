"""P2 평가 결과(`results/p2/*.jsonl`) 자동 집계·4조건 비교표·McNemar 짝 비교 리포트.

순수 Python 모듈(Isaac·LeRobot 불필요). CLI 실행 예:
    python main_so101_cell/sim_p2/p2core/report.py --results-dir results/p2
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from p2core.episode import Condition  # noqa: E402
from p2core.metrics import Summary, mcnemar_exact, pair_by_seed, summarize, to_markdown  # noqa: E402
from p2core.records import EpisodeRecord, read_jsonl  # noqa: E402

CONDITION_ORDER: tuple[str, ...] = (
    Condition.BASE.value,
    Condition.LIGHTING.value,
    Condition.DISTRACTORS.value,
    Condition.UNSEEN_PLACEMENT.value,
)


def load_results_dir(results_dir: Path, exclude_repro: bool = True) -> list[EpisodeRecord]:
    """결과 폴더의 jsonl을 모두 읽는다. 기본값은 재현성(`*_repro.jsonl`, 시드 중복) 파일을 제외한다."""
    if not results_dir.exists():
        raise FileNotFoundError(f"결과 폴더를 찾지 못했다: {results_dir}")
    records: list[EpisodeRecord] = []
    for path in sorted(results_dir.glob("*.jsonl")):
        if exclude_repro and path.stem.endswith("_repro"):
            continue
        records.extend(read_jsonl(path))
    return records


def condition_matrix_markdown(summaries: Sequence[Summary]) -> str:
    """방식 × 4조건 성공률(95% Wilson 구간) 매트릭스 표."""
    by_key = {(s.method, s.condition): s for s in summaries}
    methods = sorted({s.method for s in summaries})
    header = "| 방식 | " + " | ".join(CONDITION_ORDER) + " |"
    sep = "|---|" + "|".join(["---"] * len(CONDITION_ORDER)) + "|"
    lines = [header, sep]
    for m in methods:
        cells = []
        for cond in CONDITION_ORDER:
            s = by_key.get((m, cond))
            if s is None:
                cells.append("-")
            else:
                cells.append(f"{s.successes}/{s.n} ({s.ci_low:.0%}~{s.ci_high:.0%})")
        lines.append(f"| {m} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def paired_comparisons_markdown(records: Sequence[EpisodeRecord], baseline: str = "rule_oracle") -> str:
    """같은 조건·같은 시드에서 기준 방식(baseline)과 다른 방식들의 McNemar 정확 검정 표."""
    groups: dict[tuple[str, str], list[EpisodeRecord]] = {}
    for rec in records:
        groups.setdefault((rec.method, rec.condition), []).append(rec)

    lines = [
        "| 조건 | 기준(A) | 비교(B) | 성공률 차(B−A) | A만 성공 | B만 성공 | McNemar p | 판정(α=0.05) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    rows_added = 0
    for cond in CONDITION_ORDER:
        base_recs = groups.get((baseline, cond))
        if not base_recs:
            continue
        other_methods = sorted(m for (m, c) in groups if c == cond and m != baseline)
        for other in other_methods:
            other_recs = groups[(other, cond)]
            a_ok, b_ok = pair_by_seed(base_recs, other_recs)
            res = mcnemar_exact(a_ok, b_ok)
            diff_pp = (sum(b_ok) / len(b_ok) - sum(a_ok) / len(a_ok)) * 100.0
            verdict = "유의 (p < 0.05)" if res.p_value < 0.05 else "유의 차이 없음"
            lines.append(
                f"| {cond} | {baseline} ({sum(a_ok)}/{len(a_ok)}) | {other} ({sum(b_ok)}/{len(b_ok)}) "
                f"| {diff_pp:+.1f}%p | {res.only_a} | {res.only_b} | {res.p_value:.4g} | {verdict} |"
            )
            rows_added += 1

    if rows_added == 0:
        return "_비교할 다른 방식의 결과 파일이 아직 없다._"
    return "\n".join(lines)


def build_report(results_dir: Path, baseline: str = "rule_oracle") -> str:
    """전체 리포트 Markdown 문자열을 만든다."""
    records = load_results_dir(results_dir, exclude_repro=True)
    if not records:
        return f"결과 파일이 비어 있다: `{results_dir}`"
    summaries = summarize(records)
    sections = [
        "# P2 평가 결과 리포트",
        "",
        "## 1. 조건별 성공률 비교 (95% Wilson 신뢰구간)",
        condition_matrix_markdown(summaries),
        "",
        "## 2. 상세 요약 (잡기율 · 실패 유형 · 평균 사이클 타임)",
        to_markdown(summaries),
        "",
        f"## 3. 같은 시드 짝 비교 (McNemar 정확 검정, 기준: `{baseline}`)",
        paired_comparisons_markdown(records, baseline=baseline),
    ]
    return "\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="P2 평가 jsonl 결과 비교 리포트 생성")
    parser.add_argument("--results-dir", type=Path, default=Path("results/p2"))
    parser.add_argument("--baseline", type=str, default="rule_oracle")
    parser.add_argument("--out", type=Path, default=None, help="지정하면 Markdown 파일로 저장")
    args = parser.parse_args()

    md = build_report(args.results_dir, baseline=args.baseline)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
        print(f"저장 완료: {args.out}")
    else:
        print(md)


if __name__ == "__main__":
    main()
