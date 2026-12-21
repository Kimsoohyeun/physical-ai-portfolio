"""SO-101 노트북(고정) 카메라 맞추기 - 녹화 때 첫 화면(기준)과 지금 화면을 겹쳐 본다. 모터와 무관하다.

정책은 녹화 때의 카메라 구도로만 학습했다. 셀을 다시 세우면서 노트북 위치나 화면 각도가 바뀌면 같은
장면도 다르게 보인다. 그래서 이 도구는 기준 화면의 윤곽선(Canny, 자홍색)을 지금 화면 위에 그리고, 두 가지를 잰다.

1. 윤곽선 어긋남 (매 프레임): 기준 윤곽선에서 가장 가까운 지금 윤곽선까지 거리의 중앙값, 좌우·위아래 따로(px).
2. 자세 추정 (뒤에서 따로 계산): ECC 정합으로 기준 -> 지금 화면의 이동·회전·배율을 구한다. 노트북을 어느 쪽으로
   고칠지 안내하는 데 쓴다. 추정한 변환을 기준에 적용해 봐서 윤곽선 어긋남이 실제로 줄 때만 믿는다.

기준 화면은 시연 29개(에피소드 6 제외)의 첫 프레임을 픽셀마다 중앙값으로 합친 것이다. 매번 달라지는
배경(사람·의자), 팔, 케이블은 흐려지고 책상·테이프·막대처럼 그대로인 것만 선명하게 남는다. 두 측정 모두
책상 면(기준 화면 METRIC_TOP_ROW 행 아래)만 쓴다.

사용 (conda `lerobot` 환경의 Python, LeRobot이 카메라를 쓰고 있지 않을 때):
  python so101_camera_align.py live       # 겹쳐 보기 창 (q 또는 Esc로 종료)
  python so101_camera_align.py ref        # 데이터셋에서 기준 화면을 다시 만든다
  python so101_camera_align.py selftest   # 기준 화면을 알려진 만큼 움직여 판정·안내를 확인

창 조작: e 윤곽선 / b 반투명 겹침 / d 차이 / r 기준 바꾸기(중앙값 ↔ 에피소드 한 장)
         [ ] 겹침 비율 / s 지금 화면 저장 / q·Esc 종료
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

FRONT_INDEX: int = 0  # 노트북 내장 카메라 (녹화 명령의 front)
WIDTH, HEIGHT, FPS = 640, 480, 30  # 녹화 때와 같게

REF_DIR: Path = Path(__file__).resolve().parents[1] / "camera_reference"
REF_MEDIAN: Path = REF_DIR / "front_ref_median_so101_bar_v1.png"
REF_EPISODE_GLOB: str = "front_ref_ep*_so101_bar_v1.png"
DATASET_ROOT: Path = Path.home() / "lerobot_datasets" / "so101_bar_v1"
# s 키로 저장한 지금 화면은 저장소 밖에 둔다 (뒤쪽 배경에 사람이 찍힐 수 있다)
SNAPSHOT_DIR: Path = Path.home() / "lerobot_runs" / "camera_align"
EXCLUDED_EPISODES: frozenset[int] = frozenset({6})  # 학습에서 뺀 에피소드 (LOG-016)

CANNY_LOW, CANNY_HIGH = 50, 150
BLUR_KSIZE: int = 5  # Canny 전 가우시안 블러 (센서 잡음 윤곽선 줄이기)
# 기준 화면에서 책상 가장자리(베이스를 문 쪽)가 약 183~190행이다. 그 위는 배경이라 녹화 때마다 달랐다.
# 책상 가장자리 선과 베이스 아랫부분은 넣고 배경은 빼도록 175행부터 잰다.
METRIC_TOP_ROW: int = 175
EDGE_DIST_CLIP_PX: float = 20.0  # 이보다 먼 점은 "짝 없음"으로 보고 20으로 자른다
GOOD_EDGE_DIST_PX: float = 2.0  # ALIGNED
FAIR_EDGE_DIST_PX: float = 5.0  # CLOSE (손으로 더 못 맞추면 받아들일 만함)

# ECC 정합: 1/4, 1/2 크기 두 단계 (전체 크기는 느리고 정확도 차이가 작았다)
ECC_LEVELS: tuple[int, ...] = (4, 2)
ECC_MAX_ITERS: tuple[int, ...] = (60, 30)
ECC_EPS: float = 1e-4
ECC_BLUR_SIGMA: float = 2.0
ECC_MIN_CC: float = 0.6  # 녹화 화면 87장(첫·중간·끝 프레임)의 최소 0.72. 셀이 없는 화면은 수렴 실패
POSE_CENTER: tuple[float, float] = (320.0, 330.0)  # 이동을 재는 점 (책상 면 가운데쯤)
# 녹화 화면끼리(카메라 그대로)도 팔·케이블 때문에 회전 최대 0.76°, 배율 최대 0.75 % 흔들렸다(첫 프레임 29장).
# 그보다 큰 값만 '틀어짐'으로 본다.
ROT_GOOD_DEG, ROT_FAIR_DEG = 1.0, 2.0
SCALE_GOOD, SCALE_FAIR = 0.015, 0.03
# 추정을 믿는 조건: 기준을 추정만큼 움직이면 윤곽선 어긋남이 이 값 이하이고, 움직이기 전보다 커지지 않는다
POSE_VERIFY_MAX_PX: float = FAIR_EDGE_DIST_PX
WINDOW: str = "so101 front camera align"

BGR = tuple[int, int, int]
REF_EDGE_COLOR: BGR = (255, 0, 255)  # 자홍: 기준 윤곽선
GREEN, YELLOW, RED, WHITE, GREY = (0, 220, 0), (0, 220, 220), (0, 0, 255), (255, 255, 255), (200, 200, 200)

Split = tuple[np.ndarray, np.ndarray]  # (세로 윤곽선, 가로 윤곽선), 각 (H, W) uint8


# ---------------------------------------------------------------- 윤곽선 어긋남 (카메라 없이 테스트 가능)


def edge_map(img_bgr: np.ndarray) -> np.ndarray:
    """(H, W, 3) BGR uint8 -> (H, W) uint8 윤곽선 마스크 (0 또는 255)."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (BLUR_KSIZE, BLUR_KSIZE), 0)
    return cv2.Canny(gray, CANNY_LOW, CANNY_HIGH)


