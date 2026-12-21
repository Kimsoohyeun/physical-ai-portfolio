"""so101_eval_summary 테스트 (루트 .venv, 하드웨어·LeRobot 불필요)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import so101_eval_summary as ev  # noqa: E402

HEADER = "episode_index,outcome,lifted,notes\n"


def write_sheet(tmp_path: Path, name: str, body: str, bom: bool = True) -> Path:
    path = tmp_path / name
    path.write_text(HEADER + body, encoding="utf-8-sig" if bom else "utf-8", newline="")
    return path


def test_committed_2026_12_21_sheet() -> None:
    """12-21 평가 결과표(첫 시도 중단 1 + 성공 14)가 그대로 읽힌다."""
    sheet = ev.read_sheet(Path(__file__).resolve().parents[2] / "eval" / "2026-12-21_act80k.csv")
    assert sheet.method == "act80k"
    assert len(sheet.records) == 14 and sheet.aborted == [0] and sheet.blank == []


def test_outcomes_lifted_and_exclusions(tmp_path: Path) -> None:
    path = write_sheet(tmp_path, "2026-12-10_act80k.csv",
                       "0,SUCCESS,,\n1,grasp_miss,,\n2,TIMEOUT,y,\"쥔 채, 끝\"\n3,ABORTED,,팔 멈춤\n4,,,\n",
                       bom=False)
    sheet = ev.read_sheet(path)
    assert [(r.seed, r.success, r.failure, r.lifted) for r in sheet.records] == [
        (0, True, None, True), (1, False, "GRASP_MISS", False), (2, False, "TIMEOUT", True)]
    assert sheet.aborted == [3] and sheet.blank == [4]
    assert all(math.isnan(r.duration_s) for r in sheet.records)


@pytest.mark.parametrize("body, message", [
    ("0,SUCCES,,\n", "모르는 outcome"),
    ("0,PUSHED_AWAY,y,\n", "어긋난다"),
    ("0,SLIP,maybe,\n", "y/n"),
    ("0,SUCCESS,,\n0,SLIP,,\n", "두 번"),
])
def test_bad_rows_are_rejected(tmp_path: Path, body: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ev.read_sheet(write_sheet(tmp_path, "x.csv", body))


def test_durations_are_attached(tmp_path: Path) -> None:
    sheet = ev.read_sheet(write_sheet(tmp_path, "x.csv", "0,SUCCESS,,\n1,SLIP,,\n"), {0: 14.5, 1: 40.0})
    assert [r.duration_s for r in sheet.records] == [14.5, 40.0]


def test_fisher_exact_known_values() -> None:
    # 손계산: 3/3 vs 0/3 -> 1/C(6,3) * 2 = 0.1
    assert ev.fisher_exact_two_sided(3, 3, 0, 3) == pytest.approx(0.1)
    assert ev.fisher_exact_two_sided(15, 30, 15, 30) == pytest.approx(1.0)
    # 25/30 vs 15/30: 분수로 정확히 계산한 값과 비교 (관측 확률 이하인 표의 확률 합 = 양측 p)
    from fractions import Fraction

    def prob(k: int) -> Fraction:
        return Fraction(math.comb(30, k) * math.comb(30, 40 - k), math.comb(60, 40))

    exact = sum(prob(k) for k in range(10, 31) if prob(k) <= prob(25))
    assert ev.fisher_exact_two_sided(25, 30, 15, 30) == pytest.approx(float(exact), rel=1e-9)
    assert float(exact) == pytest.approx(0.012699, abs=1e-6)
    with pytest.raises(ValueError):
        ev.fisher_exact_two_sided(4, 3, 0, 3)


def test_report_has_table_exclusions_and_comparison(tmp_path: Path) -> None:
    a = ev.read_sheet(write_sheet(tmp_path, "2026-12-10_real29.csv", "0,SUCCESS,,\n1,SLIP,,\n2,ABORTED,,\n"))
    b = ev.read_sheet(write_sheet(tmp_path, "2026-12-11_real29_sim200.csv", "0,SUCCESS,,\n1,SUCCESS,,\n"))
    text = ev.report_markdown([a, b])
    assert "| real29 | real | 1/2 |" in text
    assert "| real29_sim200 | real | 2/2 |" in text
    assert "SLIP 1" in text and "nan" not in text
    assert "중단 1개 [2]" in text
    assert "| real29 vs real29_sim200 | 1/2 | 2/2 |" in text


def test_main_writes_jsonl_readable_by_p2core(tmp_path: Path) -> None:
    from p2core.records import read_jsonl

    sheet = write_sheet(tmp_path, "2026-12-10_act80k.csv", "0,SUCCESS,,\n1,PLACE_MISS,,\n")
    out = tmp_path / "real.jsonl"
    assert ev.main([str(sheet), "--jsonl", str(out)]) == 0
    back = read_jsonl(out)
    assert [(r.method, r.condition, r.seed, r.failure) for r in back] == [
        ("act80k", "real", 0, None), ("act80k", "real", 1, "PLACE_MISS")]
