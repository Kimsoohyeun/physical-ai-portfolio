"""기록 jsonl 왕복, Wilson 구간, McNemar 짝 비교, 요약 표를 확인한다."""

from __future__ import annotations

from pathlib import Path

import pytest

from p2core import metrics as M
from p2core.records import EpisodeRecord, read_jsonl, write_jsonl


def rec(seed: int, success: bool, method: str = "act", condition: str = "base",
        failure: str | None = None, duration: float = 10.0) -> EpisodeRecord:
    if not success and failure is None:
        failure = "SLIP"
    return EpisodeRecord(method, condition, seed, success, failure, lifted=success or failure == "SLIP",
                         duration_s=duration)


# ---- records ----
def test_jsonl_round_trip(tmp_path: Path) -> None:
    records = [rec(1_000_000, True), rec(1_000_001, False, failure="GRASP_MISS")]
    path = tmp_path / "act_base.jsonl"
    write_jsonl(path, records)
    assert read_jsonl(path) == records


def test_record_rejects_inconsistent_success() -> None:
    with pytest.raises(ValueError):
        EpisodeRecord("act", "base", 1, True, "SLIP", True, 1.0)
    with pytest.raises(ValueError):
        EpisodeRecord("act", "base", 1, False, None, True, 1.0)
    with pytest.raises(ValueError):
        EpisodeRecord("act", "base", 1, False, "EXPLODED", True, 1.0)


def test_read_rejects_unknown_key(tmp_path: Path) -> None:
    path = tmp_path / "bad.jsonl"
    path.write_text('{"method": "act", "condition": "base", "seed": 1, "success": true, "failure": null, '
                    '"lifted": true, "duration_s": 1.0, "typo_field": 3}\n', encoding="utf-8")
    with pytest.raises(ValueError):
        read_jsonl(path)


# ---- Wilson ----
def test_wilson_80_of_100_matches_design_doc() -> None:
    lo, hi = M.wilson_interval(80, 100)
    assert lo == pytest.approx(0.711, abs=0.001)  # 06 문서 6절의 "약 71~87%"
    assert hi == pytest.approx(0.867, abs=0.001)


@pytest.mark.parametrize("k", [0, 100])
def test_wilson_stays_inside_0_1_at_extremes(k: int) -> None:
    lo, hi = M.wilson_interval(k, 100)
    assert 0.0 <= lo <= k / 100 <= hi <= 1.0


def test_wilson_rejects_bad_input() -> None:
    with pytest.raises(ValueError):
        M.wilson_interval(5, 0)
    with pytest.raises(ValueError):
        M.wilson_interval(11, 10)


# ---- McNemar ----
def test_mcnemar_ignores_agreeing_seeds() -> None:
    a = [True] * 50 + [False] * 50
    res = M.mcnemar_exact(a, a)
    assert (res.only_a, res.only_b, res.p_value) == (0, 0, 1.0)


def test_mcnemar_known_value() -> None:
    # 갈린 시드 10개가 모두 A 쪽 → p = 2 × (1/2)^10
    a = [True] * 10 + [True] * 40
    b = [False] * 10 + [True] * 40
    res = M.mcnemar_exact(a, b)
    assert (res.only_a, res.only_b) == (10, 0)
    assert res.p_value == pytest.approx(2 / 1024)


def test_mcnemar_balanced_split_is_not_significant() -> None:
    a = [True] * 5 + [False] * 5
    b = [False] * 5 + [True] * 5
    assert M.mcnemar_exact(a, b).p_value == pytest.approx(1.0)


def test_pair_by_seed_aligns_order_and_checks_sets() -> None:
    a = [rec(3, True), rec(1, False)]
    b = [rec(1, True, method="rule"), rec(3, True, method="rule")]
    assert M.pair_by_seed(a, b) == ([False, True], [True, True])
    with pytest.raises(ValueError):
        M.pair_by_seed(a, [rec(1, True)])


# ---- 요약 ----
def test_summarize_counts_and_table() -> None:
    records = (
        [rec(1_000_000 + i, True, duration=10.0 + i) for i in range(3)]
        + [rec(1_000_003, False, failure="GRASP_MISS"), rec(1_000_004, False, failure="SLIP")]
        + [rec(1_000_000, True, method="rule_oracle")]
    )
    summaries = M.summarize(records)
    assert [(s.method, s.condition) for s in summaries] == [("act", "base"), ("rule_oracle", "base")]
    act = summaries[0]
    assert (act.n, act.successes, act.lifted) == (5, 3, 4)
    assert act.failures == {"GRASP_MISS": 1, "SLIP": 1}
    assert act.mean_success_duration_s == pytest.approx(11.0)
    table = M.to_markdown(summaries)
    assert "| act | base | 3/5 |" in table


def test_summarize_rejects_duplicate_seed() -> None:
    with pytest.raises(ValueError):
        M.summarize([rec(1, True), rec(1, False)])