def metric_mask(edges: np.ndarray, top_row: int = METRIC_TOP_ROW) -> np.ndarray:
    """거리 계산에 쓸 기준 윤곽선만 남긴다 (책상 면 = top_row 행부터 아래)."""
    out = edges.copy()
    out[:top_row] = 0
    return out


def split_orientation(img_bgr: np.ndarray, edges: np.ndarray) -> Split:
    """윤곽선을 (세로로 뻗은 것, 가로로 뻗은 것)으로 나눈다.

    가로 선은 좌우로 밀려도 자기 위에 겹쳐서 좌우 어긋남을 못 잡는다(책상 면은 가로 선이 대부분이다).
    그래서 좌우 어긋남은 세로 선으로, 위아래 어긋남은 가로 선으로 따로 잰다.
    """
    gray = cv2.GaussianBlur(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY), (BLUR_KSIZE, BLUR_KSIZE), 0)
    gx = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
    gy = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
    on = edges > 0
    vertical = np.where(on & (gx >= gy), 255, 0).astype(np.uint8)
    horizontal = np.where(on & (gx < gy), 255, 0).astype(np.uint8)
    return vertical, horizontal


def edge_distance_px(ref_edges: np.ndarray, live_edges: np.ndarray) -> float:
    """기준 윤곽선 점마다 가장 가까운 지금 윤곽선까지 거리(px)의 중앙값. 작을수록 잘 맞는다."""
    if not ref_edges.any() or not live_edges.any():
        return EDGE_DIST_CLIP_PX
    dist = cv2.distanceTransform((live_edges == 0).astype(np.uint8), cv2.DIST_L2, 3)
    d = np.minimum(dist[ref_edges > 0], EDGE_DIST_CLIP_PX)
    return float(np.median(d))


def alignment_error_px(ref_split: Split, live_split: Split) -> tuple[float, float]:
    """(좌우 어긋남, 위아래 어긋남) px. 기준 윤곽선은 metric_mask를 거친 것을 넘긴다."""
    ref_v, ref_h = ref_split
    live_v, live_h = live_split
    return edge_distance_px(ref_v, live_v), edge_distance_px(ref_h, live_h)


