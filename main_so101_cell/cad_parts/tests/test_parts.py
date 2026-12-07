"""부품 형상이 M2PJ 규격과 판정 기준에 맞는지 확인한다 (하드웨어 불필요)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parts as P  # noqa: E402

# M2PJ config.py 판정 기준 (복사, 바뀌면 같이 고친다)
M2PJ_ROD_ASPECT_MIN = 2.5
M2PJ_WASHER_MIN_DIAMETER_MM = 27.5
M2PJ_BROKEN_SOLIDITY_MAX = 0.96
M2PJ_ROD_MAX_LENGTH_MM = 42.0
SIZE_TOL_MM = 0.05  # 다각형 근사 오차 허용


def _by_name(name: str) -> P.PartSpec:
    return next(s for s in P.PARTS if s.name == name)


def _xy_size(name: str) -> tuple[float, float]:
    x0, y0, x1, y1 = _by_name(name).profile().bounds()
    return x1 - x0, y1 - y0


def _solidity(name: str) -> float:
    section = _by_name(name).profile()
    return section.area() / section.hull().area()


@pytest.mark.parametrize("spec", P.PARTS, ids=lambda s: s.name)
def test_part_is_valid_solid(spec: P.PartSpec) -> None:
    solid = spec.build()
    assert not solid.is_empty()
    assert solid.volume() > 0
    x0, y0, z0, x1, y1, z1 = solid.bounding_box()
    assert z0 == pytest.approx(0.0, abs=1e-6)  # 출력판에 바로 놓임
    assert z1 == pytest.approx(spec.thickness_mm, abs=1e-6)
    assert (x0 + x1) / 2 == pytest.approx(0.0, abs=1e-6)  # XY 중심이 원점
    assert (y0 + y1) / 2 == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize(
    "name, size",
    [
        ("disc", (25.0, 25.0)),
        ("washer", (30.0, 30.0)),
        ("block", (20.0, 20.0)),
        ("rod", (40.0, 10.0)),
        ("rod_oversize", (50.0, 10.0)),
        ("l_bracket", (40.0, 28.0)),
        ("marker_d20", (20.0, 20.0)),
    ],
)
def test_outer_size_matches_spec(name: str, size: tuple[float, float]) -> None:
    w, h = _xy_size(name)
    assert w == pytest.approx(size[0], abs=SIZE_TOL_MM)
    assert h == pytest.approx(size[1], abs=SIZE_TOL_MM)


def test_normal_parts_classify_like_m2pj() -> None:
    rod_w, rod_h = _xy_size("rod")
    assert rod_w / rod_h > M2PJ_ROD_ASPECT_MIN
    assert _xy_size("washer")[0] > M2PJ_WASHER_MIN_DIAMETER_MM
    assert _xy_size("disc")[0] < M2PJ_WASHER_MIN_DIAMETER_MM


def test_washer_has_hole_and_no_hole_variant_does_not() -> None:
    washer = _by_name("washer").profile()
    no_hole = _by_name("washer_no_hole").profile()
    assert washer.area() < no_hole.area()
    assert washer.num_contour() == 2  # 바깥 + 구멍
    assert no_hole.num_contour() == 1


@pytest.mark.parametrize("name", ["disc", "block"])
def test_normal_parts_are_convex(name: str) -> None:
    assert _solidity(name) > 0.99


@pytest.mark.parametrize("name", ["disc_broken", "block_broken"])
def test_broken_parts_fail_m2pj_solidity(name: str) -> None:
    assert _solidity(name) < M2PJ_BROKEN_SOLIDITY_MAX


def test_rod_oversize_exceeds_m2pj_limit() -> None:
    assert _xy_size("rod_oversize")[0] > M2PJ_ROD_MAX_LENGTH_MM
    assert _xy_size("rod")[0] <= M2PJ_ROD_MAX_LENGTH_MM


def test_l_bracket_has_no_mirror_symmetry() -> None:
    """X축·Y축 거울상, 대각선(x↔y) 거울상과 겹치는 면적이 원래보다 작아야 비대칭이다."""
    section = P._center_xy(P.l_bracket())
    area = section.area()
    mirrors = [
        section.mirror((1.0, 0.0)),
        section.mirror((0.0, 1.0)),
        section.mirror((1.0, -1.0)),
    ]
    for mirrored in mirrors:
        overlap = (section ^ mirrored).area()
        assert overlap < area * 0.95
