"""so101_camera_align의 영상 판정 테스트 (카메라 불필요, OpenCV 필요).

루트 .venv에는 OpenCV가 없어 건너뛴다. conda `lerobot` 환경에서는
`python so101_camera_align.py selftest`가 같은 확인을 한다.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import so101_camera_align as align  # noqa: E402


def test_selftest_on_committed_reference() -> None:
    assert align.selftest(align.load_image(align.REF_MEDIAN)) == []


def test_is_aligned_thresholds() -> None:
    assert align.is_aligned(0.0, 0.0, 0.0, 0.0)
    assert align.is_aligned(2.0, 1.0, 1.0, 1.0)
    assert not align.is_aligned(2.1, 0.0, 0.0, 0.0)
    assert not align.is_aligned(0.0, 0.0, 2.0, 1.0)  # 이동 크기 2.2 px


def test_pick_reference_episode_prefers_mean_pose() -> None:
    from so101_preflight import DEMO_START_POSE, JOINTS

    mean = np.array([DEMO_START_POSE[n][0] for n in JOINTS])
    far = mean + 30.0
    assert align.pick_reference_episode({3: far, 7: mean + 0.5, 9: mean - 5.0}) == 7


def test_compose_view_keeps_shape_and_marks_edges() -> None:
    img = np.zeros((480, 640, 3), np.uint8)
    cv2.rectangle(img, (200, 250), (400, 400), (255, 255, 255), -1)
    edges = align.edge_map(img)
    for mode in ("edges", "blend", "diff"):
        view = align.compose_view(img, img, edges, mode, 0.5)
        assert view.shape == img.shape
        assert (view[edges > 0] == align.REF_EDGE_COLOR).all()


def test_adjust_hints_direction_matches_shift_sign() -> None:
    # 장면이 오른쪽(+dx)으로 밀려 보이면 카메라를 화면 오른쪽(내려놓을 곳)으로 돌려야 되돌아온다
    ref = align.load_image(align.REF_MEDIAN)
    dx, dy, resp = align.estimate_shift(align.edge_map(ref), align.edge_map(align.shift_image(ref, 8, -6)))
    assert resp >= align.SHIFT_MIN_STRENGTH
    assert align.adjust_hints(dx, dy) == [
        "turn laptop toward PLACE zone (black square)",
        "open lid a little (aim higher)",
    ]
    assert align.adjust_hints(1.0, -1.5) == []
