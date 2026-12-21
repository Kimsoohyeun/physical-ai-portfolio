"""정면 카메라 추정: 합성 카메라로 계산을 검사하고, 실물 기준 사진 추정값이 노트북 배치(CELL_LAYOUT)와 맞는지 본다."""

from __future__ import annotations

import numpy as np

from so101core import front_camera as fc

# CELL_LAYOUT: 노트북 앞 모서리 Y ≈ 487 mm, 오른쪽 옆면 X = 255 mm. 카메라는 화면 위 가장자리에 있으므로 그보다 안쪽·위
LAPTOP_FRONT_Y_M = 0.487
LAPTOP_RIGHT_X_M = 0.255


def look_rotation(eye: np.ndarray, target: np.ndarray) -> np.ndarray:
    """OpenCV 카메라 축(x 오른쪽, y 아래, z 앞) → 책상 축."""
    z = (target - eye) / np.linalg.norm(target - eye)
    x = np.cross(z, [0.0, 0.0, 1.0])
    x /= np.linalg.norm(x)
    return np.column_stack([x, np.cross(z, x), z])


def test_recovers_synthetic_camera():
    eye, focal = np.array([0.08, 0.62, 0.26]), 600.0
    cam = fc.FrontCamera(focal, look_rotation(eye, np.array([0.0, 0.15, 0.0])), eye, 0.0, 0.0)
    pts = np.column_stack([fc.TABLE_POINTS_MM * fc.MM, np.zeros(len(fc.TABLE_POINTS_MM))])
    got = fc.camera_for_focal(focal, image_pts=cam.project(pts), edge_px=fc.FRONT_EDGE_PX)
    assert np.linalg.norm(got.position_table_m - eye) < 1e-6
    assert got.point_rms_px < 1e-6


def test_reference_photo_estimate_is_plausible():
    cam = fc.estimate()
    x, y, z = cam.position_table_m
    assert cam.point_rms_px < 4.0 and cam.edge_rms_px < 4.0
    assert 45.0 < cam.hfov_deg < 75.0  # 노트북 웹캠 4:3 화면
    assert x < LAPTOP_RIGHT_X_M and LAPTOP_FRONT_Y_M < y < LAPTOP_FRONT_Y_M + 0.35 and 0.15 < z < 0.40
    # 카메라는 셀 쪽(책상 앞 가장자리, −Y)을 내려다본다
    forward = cam.r_table_from_cam[:, 2]
    assert forward[1] < 0 and forward[2] < 0
