"""p2core.occlusion_report 단위 테스트."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from p2core.occlusion_report import blind_time_s, build_report, point_biserial, tertile_rows
from p2core.records import EpisodeRecord, write_jsonl


def test_blind_time_counts_from_last_visible_frame():
    # 0.1~0.3 s 보임, 0.4 s부터 가림, 닫기 1.0 s → 마지막 보임 0.3 s → 0.7 s
    tl = [1.0, 1.0, 0.8, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]
    assert blind_time_s(tl, 1.0) == pytest.approx(0.7)


def test_blind_time_ignores_frames_after_close():
    tl = [0.0, 0.0, 0.0, 1.0]  # 닫기(0.2 s) 뒤에 보인 건 무시
    assert blind_time_s(tl, 0.2) == pytest.approx(0.2)


def test_blind_time_rejects_negative_close():
    with pytest.raises(ValueError):
        blind_time_s([1.0], -0.1)


def test_point_biserial_sign_and_degenerate():
    assert point_biserial([0, 1, 2, 3], [False, False, True, True]) > 0.8
    assert point_biserial([3, 2, 1, 0], [False, False, True, True]) < -0.8
    assert math.isnan(point_biserial([1, 1, 1], [True, False, True]))


def test_tertile_rows_split_sorted():
    rows = tertile_rows([5, 1, 3, 2, 6, 4], [True, False, False, True, True, True])
    assert [(lo, hi, n) for lo, hi, _k, n in rows] == [(1, 2, 2), (3, 4, 2), (5, 6, 2)]
    assert [k for _lo, _hi, k, _n in rows] == [1, 1, 2]


def test_build_report_matches_by_seed(tmp_path: Path):
    probe = tmp_path / "probe.jsonl"
    rows = []
    for i in range(6):
        blind = i >= 3  # 뒤 3개는 일찍 가려짐
        tl = [1.0] * (2 if blind else 9) + [0.0] * 20
        rows.append({"seed": 1_000_000 + i, "y_m": -0.01 * i, "close_t_s": 1.0, "timeline_10hz": tl,
                     "visible_window_mean": 0.0 if blind else 0.5})
    probe.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    act = tmp_path / "act.jsonl"
    recs = [EpisodeRecord(method="act", condition="base", seed=1_000_000 + i, success=i < 3,
                          failure=None if i < 3 else "GRASP_MISS", lifted=i < 3, duration_s=6.0)
            for i in range(6)]
    write_jsonl(act, recs)
    text = build_report(probe, act)
    assert "6개 시드" in text
    assert "블라인드 시간 [s] | -1.00" in text
