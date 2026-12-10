"""so101_camera_align의 영상 판정 테스트 (카메라 불필요, OpenCV 필요).

루트 .venv에는 OpenCV가 없어 건너뛴다. conda `lerobot` 환경에서는
`python so101_camera_align.py selftest`가 test_selftest_on_committed_reference와 같은 확인을 한다.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import so101_camera_align as align  # noqa: E402


def load_ref() -> np.ndarray:
    return align.load_image(align.REF_MEDIAN)


def test_selftest_on_committed_reference() -> None:
    assert align.selftest(load_ref()) == []


def test_verdict_thresholds() -> None:
    pose = align.Pose(0.0, 0.0, 0.0, 1.0, 1.0)
    assert align.Analysis(2.0, 1.0, pose).verdict == "ALIGNED"
    assert align.Analysis(2.0, 1.0, None).verdict == "ALIGNED"  # 자세 추정이 없으면 윤곽선만으로
    assert align.Analysis(2.1, 0.0, pose).verdict == "CLOSE"
    assert align.Analysis(0.0, 0.0, align.Pose(0.0, 0.0, 1.5, 1.0, 1.0)).verdict == "CLOSE"
    assert align.Analysis(0.0, 0.0, align.Pose(0.0, 0.0, 0.0, 1.04, 1.0)).verdict == "NOT ALIGNED"
    assert align.Analysis(5.1, 0.0, None).verdict == "NOT ALIGNED"
    assert align.Analysis(20.0, 20.0, None).verdict == "NO SCENE"


def test_hint_directions() -> None:
    # 장면이 오른쪽(+dx)·위(-dy)로 밀려 보이고 크게 보인다 -> 내려놓을 곳 쪽으로, 뚜껑을 열고, 뒤로
    hints = align.adjust_hints(align.Pose(8.0, -6.0, 0.0, 1.02, 1.0))
    assert hints[0] == "turn laptop toward PLACE zone (black square)"
    assert hints[1] == "open lid a little (aim higher)"
    assert "move laptop BACK" in hints[2]
    assert align.adjust_hints(align.Pose(1.0, -1.5, 0.5, 1.01, 1.0)) == []


def test_empty_scene_gives_no_pose() -> None:
    ref_bgr = load_ref()
    a = align.analyze(align.Reference.from_image(ref_bgr), np.full_like(ref_bgr, 200))
    assert a.verdict == "NO SCENE"
    assert a.hints == []


def test_pick_reference_episode_prefers_mean_pose() -> None:
    from so101_preflight import DEMO_START_POSE, JOINTS

    mean = np.array([DEMO_START_POSE[n][0] for n in JOINTS])
    assert align.pick_reference_episode({3: mean + 30.0, 7: mean + 0.5, 9: mean - 5.0}) == 7


def test_compose_view_keeps_shape_and_marks_edges() -> None:
    img = np.zeros((480, 640, 3), np.uint8)
    cv2.rectangle(img, (200, 250), (400, 400), (255, 255, 255), -1)
    edges = align.edge_map(img)
    for mode in ("edges", "blend", "diff"):
        view = align.compose_view(img, img, edges, mode, 0.5)
        assert view.shape == img.shape
        assert (view[edges > 0] == align.REF_EDGE_COLOR).all()
