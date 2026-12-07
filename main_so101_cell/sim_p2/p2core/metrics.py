"""성공률·신뢰구간·짝 비교 (06 문서 6절). scipy 없이 표준 라이브러리로 계산한다."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from p2core.records import EpisodeRecord

Z_95: float = 1.959963984540054  # 표준정규 97.5% 분위수 → 양측 95% 구간


def wilson_interval(successes: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """성공률의 Wilson 신뢰구간. 정규근사(p ± z·√(p(1-p)/n))와 달리 0%·100% 근처에서도 [0, 1] 밖으로 나가지 않는다."""
    if n <= 0 or not 0 <= successes <= n:
        raise ValueError(f"successes={successes}, n={n}")
    p = successes / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    # 0/n이면 하한, n/n이면 상한이 수식상 정확히 0·1이다. 부동소수 오차(1e-18 등)를 없애려고 직접 넣는다
    low = 0.0 if successes == 0 else max(0.0, center - half)
    high = 1.0 if successes == n else min(1.0, center + half)
    return low, high


@dataclass(frozen=True)
class McNemarResult:
    only_a: int  # A만 성공한 시드 수
    only_b: int  # B만 성공한 시드 수
    p_value: float  # 양측 정확 검정


def mcnemar_exact(a_success: Sequence[bool], b_success: Sequence[bool]) -> McNemarResult:
    """같은 시드에서 짝지은 두 방식 비교. 둘 다 성공/둘 다 실패한 시드는 차이에 대해 정보가 없어 빼고,
    결과가 갈린 시드만으로 '갈린 쪽이 반반'이라는 가설을 이항분포로 검정한다."""
    if len(a_success) != len(b_success):
        raise ValueError("두 결과의 길이가 다르다 — 같은 시드 목록으로 짝지어야 한다")
    only_a = sum(1 for a, b in zip(a_success, b_success) if a and not b)
    only_b = sum(1 for a, b in zip(a_success, b_success) if b and not a)
    n = only_a + only_b
    if n == 0:
        return McNemarResult(only_a, only_b, 1.0)
    k = min(only_a, only_b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return McNemarResult(only_a, only_b, min(1.0, 2 * tail))


def pair_by_seed(a: Sequence[EpisodeRecord], b: Sequence[EpisodeRecord]) -> tuple[list[bool], list[bool]]:
    """두 기록 묶음을 시드 순서로 맞춘 성공 여부 목록. 시드 집합이 다르면 오류 (다른 문제를 푼 결과는 짝지을 수 없다)."""
    a_map = _by_seed(a)
    b_map = _by_seed(b)
    if a_map.keys() != b_map.keys():
        missing = sorted(a_map.keys() ^ b_map.keys())[:5]
        raise ValueError(f"시드 집합이 다르다 (예: {missing})")
    seeds = sorted(a_map)
    return [a_map[s].success for s in seeds], [b_map[s].success for s in seeds]


def _by_seed(records: Sequence[EpisodeRecord]) -> dict[int, EpisodeRecord]:
    result: dict[int, EpisodeRecord] = {}
    for rec in records:
        if rec.seed in result:
            raise ValueError(f"시드 {rec.seed}가 두 번 있다")
        result[rec.seed] = rec
    return result


@dataclass(frozen=True)
class Summary:
    method: str
    condition: str
    n: int
    successes: int
    ci_low: float
    ci_high: float
    lifted: int
    failures: dict[str, int]
    mean_success_duration_s: float | None  # 성공한 에피소드만 평균, 성공 0이면 None

    @property
    def rate(self) -> float:
        return self.successes / self.n


def summarize(records: Sequence[EpisodeRecord]) -> list[Summary]:
    """(방식, 조건)별 요약. 입력 순서와 상관없이 이름순으로 돌려준다."""
    groups: dict[tuple[str, str], list[EpisodeRecord]] = {}
    for rec in records:
        groups.setdefault((rec.method, rec.condition), []).append(rec)

    summaries: list[Summary] = []
    for (method, condition), group in sorted(groups.items()):
        _by_seed(group)  # 같은 조건에 시드가 중복되면 오류
        wins = [r for r in group if r.success]
        lo, hi = wilson_interval(len(wins), len(group))
        failures = Counter(r.failure for r in group if r.failure is not None)
        mean_dur = sum(r.duration_s for r in wins) / len(wins) if wins else None
        summaries.append(
            Summary(method, condition, len(group), len(wins), lo, hi,
                    sum(r.lifted for r in group), dict(sorted(failures.items())), mean_dur)
        )
    return summaries


def to_markdown(summaries: Sequence[Summary]) -> str:
    """보고서·WORK_LOG에 붙일 표."""
    lines = [
        "| 방식 | 조건 | 성공 | 95% 구간 | 잡기(들림) | 실패 유형 | 평균 사이클(성공) |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        fails = ", ".join(f"{k} {v}" for k, v in s.failures.items()) or "-"
        dur = f"{s.mean_success_duration_s:.1f} s" if s.mean_success_duration_s is not None else "-"
        lines.append(
            f"| {s.method} | {s.condition} | {s.successes}/{s.n} | {s.ci_low:.0%}~{s.ci_high:.0%} "
            f"| {s.lifted}/{s.n} | {fails} | {dur} |"
        )
    return "\n".join(lines)
