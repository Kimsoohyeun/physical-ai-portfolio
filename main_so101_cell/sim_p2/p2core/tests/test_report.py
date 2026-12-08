"""p2core.report 단위 테스트."""

from __future__ import annotations

from pathlib import Path

from p2core.records import EpisodeRecord, write_jsonl
from p2core.report import build_report, load_results_dir


def _make_rec(method: str, condition: str, seed: int, success: bool, failure: str | None = None) -> EpisodeRecord:
    return EpisodeRecord(
        method=method,
        condition=condition,
        seed=seed,
        success=success,
        failure=None if success else (failure or "GRASP_MISS"),
        lifted=success,
        duration_s=6.5 if success else 30.0,
    )


def test_load_results_dir_skips_repro_files(tmp_path: Path) -> None:
    write_jsonl(tmp_path / "rule_oracle_base.jsonl", [_make_rec("rule_oracle", "base", 1000000, True)])
    # repro 파일은 같은 시드가 2번 들어있어도 기본 로드 시 건너뛰어야 한다
    write_jsonl(
        tmp_path / "rule_oracle_base_repro.jsonl",
        [
            _make_rec("rule_oracle", "base", 1000000, True),
            _make_rec("rule_oracle", "base", 1000000, True),
        ],
    )
    recs = load_results_dir(tmp_path)
    assert len(recs) == 1
    assert recs[0].method == "rule_oracle"


def test_build_report_includes_matrix_and_mcnemar(tmp_path: Path) -> None:
    seeds = list(range(1000000, 1000010))
    rule_recs = [_make_rec("rule_oracle", "base", s, True) for s in seeds]
    # ACT는 앞 3개 성공, 뒤 7개 실패 (rule_oracle 대비 McNemar p < 0.05)
    act_recs = [_make_rec("act", "base", s, i < 3, "SLIP") for i, s in enumerate(seeds)]
    write_jsonl(tmp_path / "rule_oracle_base.jsonl", rule_recs)
    write_jsonl(tmp_path / "act_base.jsonl", act_recs)

    md = build_report(tmp_path)
    assert "## 1. 조건별 성공률 비교" in md
    assert "| rule_oracle | 10/10" in md
    assert "| act | 3/10" in md
    assert "SLIP 7" in md
    assert "-70.0%p" in md
    assert "유의 (p < 0.05)" in md