@dataclass(frozen=True)
class Reference:
    """기준 화면과 미리 계산한 윤곽선·ECC 입력."""

    bgr: np.ndarray  # (H, W, 3) BGR uint8
    edges: np.ndarray  # (H, W) 윤곽선 전체 (겹쳐 그리기)
    split: Split  # 책상 면의 (세로, 가로) 윤곽선 (어긋남 계산)
    pyramid: tuple[tuple[np.ndarray, np.ndarray], ...]  # ECC_LEVELS마다 (흐린 회색 float32, 책상 면 마스크)

    @classmethod
    def from_image(cls, bgr: np.ndarray, with_pyramid: bool = True) -> Reference:
        edges = edge_map(bgr)
        vertical, horizontal = split_orientation(bgr, edges)
        pyramid: tuple[tuple[np.ndarray, np.ndarray], ...] = ()
        if with_pyramid:
            mask = np.zeros(bgr.shape[:2], np.uint8)
            mask[METRIC_TOP_ROW:] = 255
            pyramid = tuple(
                (ecc_level(bgr, f), cv2.resize(mask, level_size(bgr, f), interpolation=cv2.INTER_NEAREST))
                for f in ECC_LEVELS
            )
        return cls(bgr, edges, (metric_mask(vertical), metric_mask(horizontal)), pyramid)


# ---------------------------------------------------------------- 자세 추정 (ECC)


def level_size(img: np.ndarray, factor: int) -> tuple[int, int]:
    return img.shape[1] // factor, img.shape[0] // factor


