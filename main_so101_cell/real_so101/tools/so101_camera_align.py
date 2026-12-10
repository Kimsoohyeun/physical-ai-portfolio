"""SO-101 노트북(고정) 카메라 맞추기 - 녹화 때 첫 화면(기준)과 지금 화면을 겹쳐 본다. 모터와 무관하다.

정책은 녹화 때의 카메라 구도로만 학습했다. 셀을 다시 세우면서 노트북 위치나 화면 각도가 바뀌면 같은
장면도 다르게 보인다. 그래서 이 도구는 기준 화면의 윤곽선(Canny)을 지금 화면 위에 그린다. 그리고 두
윤곽선 사이 거리(중앙값, px)와 평행 이동 추정값을 보여 준다. 이동 추정값은 참고용이다.

기준 화면은 시연 29개(에피소드 6 제외)의 첫 프레임을 픽셀마다 중앙값으로 합친 것이다. 매번 달라지는
배경(사람·의자), 팔, 케이블은 흐려지고 책상·테이프·막대처럼 그대로인 것만 선명하게 남는다. 거리는
책상 면(기준 화면 METRIC_TOP_ROW 행 아래)의 윤곽선으로만 잰다.

사용 (conda `lerobot` 환경의 Python, LeRobot이 카메라를 쓰고 있지 않을 때):
  python so101_camera_align.py live       # 겹쳐 보기 창 (q 또는 Esc로 종료)
  python so101_camera_align.py ref        # 데이터셋에서 기준 화면을 다시 만든다
  python so101_camera_align.py selftest   # 이동 추정이 알려진 이동을 맞히는지 기준 화면으로 확인

창 조작: e 윤곽선 / b 반투명 겹침 / d 차이 / r 기준 바꾸기(중앙값 ↔ 에피소드 한 장)
         [ ] 겹침 비율 / s 지금 화면 저장 / q·Esc 종료
"""

from __future__ import annotations

import argparse
import sys
import time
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
GOOD_EDGE_DIST_PX: float = 2.0
FAIR_EDGE_DIST_PX: float = 5.0
SHIFT_BLUR_SIGMA: float = 3.0  # 위상 상관 전에 윤곽선을 퍼뜨려 1~2 px 어긋남에도 겹치게
SHIFT_EVERY_N_FRAMES: int = 5  # 이동 추정은 무거워서 몇 프레임마다
# 위상 상관 강도. 녹화 화면 58장(첫·끝 프레임)은 최소 0.22, 중앙값 0.45. 셀이 없는 화면은 -0.06.
# 이보다 낮으면 다른 장면으로 보고 이동 값과 방향 안내를 숨긴다.
SHIFT_MIN_STRENGTH: float = 0.10
WINDOW: str = "so101 front camera align"

BGR = tuple[int, int, int]
REF_EDGE_COLOR: BGR = (255, 0, 255)  # 자홍: 기준 윤곽선


# ---------------------------------------------------------------- 영상 계산 (카메라 없이 테스트 가능)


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


