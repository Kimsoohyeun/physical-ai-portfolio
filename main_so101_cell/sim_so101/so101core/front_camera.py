"""노트북 정면 카메라의 자세·초점거리를 기준 사진(`front_ref_ep25_so101_bar_v1.png`)에서 추정한다. numpy만 쓴다.

시뮬 시연을 실물 시연과 섞어 학습하려면 시뮬 정면 카메라가 실물 노트북 카메라와 같은 곳에서 같은 화각으로 봐야 한다.
실물 카메라는 재지 않았으므로 사진에 보이는 테이프 모서리(책상 좌표를 CELL_LAYOUT으로 앎)로 거꾸로 구한다.

- 점: 놓는 곳 안쪽 모서리 4개 + 시작 구역 안쪽 모서리 2개(나머지 2개는 화면 밖). 모두 책상 면 z = 0.
  픽셀은 사진을 3배 확대한 격자에서 읽었다(±1~2 px).
- 평면 위 점만으로는 초점거리와 거리가 서로 바뀔 수 있다(가까이서 넓게 = 멀리서 좁게). 그래서 책상 앞 가장자리 선(Y = 0,
  밝은 책상 → 어두운 바닥 경계, 열마다 찾음)을 함께 맞춘다. 이 선은 점들보다 멀리 있어 원근 차이가 크다.
- 렌즈 왜곡은 넣지 않았다(가정). 주점은 화면 가운데로 둔다.

좌표: 책상 좌표(cell.py) m, 카메라는 OpenCV 관례(x 오른쪽, y 아래, z 앞).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from so101core import cell as c

IMAGE_WH_PX = (640, 480)
MM = 1e-3

# (책상 X, 책상 Y) mm ↔ (u, v) px.  안쪽 직사각형 = 바깥 − 테이프 19 mm
TABLE_POINTS_MM = np.array([
    [-19, 100], [-128, 100], [-19, 237], [-128, 237],  # 놓는 곳 안쪽: 먼(앞 가장자리 쪽) 두 개, 가까운 두 개
    [69, 271], [69, 323],  # 시작 구역 안쪽, X = 69 쪽 (먼, 가까운)
], dtype=float)
IMAGE_POINTS_PX = np.array([
    [410.0, 223.3], [535.0, 222.7], [441.7, 307.3], [590.0, 304.3],
    [325.0, 339.0], [330.0, 391.7],
])
# 책상 앞 가장자리(Y = 0)가 보이는 픽셀 (u, v). u = 500은 얼룩이라 뺐다
FRONT_EDGE_PX = np.array([[300, 189], [350, 187], [400, 185], [450, 183], [550, 180], [600, 178], [630, 177]], dtype=float)
FOCAL_SWEEP_PX = np.arange(400.0, 1001.0, 5.0)


@dataclass(frozen=True)
class FrontCamera:
    focal_px: float
    r_table_from_cam: np.ndarray  # (3, 3) OpenCV 카메라 축 → 책상 축
    position_table_m: np.ndarray  # (3,) 책상 좌표, 책상 면 z = 0
    point_rms_px: float
    edge_rms_px: float

    @property
    def hfov_deg(self) -> float:
        return float(np.degrees(2 * np.arctan(IMAGE_WH_PX[0] / 2 / self.focal_px)))

    def project(self, table_xyz_m: np.ndarray) -> np.ndarray:
        """책상 좌표 점 (N, 3) m → 픽셀 (N, 2)."""
        p_cam = (np.asarray(table_xyz_m, dtype=float) - self.position_table_m) @ self.r_table_from_cam
        return self.focal_px * p_cam[:, :2] / p_cam[:, 2:3] + principal_point()

    def world_pose(self, base: c.BasePose) -> tuple[np.ndarray, np.ndarray]:
        """시뮬 월드의 (위치 (3,) m, OpenCV 카메라 축 → 월드 축 (3, 3)). 책상 xy를 BasePose로 돌린다."""
        r_world_from_table = np.eye(3)
        r_world_from_table[:2, :2] = c.rot2(base.yaw_rad).T
        pos = np.append(base.table_to_world(self.position_table_m[:2]), self.position_table_m[2])
        return pos, r_world_from_table @ self.r_table_from_cam


def principal_point() -> np.ndarray:
    return np.array([IMAGE_WH_PX[0] / 2, IMAGE_WH_PX[1] / 2])


def intrinsics(focal_px: float) -> np.ndarray:
    cx, cy = principal_point()
    return np.array([[focal_px, 0, cx], [0, focal_px, cy], [0, 0, 1.0]])


def homography(src_xy: np.ndarray, dst_uv: np.ndarray) -> np.ndarray:
    """평면 점 (N, 2) → 픽셀 (N, 2) 사영 변환 (3, 3), 정규화 DLT (N ≥ 4).

    m 단위 점과 수백 px 픽셀을 그대로 넣으면 행렬 조건이 나빠 잡음에 크게 흔들린다 → 양쪽을 평균 0, 평균 거리 √2로 맞춘 뒤 푼다.
    """
    ts, td = normalizer(src_xy), normalizer(dst_uv)
    s = apply_h(ts, src_xy)
    d = apply_h(td, dst_uv)
    rows = []
    for (x, y), (u, v) in zip(s, d):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.asarray(rows, dtype=float))
    return np.linalg.inv(td) @ vt[-1].reshape(3, 3) @ ts


def normalizer(pts: np.ndarray) -> np.ndarray:
    mean = pts.mean(axis=0)
    scale = np.sqrt(2) / np.mean(np.linalg.norm(pts - mean, axis=1))
    return np.array([[scale, 0, -scale * mean[0]], [0, scale, -scale * mean[1]], [0, 0, 1.0]])


def apply_h(h: np.ndarray, pts: np.ndarray) -> np.ndarray:
    p = np.column_stack([pts, np.ones(len(pts))]) @ h.T
    return p[:, :2] / p[:, 2:3]


def pose_from_homography(h: np.ndarray, focal_px: float) -> tuple[np.ndarray, np.ndarray]:
    """H ~ K [r1 r2 t] → (R 책상→카메라 (3, 3), t (3,)). 점이 카메라 앞(z > 0)에 오도록 부호를 고른다."""
    m = np.linalg.inv(intrinsics(focal_px)) @ h
    lam = 1.0 / np.linalg.norm(m[:, 0])
    if m[2, 2] * lam < 0:
        lam = -lam
    r1, r2, t = m[:, 0] * lam, m[:, 1] * lam, m[:, 2] * lam
    r = np.column_stack([r1, r2, np.cross(r1, r2)])
    u, _, vt = np.linalg.svd(r)  # 잡음으로 어긋난 직교성을 되살린다
    r = u @ vt
    if np.linalg.det(r) < 0:
        r = u @ np.diag([1, 1, -1]) @ vt
    return r, t


def rodrigues(rvec: np.ndarray) -> np.ndarray:
    angle = float(np.linalg.norm(rvec))
    if angle < 1e-12:
        return np.eye(3)
    kx, ky, kz = rvec / angle
    kk = np.array([[0, -kz, ky], [kz, 0, -kx], [-ky, kx, 0]])
    return np.eye(3) + np.sin(angle) * kk + (1 - np.cos(angle)) * kk @ kk


def refine_pose(r: np.ndarray, t: np.ndarray, focal_px: float, pts3: np.ndarray, image_pts: np.ndarray,
                iters: int = 50) -> tuple[np.ndarray, np.ndarray]:
    """재투영 오차를 Gauss-Newton(수치 미분)으로 줄인다. 호모그래피 분해는 초점거리가 틀리면 R이 직교가 아니라서
    직교로 고친 R은 픽셀이 수십 px 어긋난다 — 초점거리마다 다시 맞춰야 오차를 비교할 수 있다."""

    def residual(p: np.ndarray) -> np.ndarray:
        rr = rodrigues(p[:3]) @ r
        pc = pts3 @ rr.T + p[3:]
        return (focal_px * pc[:, :2] / pc[:, 2:3] + principal_point() - image_pts).ravel()

    p = np.concatenate([np.zeros(3), t])
    for _ in range(iters):
        res = residual(p)
        jac = np.empty((res.size, 6))
        for i in range(6):
            dp = np.zeros(6)
            dp[i] = 1e-6
            jac[:, i] = (residual(p + dp) - res) / 1e-6
        step = np.linalg.lstsq(jac, -res, rcond=None)[0]
        p = p + step
        if np.linalg.norm(step) < 1e-10:
            break
    return rodrigues(p[:3]) @ r, p[3:]


def camera_for_focal(focal_px: float, table_pts_m: np.ndarray = TABLE_POINTS_MM * MM,
                     image_pts: np.ndarray = IMAGE_POINTS_PX, edge_px: np.ndarray = FRONT_EDGE_PX) -> FrontCamera:
    r_cam_from_table, t = pose_from_homography(homography(table_pts_m, image_pts), focal_px)
    pts3 = np.column_stack([table_pts_m, np.zeros(len(table_pts_m))])
    r_cam_from_table, t = refine_pose(r_cam_from_table, t, focal_px, pts3, image_pts)
    r_table_from_cam = r_cam_from_table.T
    cam = FrontCamera(focal_px, r_table_from_cam, -r_table_from_cam @ t, 0.0, 0.0)
    pts3 = np.column_stack([table_pts_m, np.zeros(len(table_pts_m))])
    point_rms = float(np.sqrt(np.mean(np.sum((cam.project(pts3) - image_pts) ** 2, axis=1))))
    line = cam.project(np.array([[-0.4, 0.0, 0.0], [0.3, 0.0, 0.0]]))
    v_line = line[0, 1] + (edge_px[:, 0] - line[0, 0]) * (line[1, 1] - line[0, 1]) / (line[1, 0] - line[0, 0])
    edge_rms = float(np.sqrt(np.mean((edge_px[:, 1] - v_line) ** 2)))
    return FrontCamera(focal_px, r_table_from_cam, cam.position_table_m, point_rms, edge_rms)


def estimate(focals_px: np.ndarray = FOCAL_SWEEP_PX) -> FrontCamera:
    """점 오차² + 앞 가장자리 선 오차²가 가장 작은 초점거리의 카메라."""
    cams = [camera_for_focal(float(f)) for f in focals_px]
    return min(cams, key=lambda cm: cm.point_rms_px ** 2 + cm.edge_rms_px ** 2)
