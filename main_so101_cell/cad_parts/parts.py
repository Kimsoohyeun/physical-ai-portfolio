"""시험 부품의 형상 정의 (단위: mm).

모든 부품은 2D 윤곽(CrossSection)을 두께만큼 위로 밀어 올린(extrude) 판 모양이다.
좌표계: 윤곽 중심(외접 사각형 중심)이 XY 원점, 바닥면이 z = 0 → 출력판에 바로 놓인다.
규격은 M2PJ(모듈 02 컨베이어 검사)와 같아서, 실물을 찍으면 M2PJ 판정 기준값을 그대로 쓸 수 있다.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import manifold3d as m3d

# ---- 공통 ----
THICKNESS_MM: float = 8.0  # 판 두께. 깊이 카메라(Astra S, 60 cm 거리)에서 바닥과 구분되고 그리퍼로 잡을 높이를 주려고 M2PJ(2D 규격)에 더했다
CIRCLE_SEGMENTS: int = 128  # 원을 다각형으로 근사할 때 변 수. 지름 30 mm에서 변 길이 약 0.7 mm → 출력 품질에 영향 없음

# ---- M2PJ 정상 규격 ----
DISC_DIAMETER_MM: float = 25.0
WASHER_DIAMETER_MM: float = 30.0
WASHER_HOLE_DIAMETER_MM: float = 12.0
BLOCK_SIDE_MM: float = 20.0
ROD_LENGTH_MM: float = 40.0
ROD_WIDTH_MM: float = 10.0  # 장단비 4 (M2PJ 분류 기준 > 2.5 → ROD)
MARKER_DIAMETER_MM: float = 20.0  # M2PJ px/mm 기준 마커
MARKER_THICKNESS_MM: float = 2.0  # 바닥에 붙여 쓰는 얇은 원판

# ---- 불량 규격 (M2PJ 판정 기준에 걸리도록) ----
NOTCH_DEPTH_MM: float = 6.0  # 깨진 홈 깊이. solidity(면적/볼록껍질 면적)가 0.96 아래로 떨어지게 한다
NOTCH_OPEN_MM: float = 8.0  # 깨진 홈 입구 폭
ROD_OVERSIZE_LENGTH_MM: float = 50.0  # M2PJ OVERSIZE 기준 > 42 mm

# ---- 비대칭 부품 (자세 추정 검증용) ----
LBRACKET_LONG_MM: float = 40.0  # 긴 팔 바깥 길이 (X)
LBRACKET_SHORT_MM: float = 28.0  # 짧은 팔 바깥 길이 (Y). 두 팔 길이를 다르게 해 대각선 대칭도 없앤다
LBRACKET_ARM_WIDTH_MM: float = 12.0
LBRACKET_HOLE_DIAMETER_MM: float = 6.0  # 긴 팔 끝에만 구멍 → 뒤집거나 돌리면 구분된다
LBRACKET_HOLE_FROM_END_MM: float = 7.0


@dataclass(frozen=True)
class PartSpec:
    """부품 하나의 이름·설명·2D 윤곽·두께."""

    name: str
    description: str
    profile: Callable[[], m3d.CrossSection]
    thickness_mm: float = THICKNESS_MM

    def build(self) -> m3d.Manifold:
        """윤곽을 원점 중심으로 옮긴 뒤 z = 0부터 두께만큼 밀어 올린다."""
        section = _center_xy(self.profile())
        return section.extrude(self.thickness_mm)


def _center_xy(section: m3d.CrossSection) -> m3d.CrossSection:
    """외접 사각형 중심을 원점으로 옮긴다."""
    x_min, y_min, x_max, y_max = section.bounds()
    return section.translate(((-(x_min + x_max) / 2.0), (-(y_min + y_max) / 2.0)))


def _circle(diameter_mm: float) -> m3d.CrossSection:
    return m3d.CrossSection.circle(diameter_mm / 2.0, CIRCLE_SEGMENTS)


def _rect(width_mm: float, height_mm: float) -> m3d.CrossSection:
    return m3d.CrossSection.square((width_mm, height_mm), center=True)


def _v_notch(edge_x_mm: float) -> m3d.CrossSection:
    """x = edge_x 인 오른쪽 가장자리에서 안쪽(-X)으로 파고드는 V자 홈. 꼭짓점이 바깥보다 1 mm 밖에서 시작해 가장자리를 확실히 자른다."""
    outside_mm = 1.0
    half_open = NOTCH_OPEN_MM / 2.0 * (NOTCH_DEPTH_MM + outside_mm) / NOTCH_DEPTH_MM
    contour = [
        (edge_x_mm + outside_mm, -half_open),
        (edge_x_mm + outside_mm, half_open),
        (edge_x_mm - NOTCH_DEPTH_MM, 0.0),
    ]
    return m3d.CrossSection([contour])


# ---- 2D 윤곽 ----
def disc() -> m3d.CrossSection:
    return _circle(DISC_DIAMETER_MM)


def disc_broken() -> m3d.CrossSection:
    return _circle(DISC_DIAMETER_MM) - _v_notch(DISC_DIAMETER_MM / 2.0)


def washer() -> m3d.CrossSection:
    return _circle(WASHER_DIAMETER_MM) - _circle(WASHER_HOLE_DIAMETER_MM)


def washer_no_hole() -> m3d.CrossSection:
    return _circle(WASHER_DIAMETER_MM)


def block() -> m3d.CrossSection:
    return _rect(BLOCK_SIDE_MM, BLOCK_SIDE_MM)


def block_broken() -> m3d.CrossSection:
    # 모서리를 잘라 내면 여전히 볼록(solidity≈1)이라 M2PJ가 못 잡는다 → 변 가운데에 오목한 홈을 낸다
    return _rect(BLOCK_SIDE_MM, BLOCK_SIDE_MM) - _v_notch(BLOCK_SIDE_MM / 2.0)


def rod() -> m3d.CrossSection:
    return _rect(ROD_LENGTH_MM, ROD_WIDTH_MM)


def rod_oversize() -> m3d.CrossSection:
    return _rect(ROD_OVERSIZE_LENGTH_MM, ROD_WIDTH_MM)


def l_bracket() -> m3d.CrossSection:
    """원점 모서리에서 +X로 긴 팔, +Y로 짧은 팔. 긴 팔 끝에 구멍 하나."""
    long_arm = m3d.CrossSection.square((LBRACKET_LONG_MM, LBRACKET_ARM_WIDTH_MM))
    short_arm = m3d.CrossSection.square((LBRACKET_ARM_WIDTH_MM, LBRACKET_SHORT_MM))
    hole = _circle(LBRACKET_HOLE_DIAMETER_MM).translate(
        (LBRACKET_LONG_MM - LBRACKET_HOLE_FROM_END_MM, LBRACKET_ARM_WIDTH_MM / 2.0)
    )
    return (long_arm + short_arm) - hole


def marker() -> m3d.CrossSection:
    return _circle(MARKER_DIAMETER_MM)


# ---- 부품 목록 (출력 권장 개수는 README) ----
PARTS: list[PartSpec] = [
    PartSpec("disc", "정상 DISC Ø25", disc),
    PartSpec("washer", "정상 WASHER Ø30, 구멍 Ø12", washer),
    PartSpec("block", "정상 BLOCK 20×20", block),
    PartSpec("rod", "정상 ROD 40×10", rod),
    PartSpec("disc_broken", "불량 DISC — 가장자리 V홈 (BROKEN)", disc_broken),
    PartSpec("block_broken", "불량 BLOCK — 변 가운데 V홈 (BROKEN)", block_broken),
    PartSpec("washer_no_hole", "불량 WASHER — 구멍 없음 (NO_HOLE)", washer_no_hole),
    PartSpec("rod_oversize", "불량 ROD — 길이 50 (OVERSIZE)", rod_oversize),
    PartSpec("l_bracket", "비대칭 L 브래킷 40×28, 긴 팔 끝 구멍 Ø6 (자세 추정용)", l_bracket),
    PartSpec("marker_d20", "M2PJ 기준 마커 Ø20 (얇은 원판, 다른 색으로 출력)", marker, MARKER_THICKNESS_MM),
]