def split_orientation(img_bgr: np.ndarray, edges: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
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
        return float("inf")
    dist = cv2.distanceTransform((live_edges == 0).astype(np.uint8), cv2.DIST_L2, 3)
    d = np.minimum(dist[ref_edges > 0], EDGE_DIST_CLIP_PX)
    return float(np.median(d))


def alignment_error_px(
    ref_split: tuple[np.ndarray, np.ndarray], live_split: tuple[np.ndarray, np.ndarray]
) -> tuple[float, float]:
    """(좌우 어긋남, 위아래 어긋남) px. 기준 윤곽선은 metric_mask를 거친 것을 넘긴다."""
    ref_v, ref_h = ref_split
    live_v, live_h = live_split
    return edge_distance_px(ref_v, live_v), edge_distance_px(ref_h, live_h)


def estimate_shift(ref_edges: np.ndarray, live_edges: np.ndarray) -> tuple[float, float, float]:
    """지금 화면이 기준에서 (dx, dy) px 옮겨져 보이는지 추정한다 (오른쪽·아래가 +). 세 번째 값은 상관 강도.

    배경이 섞이지 않도록 두 윤곽선 모두 책상 면(metric_mask)만 쓴다. 위상 상관은 평행 이동만 재고
    회전·확대는 못 잰다. 그래서 겹쳐 본 윤곽선과 함께 본다. selftest로 부호와 정확도를 확인한다.
    """
    a = cv2.GaussianBlur(metric_mask(ref_edges).astype(np.float32), (0, 0), SHIFT_BLUR_SIGMA)
    b = cv2.GaussianBlur(metric_mask(live_edges).astype(np.float32), (0, 0), SHIFT_BLUR_SIGMA)
    window = cv2.createHanningWindow((a.shape[1], a.shape[0]), cv2.CV_32F)
    (dx, dy), response = cv2.phaseCorrelate(a, b, window)
    return float(dx), float(dy), float(response)


def shift_image(img: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """내용을 오른쪽 dx, 아래 dy px 옮긴 영상 (가장자리는 늘려 채움)."""
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REPLICATE)


def is_aligned(ex: float, ey: float, dx: float, dy: float) -> bool:
    """윤곽선 어긋남과 이동 추정이 모두 GOOD_EDGE_DIST_PX 안이면 맞은 것으로 본다."""
    return max(ex, ey) <= GOOD_EDGE_DIST_PX and float(np.hypot(dx, dy)) <= GOOD_EDGE_DIST_PX


def adjust_hints(dx: float, dy: float, tol_px: float = GOOD_EDGE_DIST_PX) -> list[str]:
    """이동 추정 -> 노트북을 어떻게 고칠지 (창에 쓰므로 영문).

    카메라는 노트북 쪽에서 책상 앞쪽을 본다. 화면 오른쪽에 내려놓을 곳(검은 사각형), 왼쪽 위에 베이스가 보인다.
    - dx > 0 (장면이 기준보다 오른쪽): 카메라가 베이스 쪽으로 돌았거나 옮겨졌다 -> 내려놓을 곳 쪽으로 돌린다.
    - dy > 0 (장면이 기준보다 아래): 카메라가 위를 본다 -> 화면(뚜껑)을 조금 닫는다.
    """
    hints: list[str] = []
    if dx > tol_px:
        hints.append("turn laptop toward PLACE zone (black square)")
    elif dx < -tol_px:
        hints.append("turn laptop toward ROBOT base")
    if dy > tol_px:
        hints.append("close lid a little (aim lower)")
    elif dy < -tol_px:
        hints.append("open lid a little (aim higher)")
    return hints


def selftest(ref_bgr: np.ndarray, tol_px: float = 1.5) -> list[str]:
    """기준 화면을 알려진 만큼 옮겨서 판정이 맞는지 본다. 문제 목록을 돌려준다.

    확인하는 것: (1) 같은 화면이면 어긋남 0, 이동 0 (2) 이동 추정이 옮긴 값을 tol_px 안으로 맞힘
    (3) 5 px 이상 옮기면 '맞음'으로 판정하지 않음. 윤곽선 어긋남(가장 가까운 윤곽선까지 거리)은 큰 이동을
    작게 재므로(옆의 다른 선과 짝지어진다) 크기 비교는 하지 않는다.
    """
    problems: list[str] = []
    ref_edges = edge_map(ref_bgr)
    ref_split = tuple(metric_mask(e) for e in split_orientation(ref_bgr, ref_edges))
    ex, ey = alignment_error_px(ref_split, split_orientation(ref_bgr, ref_edges))
    dx, dy, _ = estimate_shift(ref_edges, ref_edges)
    print(f"  같은 화면     -> 이동 추정 ({dx:+5.1f}, {dy:+5.1f}), 어긋남 좌우 {ex:.1f} 위아래 {ey:.1f} px")
    if not is_aligned(ex, ey, dx, dy) or (ex, ey) != (0.0, 0.0):
        problems.append("같은 화면인데 맞지 않는다고 판정했다")
    rng = np.random.default_rng(0)
    for sx, sy in ((10, 0), (0, 20), (-15, 12), (20, -20), (5, 0), (0, -5), (3, 0)):
        moved = shift_image(ref_bgr, sx, sy).astype(np.int16)
        noisy = np.clip(moved + rng.normal(0, 4, moved.shape), 0, 255).astype(np.uint8)  # 카메라 잡음 흉내
        live_edges = edge_map(noisy)
        dx, dy, resp = estimate_shift(ref_edges, live_edges)
        ex, ey = alignment_error_px(ref_split, split_orientation(noisy, live_edges))
        aligned = is_aligned(ex, ey, dx, dy)
        print(
            f"  옮긴 값 ({sx:+3d}, {sy:+3d}) -> 이동 추정 ({dx:+5.1f}, {dy:+5.1f}), 강도 {resp:.2f}, "
            f"어긋남 좌우 {ex:.1f} 위아래 {ey:.1f} px, 판정 {'맞음' if aligned else '어긋남'}"
        )
        if abs(dx - sx) > tol_px or abs(dy - sy) > tol_px:
            problems.append(f"이동 ({sx}, {sy})을 ({dx:.1f}, {dy:.1f})로 추정했다")
        if resp < SHIFT_MIN_STRENGTH:
            problems.append(f"이동 ({sx}, {sy})인데 강도 {resp:.2f}가 {SHIFT_MIN_STRENGTH} 미만이라 안내가 숨겨진다")
        if aligned and np.hypot(sx, sy) >= 5:
            problems.append(f"이동 ({sx}, {sy})인데 '맞음'으로 판정했다")
    return problems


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


def distance_color(dist: float) -> BGR:
    if dist <= GOOD_EDGE_DIST_PX:
        return (0, 220, 0)
    if dist <= FAIR_EDGE_DIST_PX:
        return (0, 220, 220)
    return (0, 0, 255)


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


class LiveAligner:
    """카메라 한 프레임을 받아 판정하고 보여 줄 영상을 만든다. 창(tkinter)과 분리해 둔다."""

    def __init__(self) -> None:
        paths = sorted(REF_DIR.glob(REF_EPISODE_GLOB))
        self.refs = [load_image(REF_MEDIAN)] + [load_image(p) for p in paths]
        self.ref_names = ["median"] + [p.stem for p in paths]
        self.ref_i = 0
        self.ref_edges = edge_map(self.refs[0])  # 윤곽선과 판정은 늘 중앙값 기준 (흔들리는 것이 적다)
        self.ref_split = tuple(metric_mask(e) for e in split_orientation(self.refs[0], self.ref_edges))
        self.mode, self.alpha = "edges", 0.5
        self.shift = (0.0, 0.0, 0.0)
        self.err = (0.0, 0.0)
        self.n = 0

    @property
    def matched(self) -> bool:
        return self.shift[2] >= SHIFT_MIN_STRENGTH

    @property
    def verdict(self) -> str:
        if not self.matched:
            return "NO MATCH"
        return "ALIGNED" if is_aligned(*self.err, *self.shift[:2]) else "NOT ALIGNED"

    def status(self) -> str:
        dx, dy, _ = self.shift
        return f"{self.verdict}, 이동 ({dx:+.1f}, {dy:+.1f}) px (강도 {self.shift[2]:.2f}), 어긋남 좌우 {self.err[0]:.1f} 위아래 {self.err[1]:.1f} px"

    def process(self, live: np.ndarray) -> np.ndarray:
        """(480, 640, 3) BGR 지금 화면 -> 판정 글자를 얹은 BGR 영상."""
        if live.shape != self.refs[0].shape:
            raise RuntimeError(f"카메라 영상 크기 {live.shape}가 기준 {self.refs[0].shape}와 다르다")
        live_edges = edge_map(live)
        self.err = alignment_error_px(self.ref_split, split_orientation(live, live_edges))
        if self.n % SHIFT_EVERY_N_FRAMES == 0:
            self.shift = estimate_shift(self.ref_edges, live_edges)
        self.n += 1
        view = compose_view(live, self.refs[self.ref_i], self.ref_edges, self.mode, self.alpha)
        dx, dy, resp = self.shift
        ex, ey = self.err
        white: BGR = (255, 255, 255)
        if self.matched:
            lines = [
                (
                    f"{self.verdict}  shift dx {dx:+.1f} dy {dy:+.1f} px (strength {resp:.2f})",
                    distance_color(max(ex, ey, float(np.hypot(dx, dy)))),
                )
            ]
            lines += [(f"-> {h}", (0, 220, 220)) for h in adjust_hints(dx, dy)]
        else:
            lines = [
                (f"NO MATCH (strength {resp:.2f} < {SHIFT_MIN_STRENGTH:.2f})", (0, 0, 255)),
                ("-> is the cell set up? place laptop by CELL_LAYOUT.md first", (0, 220, 220)),
            ]
        lines += [
            (f"edge misalign x {ex:.1f}  y {ey:.1f} px (good <= {GOOD_EDGE_DIST_PX:.0f})", white),
            (f"mode {self.mode}  ref {self.ref_names[self.ref_i]}  alpha {self.alpha:.1f}", white),
            ("e edges  b blend  d diff  r ref  [ ] alpha  s save  q quit", (200, 200, 200)),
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


def run_live(index: int, max_frames: int = 0) -> int:
    """겹쳐 보기 창을 띄운다. max_frames > 0이면 그만큼 보고 끝낸다(점검용).

    conda `lerobot` 환경의 OpenCV는 headless(창 없음)라 창은 tkinter로 띄운다.
    """
    import tkinter as tk

    from lerobot.cameras.configs import ColorMode
    from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig
    from PIL import Image, ImageTk

    aligner = LiveAligner()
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
    ref = sub.add_parser("ref", help="데이터셋에서 기준 화면 만들기")
    ref.add_argument("--dataset-root", type=Path, default=DATASET_ROOT)
    sub.add_parser("selftest", help="이동 추정·거리 지표 확인")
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
    return run_live(args.index, args.max_frames)


if __name__ == "__main__":
    sys.exit(main())