def ecc_level(bgr: np.ndarray, factor: int) -> np.ndarray:
    """ECC 입력: 1/factor 크기 회색 float32를 흐리게 (조금 멀리 어긋나도 수렴하게)."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    small = cv2.resize(gray, level_size(bgr, factor), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(small, (0, 0), ECC_BLUR_SIGMA)


@dataclass(frozen=True)
class Pose:
    """기준 -> 지금 화면 닮음 변환. 장면이 기준보다 오른쪽·아래로 보이면 dx·dy가 +."""

    dx: float  # POSE_CENTER가 움직인 양 px
    dy: float
    rot_deg: float  # 장면 회전, 반시계 + (cv2.getRotationMatrix2D와 같은 방향)
    scale: float  # 장면 배율 (1보다 크면 크게 보인다 = 카메라가 가깝다)
    cc: float  # ECC 상관 계수

    def matrix(self) -> np.ndarray:
        """(2, 3) 기준 좌표 -> 지금 좌표."""
        m = cv2.getRotationMatrix2D(POSE_CENTER, self.rot_deg, self.scale)
        m[:, 2] += (self.dx, self.dy)
        return m


def estimate_pose(ref: Reference, live_bgr: np.ndarray) -> Pose | None:
    """책상 면끼리 ECC(아핀)로 맞추고 가장 가까운 닮음 변환(이동·회전·배율)으로 바꾼다. 수렴 못 하면 None."""
    warp = np.eye(2, 3, dtype=np.float32)
    cc = 0.0
    for (ref_img, mask), factor, iters in zip(ref.pyramid, ECC_LEVELS, ECC_MAX_ITERS):
        warp[:, 2] /= factor
        criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, iters, ECC_EPS)
        try:
            cc, warp = cv2.findTransformECC(ref_img, ecc_level(live_bgr, factor), warp, cv2.MOTION_AFFINE,
                                            criteria, mask, 1)
        except cv2.error:  # 수렴 실패 = 비슷한 장면이 아니다 (판정에서 '추정 없음'으로 다룬다)
            return None
        warp[:, 2] *= factor
    a = warp[:, :2].astype(np.float64)
    c = np.array(POSE_CENTER)
    dx, dy = a @ c + warp[:, 2] - c
    p, q = (a[0, 0] + a[1, 1]) / 2, (a[1, 0] - a[0, 1]) / 2  # 비틀림을 뺀 회전·배율
    return Pose(float(dx), float(dy), float(-np.degrees(np.arctan2(q, p))), float(np.hypot(p, q)), float(cc))


def pose_explains(ref: Reference, live_split: Split, err_before: float, pose: Pose) -> bool:
    """추정 변환을 기준에 적용했을 때 윤곽선 어긋남이 POSE_VERIFY_MAX_PX 이하이고 전보다 커지지 않으면 믿는다."""
    if pose.cc < ECC_MIN_CC:
        return False
    moved_bgr = cv2.warpAffine(ref.bgr, pose.matrix(), (ref.bgr.shape[1], ref.bgr.shape[0]),
                               borderMode=cv2.BORDER_REPLICATE)
    after = max(alignment_error_px(Reference.from_image(moved_bgr, with_pyramid=False).split, live_split))
    return after <= POSE_VERIFY_MAX_PX and after <= max(err_before, GOOD_EDGE_DIST_PX)


# ---------------------------------------------------------------- 판정과 안내


@dataclass(frozen=True)
class Analysis:
    """지금 화면 한 장의 판정."""

    ex: float  # 좌우 윤곽선 어긋남 px
    ey: float  # 위아래 윤곽선 어긋남 px
    pose: Pose | None  # 검증을 통과한 자세 추정만 (아니면 None)

    @property
    def no_scene(self) -> bool:
        """윤곽선이 거의 하나도 짝을 못 찾는다 = 셀이 안 보인다."""
        return min(self.ex, self.ey) >= EDGE_DIST_CLIP_PX - 0.5

    def within(self, edge_px: float, rot_deg: float, scale_tol: float) -> bool:
        if max(self.ex, self.ey) > edge_px:
            return False
        if self.pose is None:
            return True
        p = self.pose
        return float(np.hypot(p.dx, p.dy)) <= edge_px and abs(p.rot_deg) <= rot_deg and abs(p.scale - 1) <= scale_tol

    @property
    def verdict(self) -> str:
        if self.no_scene:
            return "NO SCENE"
        if self.within(GOOD_EDGE_DIST_PX, ROT_GOOD_DEG, SCALE_GOOD):
            return "ALIGNED"
        if self.within(FAIR_EDGE_DIST_PX, ROT_FAIR_DEG, SCALE_FAIR):
            return "CLOSE"
        return "NOT ALIGNED"

    @property
    def hints(self) -> list[str]:
        return adjust_hints(self.pose) if self.pose is not None else []


def adjust_hints(pose: Pose) -> list[str]:
    """자세 추정 -> 노트북을 어떻게 고칠지 (창에 쓰므로 영문).

    카메라는 노트북 쪽에서 책상 앞쪽을 본다. 화면 오른쪽에 내려놓을 곳(검은 사각형), 왼쪽 위에 베이스가 보인다.
    - dx > 0 (장면이 기준보다 오른쪽): 카메라가 베이스 쪽으로 돌았거나 옮겨졌다 -> 내려놓을 곳 쪽으로 돌린다.
    - dy > 0 (장면이 기준보다 아래): 카메라가 위를 본다 -> 화면(뚜껑)을 조금 닫는다.
    - scale > 1 (장면이 크게 보인다): 카메라가 가깝다 -> 노트북을 뒤로 뺀다.
    - 회전: 노트북이 기울어 놓였다 -> 평평하게 놓는다 (방향은 자홍 선을 보며).
    """
    hints: list[str] = []
    if pose.dx > GOOD_EDGE_DIST_PX:
        hints.append("turn laptop toward PLACE zone (black square)")
    elif pose.dx < -GOOD_EDGE_DIST_PX:
        hints.append("turn laptop toward ROBOT base")
    if pose.dy > GOOD_EDGE_DIST_PX:
        hints.append("close lid a little (aim lower)")
    elif pose.dy < -GOOD_EDGE_DIST_PX:
        hints.append("open lid a little (aim higher)")
    if pose.scale > 1 + SCALE_GOOD:
        hints.append(f"scene {100 * (pose.scale - 1):.1f}% too big: move laptop BACK (away from robot)")
    elif pose.scale < 1 - SCALE_GOOD:
        hints.append(f"scene {100 * (1 - pose.scale):.1f}% too small: move laptop CLOSER to robot")
    if abs(pose.rot_deg) > ROT_GOOD_DEG:
        side = "counter-clockwise" if pose.rot_deg > 0 else "clockwise"
        hints.append(f"image rotated {abs(pose.rot_deg):.1f} deg {side}: make laptop sit level")
    return hints


def edge_error(ref: Reference, live_bgr: np.ndarray) -> tuple[float, float, Split]:
    """매 프레임 하는 가벼운 계산: (좌우 어긋남, 위아래 어긋남, 지금 화면 윤곽선)."""
    live_split = split_orientation(live_bgr, edge_map(live_bgr))
    ex, ey = alignment_error_px(ref.split, live_split)
    return ex, ey, live_split


def verified_pose(ref: Reference, live_bgr: np.ndarray) -> Pose | None:
    """무거운 계산: 자세를 추정하고 검증을 통과하면 돌려준다."""
    ex, ey, live_split = edge_error(ref, live_bgr)
    pose = estimate_pose(ref, live_bgr)
    if pose is None or not pose_explains(ref, live_split, max(ex, ey), pose):
        return None
    return pose


def analyze(ref: Reference, live_bgr: np.ndarray) -> Analysis:
    """(H, W, 3) BGR 지금 화면을 기준과 비교한다 (selftest용, 한 번에 다 계산)."""
    ex, ey, _ = edge_error(ref, live_bgr)
    return Analysis(ex, ey, verified_pose(ref, live_bgr))


def warp_about(img: np.ndarray, rot_deg: float, scale: float, tx: float, ty: float,
               center: tuple[float, float] = POSE_CENTER) -> np.ndarray:
    """center를 중심으로 rot_deg(반시계 +) 회전·scale 배 한 뒤 (tx, ty) 옮긴 영상. center는 (tx, ty)만큼 움직인다."""
    m = cv2.getRotationMatrix2D(center, rot_deg, scale)
    m[:, 2] += (tx, ty)
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REPLICATE)


# (회전°, 배율, 이동 x, 이동 y) - 순수 이동, 그리고 노트북을 다시 놓을 때 생길 만한 기울기·거리 차이
SELFTEST_CASES: tuple[tuple[float, float, int, int], ...] = (
    (0, 1, 10, 0), (0, 1, 0, 20), (0, 1, -15, 12), (0, 1, 20, -20), (0, 1, 5, 0), (0, 1, 0, -5),
    (0, 1, 3, 0), (0, 1, 25, 0), (0, 1, 0, 30), (0, 1, -20, -25), (0, 1, 40, 0),
    # 회전·배율은 안내 문턱(1°, 1.5 %) 바로 위·아래를 피해서 고른다 (문턱 위 사례는 추정 오차로 안내가 갈린다)
    (0.5, 1, 8, -6), (0.3, 1.01, 12, 0), (0, 0.99, -6, 10), (0.8, 1, 0, 0), (1.2, 1, 0, 0), (2.0, 1, 6, 0),
    (0, 0.97, 0, 0), (0, 1.03, 0, 8), (1.5, 0.98, -10, 12), (3.0, 1, 0, 0), (-1.5, 1.02, -25, 20),
)


def selftest(ref_bgr: np.ndarray, tol_px: float = 1.5, tol_deg: float = 0.2, tol_scale: float = 0.005) -> list[str]:
    """기준 화면을 알려진 만큼 움직여 판정·안내가 맞는지 본다. 문제 목록을 돌려준다.

    확인하는 것
    (1) 같은 화면이면 ALIGNED, 어긋남 0, 안내 없음
    (2) 모든 경우에 자세 추정이 검증을 통과하고 이동 tol_px, 회전 tol_deg, 배율 tol_scale 안으로 맞힌다
    (3) 안내는 실제로 움직인 방향과 맞다 (참값으로 만든 안내와 같다)
    (4) 5 px 이상 이동, 1° 넘는 회전, 2 % 이상 배율이면 ALIGNED가 아니다
    """
    problems: list[str] = []
    ref = Reference.from_image(ref_bgr)
    same = analyze(ref, ref_bgr)
    print(f"  같은 화면 -> {same.verdict}, 어긋남 ({same.ex:.1f}, {same.ey:.1f}), 안내 {same.hints}")
    if same.verdict != "ALIGNED" or (same.ex, same.ey) != (0.0, 0.0) or same.hints:
        problems.append("같은 화면인데 ALIGNED가 아니거나 안내가 나왔다")
    rng = np.random.default_rng(0)
    for rot, scale, tx, ty in SELFTEST_CASES:
        warped = warp_about(ref_bgr, rot, scale, tx, ty).astype(np.int16)
        noisy = np.clip(warped + rng.normal(0, 4, warped.shape), 0, 255).astype(np.uint8)  # 카메라 잡음 흉내
        a = analyze(ref, noisy)
        case = f"회전 {rot:+.1f}° 배율 {scale:.2f} 이동 ({tx:+d}, {ty:+d})"
        if a.pose is None:
            print(f"  {case} -> {a.verdict}, 자세 추정 없음, 어긋남 ({a.ex:.1f}, {a.ey:.1f})")
            problems.append(f"{case}: 자세 추정이 없거나 검증을 통과하지 못했다")
            continue
        p = a.pose
        print(
            f"  {case} -> {a.verdict}, 추정 ({p.dx:+6.1f}, {p.dy:+6.1f}) 회전 {p.rot_deg:+.2f}° 배율 {p.scale:.3f}, "
            f"어긋남 ({a.ex:.1f}, {a.ey:.1f}), 안내 {len(a.hints)}개"
        )
        if abs(p.dx - tx) > tol_px or abs(p.dy - ty) > tol_px or abs(p.rot_deg - rot) > tol_deg or \
                abs(p.scale - scale) > tol_scale:
            problems.append(f"{case}: 추정이 틀렸다")
        expected = adjust_hints(Pose(tx, ty, rot, scale, 1.0))
        if a.hints != expected:
            problems.append(f"{case}: 안내 {a.hints}, 기대 {expected}")
        far = np.hypot(tx, ty) >= 5 or abs(rot) > ROT_GOOD_DEG or abs(scale - 1) >= 0.02
        if far and a.verdict == "ALIGNED":
            problems.append(f"{case}: ALIGNED로 판정했다")
    return problems


# ---------------------------------------------------------------- 그리기


def compose_view(
    live_bgr: np.ndarray,
    ref_bgr: np.ndarray,
    ref_edges: np.ndarray,
    mode: str,
    alpha: float,
) -> np.ndarray:
    """화면에 보여 줄 영상. mode: 'edges' | 'blend' | 'diff'."""
    if mode == "blend":
        view = cv2.addWeighted(live_bgr, 1.0 - alpha, ref_bgr, alpha, 0.0)
    elif mode == "diff":
        view = cv2.convertScaleAbs(cv2.absdiff(live_bgr, ref_bgr), alpha=2.0)
    else:
        view = live_bgr.copy()
    view[ref_edges > 0] = REF_EDGE_COLOR
    cv2.line(view, (0, METRIC_TOP_ROW), (view.shape[1] - 1, METRIC_TOP_ROW), (128, 128, 128), 1)
    return view


def draw_hud(view: np.ndarray, lines: list[tuple[str, BGR]]) -> None:
    """왼쪽 위에 글자를 쓴다 (OpenCV 기본 글꼴은 영문만 된다)."""
    for i, (text, color) in enumerate(lines):
        y = 18 + 18 * i
        cv2.putText(view, text, (6, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(view, text, (6, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)


VERDICT_COLOR: dict[str, BGR] = {"ALIGNED": GREEN, "CLOSE": YELLOW, "NOT ALIGNED": RED, "NO SCENE": RED}


def hud_lines(a: Analysis, pose_age_s: float) -> list[tuple[str, BGR]]:
    lines = [(f"{a.verdict}  edge misalign x {a.ex:.1f}  y {a.ey:.1f} px", VERDICT_COLOR[a.verdict])]
    if a.no_scene:
        lines.append(("-> cell not visible: set up the cell by CELL_LAYOUT.md first", YELLOW))
    elif a.pose is not None:
        p = a.pose
        lines.append((f"pose dx {p.dx:+.1f} dy {p.dy:+.1f} px  rot {p.rot_deg:+.2f} deg  scale {p.scale:.3f}"
                      f"  ({pose_age_s:.1f}s ago)", WHITE))
        lines += [(f"-> {h}", YELLOW) for h in a.hints]
    elif a.verdict != "ALIGNED":
        lines.append(("pose: no reliable estimate -> match the magenta lines by eye", GREY))
    return lines


# ---------------------------------------------------------------- 기준 화면 만들기


def pick_reference_episode(first_states: dict[int, np.ndarray]) -> int:
    """첫 자세가 시연 평균 자세에 가장 가까운 에피소드 (관절마다 시연 범위 폭으로 나눠 비교)."""
    from so101_preflight import DEMO_START_POSE, JOINTS

    mean = np.array([DEMO_START_POSE[n][0] for n in JOINTS])
    span = np.array([max(DEMO_START_POSE[n][2] - DEMO_START_POSE[n][1], 1.0) for n in JOINTS])
    scores = {ep: float(np.sum(((s - mean) / span) ** 2)) for ep, s in first_states.items()}
    return min(scores, key=scores.get)


def make_reference(dataset_root: Path) -> tuple[Path, Path]:
    """시연 첫 프레임들로 중앙값 기준 화면과 에피소드 한 장 기준 화면을 만든다."""
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    ds = LeRobotDataset("local/so101_bar_v1", root=dataset_root)
    episode_index = np.asarray(ds.hf_dataset["episode_index"])
    frame_index = np.asarray(ds.hf_dataset["frame_index"])
    first_rows = {int(e): int(i) for i, (e, f) in enumerate(zip(episode_index, frame_index)) if f == 0}
    first_rows = {e: i for e, i in sorted(first_rows.items()) if e not in EXCLUDED_EPISODES}

    frames: dict[int, np.ndarray] = {}
    states: dict[int, np.ndarray] = {}
    for ep, row in first_rows.items():
        item = ds[row]
        rgb = item["observation.images.front"].permute(1, 2, 0).numpy()  # (H, W, 3) RGB float 0~1
        frames[ep] = (rgb[..., ::-1] * 255.0).round().astype(np.uint8)
        states[ep] = item["observation.state"].numpy()

    median = np.median(np.stack(list(frames.values())), axis=0).astype(np.uint8)
    best = pick_reference_episode(states)
    REF_DIR.mkdir(parents=True, exist_ok=True)
    for old in REF_DIR.glob(REF_EPISODE_GLOB):
        old.unlink()
    episode_path = REF_DIR / REF_EPISODE_GLOB.replace("*", f"{best:02d}")
    cv2.imwrite(str(REF_MEDIAN), median)
    cv2.imwrite(str(episode_path), frames[best])
    print(f"첫 프레임 {len(frames)}개 (에피소드 {sorted(frames)})")
    print(f"중앙값 기준: {REF_MEDIAN}\n에피소드 기준 (첫 자세가 평균에 가장 가까움): {episode_path}")
    return REF_MEDIAN, episode_path


def load_image(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"기준 화면을 읽지 못했다: {path} (먼저 `ref`를 실행)")
    return img


# ---------------------------------------------------------------- 실시간 겹쳐 보기


class PoseWorker:
    """자세 추정(수십~수백 ms)을 뒤에서 돌려 창이 끊기지 않게 한다. 가장 최근 프레임만 계산한다."""

    def __init__(self, ref: Reference) -> None:
        self._ref = ref
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._frame: np.ndarray | None = None
        self._result: tuple[Pose | None, float] = (None, 0.0)  # (검증된 자세, 계산한 시각)
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def submit(self, frame: np.ndarray) -> None:
        with self._lock:
            self._frame = frame
        self._wake.set()

    def latest(self) -> tuple[Pose | None, float]:
        with self._lock:
            return self._result

    def stop(self) -> None:
        self._running = False
        self._wake.set()
        self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        while self._running:
            self._wake.wait(timeout=0.5)
            self._wake.clear()
            with self._lock:
                frame, self._frame = self._frame, None
            if frame is None:
                continue
            pose = verified_pose(self._ref, frame)
            with self._lock:
                self._result = (pose, time.monotonic())


class LiveAligner:
    """카메라 한 프레임을 받아 판정하고 보여 줄 영상을 만든다. 창(tkinter)과 분리해 둔다."""

    def __init__(self, ref_path: Path | None = None) -> None:
        paths = sorted(REF_DIR.glob(REF_EPISODE_GLOB))
        self.refs = [load_image(REF_MEDIAN)] + [load_image(p) for p in paths]
        self.ref_names = ["median"] + [p.stem for p in paths]
        if ref_path is not None:  # 다른 날 세운 셀(예: 평가한 날)의 화면을 판정 기준으로 쓴다
            self.refs.insert(0, load_image(ref_path))
            self.ref_names.insert(0, ref_path.stem)
        self.ref_i = 0
        self.ref = Reference.from_image(self.refs[0])  # 판정은 늘 중앙값 기준 (흔들리는 것이 적다)
        self.worker = PoseWorker(self.ref)
        self.mode, self.alpha = "edges", 0.5
        self.last = Analysis(EDGE_DIST_CLIP_PX, EDGE_DIST_CLIP_PX, None)
        self.n = 0

    def status(self) -> str:
        a = self.last
        text = f"{a.verdict}, 윤곽선 어긋남 좌우 {a.ex:.1f} 위아래 {a.ey:.1f} px"
        if a.pose is not None:
            p = a.pose
            text += f", 자세 이동 ({p.dx:+.1f}, {p.dy:+.1f}) px 회전 {p.rot_deg:+.2f}° 배율 {p.scale:.3f}"
        return text

    def process(self, live: np.ndarray) -> np.ndarray:
        """(480, 640, 3) BGR 지금 화면 -> 판정 글자를 얹은 BGR 영상."""
        if live.shape != self.refs[0].shape:
            raise RuntimeError(f"카메라 영상 크기 {live.shape}가 기준 {self.refs[0].shape}와 다르다")
        self.n += 1
        self.worker.submit(live)
        ex, ey, _ = edge_error(self.ref, live)
        pose, stamp = self.worker.latest()
        self.last = Analysis(ex, ey, pose)
        view = compose_view(live, self.refs[self.ref_i], self.ref.edges, self.mode, self.alpha)
        lines = hud_lines(self.last, time.monotonic() - stamp)
        lines += [
            (f"mode {self.mode}  ref {self.ref_names[self.ref_i]}  alpha {self.alpha:.1f}", WHITE),
            ("e edges  b blend  d diff  r ref  [ ] alpha  s save  q quit", GREY),
        ]
        draw_hud(view, lines)
        return view

    def on_key(self, key: str) -> None:
        if key in ("e", "b", "d"):
            self.mode = {"e": "edges", "b": "blend", "d": "diff"}[key]
        elif key == "r":
            self.ref_i = (self.ref_i + 1) % len(self.refs)
        elif key == "[":
            self.alpha = max(0.0, self.alpha - 0.1)
        elif key == "]":
            self.alpha = min(1.0, self.alpha + 0.1)


def run_live(index: int, max_frames: int = 0, ref_path: Path | None = None) -> int:
    """겹쳐 보기 창을 띄운다. max_frames > 0이면 그만큼 보고 끝낸다(점검용).

    conda `lerobot` 환경의 OpenCV는 headless(창 없음)라 창은 tkinter로 띄운다.
    """
    import tkinter as tk

    from lerobot.cameras.configs import ColorMode
    from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig
    from PIL import Image, ImageTk

    aligner = LiveAligner(ref_path)
    # LeRobot과 같은 방식으로 연다 (녹화 때와 같은 백엔드·해상도 -> 같은 화각)
    cam = OpenCVCamera(
        OpenCVCameraConfig(index_or_path=index, width=WIDTH, height=HEIGHT, fps=FPS, color_mode=ColorMode.BGR)
    )
    root = tk.Tk()
    root.title(WINDOW)
    label = tk.Label(root)
    label.pack()
    last: dict[str, np.ndarray] = {}

    def on_key(event: tk.Event) -> None:
        if event.keysym in ("q", "Escape"):
            root.quit()
        elif event.char == "s" and "live" in last:
            SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
            out = SNAPSHOT_DIR / f"front_live_{time.strftime('%Y%m%d_%H%M%S')}.png"
            cv2.imwrite(str(out), last["live"])
            print(f"저장: {out} ({aligner.status()})")
        else:
            aligner.on_key(event.char)

    def tick() -> None:
        live = cam.read()  # (480, 640, 3) BGR uint8
        last["live"] = live
        view = aligner.process(live)
        photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(view, cv2.COLOR_BGR2RGB)))
        label.configure(image=photo)
        label.image = photo  # tkinter가 이미지를 지우지 않게 참조를 잡아 둔다
        if max_frames and aligner.n >= max_frames:
            root.quit()
            return
        root.after(1, tick)

    root.bind("<Key>", on_key)
    root.protocol("WM_DELETE_WINDOW", root.quit)
    try:
        cam.connect()
        root.after(0, tick)
        root.mainloop()
        print(f"마지막 판정: {aligner.status()}")
    finally:
        aligner.worker.stop()
        if cam.is_connected:
            cam.disconnect()  # 카메라는 한 프로그램만 쓸 수 있으니 꼭 놓아 준다
        root.destroy()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    live = sub.add_parser("live", help="겹쳐 보기 창")
    live.add_argument("--index", type=int, default=FRONT_INDEX)
    live.add_argument("--max-frames", type=int, default=0, help="0이면 q·Esc를 누를 때까지")
    live.add_argument("--ref", type=Path, default=None,
                      help="판정 기준 화면 (기본: 12-09 시연 중앙값). 예: camera_reference/front_ref_median_2026-12-21_eval.png")
    ref = sub.add_parser("ref", help="데이터셋에서 기준 화면 만들기")
    ref.add_argument("--dataset-root", type=Path, default=DATASET_ROOT)
    sub.add_parser("selftest", help="판정·안내 확인")
    args = parser.parse_args(argv)

    if args.cmd == "ref":
        make_reference(args.dataset_root)
        return 0
    if args.cmd == "selftest":
        problems = selftest(load_image(REF_MEDIAN))
        for p in problems:
            print(f"  [NG] {p}")
        print("[OK] 통과" if not problems else "[NG] 실패")
        return 1 if problems else 0
    return run_live(args.index, args.max_frames, args.ref)


if __name__ == "__main__":
    sys.exit(main())
