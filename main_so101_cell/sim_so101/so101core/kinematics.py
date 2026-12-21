"""SO-101 공식 URDF 정기구학 + LeRobot 관절값(deg) → URDF 관절각(rad) 변환. numpy만 쓰는 순수 모듈.

LeRobot DEGREES 모드의 0°는 '캘리브레이션 때 잰 범위(range_min~range_max)의 가운데'다
(`motors_bus._normalize`: (raw − mid) × 360 / 4095). 공식 `so101_new_calib.urdf`의 0 rad는
캘리브레이션 자세(LeRobot이 원시값을 2047로 맞춘 자세)와 같다. 그래서 관절마다

    q_urdf[rad] = radians(SIGN[j] × (deg − c_j)),   c_j = (2047 − mid_j) × 360 / 4095

이고, c_j는 실물 캘리브레이션 파일에서 계산한다. SIGN은 실물 시연 29개의 쥔 순간·놓기 직전 TCP 높이가
가장 일정해지는 조합으로 정했다(lift·elbow·flex). pan 부호는 높이로 갈리지 않아, 베이스 → 시작 구역 →
놓는 곳 삼각형의 돌림 방향이 책상 좌표(CELL_LAYOUT)와 같은 쪽으로 정했다(WORK_LOG 12.10, 테스트로 남김).

좌표: URDF base_link 기준, 단위 m. URDF base_link 원점이 책상 면 위 어디인지는 아직 실측하지 않았다.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ASSET_DIR = Path(__file__).resolve().parents[1] / "assets" / "so101"
URDF_PATH = ASSET_DIR / "so101_new_calib.urdf"
# 공식 손목 카메라 마운트를 단 판 (사용자 확인 12.10: 실물도 공식 출력 마운트). 팔 관절은 위와 같고 고정 link 2개만 더 있다
CAMERA_URDF_PATH = ASSET_DIR / "so101_new_calib_camera.urdf"
WRIST_CAMERA_LINK = "wrist_camera_link"
CALIBRATION_PATH = (
    Path(__file__).resolve().parents[2] / "real_so101" / "calibration" / "robots" / "so_follower" / "follower_arm.json"
)

ARM_JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")
STATE_ORDER = ARM_JOINTS + ("gripper",)  # LeRobot observation.state 순서
TCP_CHAIN = ("shoulder_link", "upper_arm_link", "lower_arm_link", "wrist_link", "gripper_link", "gripper_frame_link")
SIGN = {"shoulder_pan": 1, "shoulder_lift": 1, "elbow_flex": 1, "wrist_flex": 1, "wrist_roll": 1}
RAW_CENTER = 2047  # set_half_turn_homings가 캘리브레이션 자세를 맞추는 원시값
TICKS_PER_TURN = 4095  # STS3215: 360°에 대응하는 값 (LeRobot max_res)
# 공식 메시에서 턱 사이 최소 간격이 URDF 0°에서 15.8 mm, −10°(URDF 하한)에서 1.9 mm다. 실물 0 %(range_min)는 턱을 다 닫은 값이므로
# URDF 0°가 아니라 하한 −10°에 맞춘다. 1:1 직결이라 기울기는 원시값 그대로(360/4095 °/tick).
GRIPPER_CLOSED_URDF_DEG = -10.0


def rpy_to_matrix(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """URDF rpy(rad, 고정축 X→Y→Z) -> (3, 3) 회전행렬."""
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cy, sy = np.cos(yaw), np.sin(yaw)
    return np.array([
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ])


def axis_angle_matrix(axis: np.ndarray, angle_rad: float) -> np.ndarray:
    a = np.asarray(axis, dtype=float)
    a = a / np.linalg.norm(a)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(angle_rad) * k + (1 - np.cos(angle_rad)) * k @ k


@dataclass(frozen=True)
class Joint:
    name: str
    kind: str  # "revolute" | "fixed"
    parent: str
    origin: np.ndarray  # (4, 4) parent -> joint frame
    axis: np.ndarray  # (3,)
    lower_rad: float | None
    upper_rad: float | None


def load_urdf(path: Path = URDF_PATH) -> dict[str, Joint]:
    """child link 이름 -> 그 link로 들어오는 joint. <transmission> 안의 <joint>는 건너뛴다."""
    root = ET.parse(path).getroot()
    joints: dict[str, Joint] = {}
    for j in root.findall("joint"):  # 최상위만: transmission 안의 joint 참조 제외
        origin = j.find("origin")
        t = np.eye(4)
        t[:3, :3] = rpy_to_matrix(*(float(v) for v in origin.get("rpy", "0 0 0").split()))
        t[:3, 3] = [float(v) for v in origin.get("xyz", "0 0 0").split()]
        axis = j.find("axis")
        limit = j.find("limit")
        joints[j.find("child").get("link")] = Joint(
            name=j.get("name"),
            kind=j.get("type"),
            parent=j.find("parent").get("link"),
            origin=t,
            axis=np.array([float(v) for v in axis.get("xyz").split()]) if axis is not None else np.array([0.0, 0, 1]),
            lower_rad=float(limit.get("lower")) if limit is not None else None,
            upper_rad=float(limit.get("upper")) if limit is not None else None,
        )
    return joints


def link_poses(joints: dict[str, Joint], q_rad: dict[str, float]) -> dict[str, np.ndarray]:
    """관절각(rad, URDF 기준) -> TCP 사슬의 link별 (4, 4) 자세, base_link 기준, m."""
    poses = {"base_link": np.eye(4)}
    for link in TCP_CHAIN:
        j = joints[link]
        motion = np.eye(4)
        if j.kind == "revolute":
            motion[:3, :3] = axis_angle_matrix(j.axis, q_rad.get(j.name, 0.0))
        poses[link] = poses[j.parent] @ j.origin @ motion
    return poses


def link_pose(joints: dict[str, Joint], q_rad: dict[str, float], link: str) -> np.ndarray:
    """아무 link의 (4, 4) 자세, base_link 기준, m. 부모를 따라 base_link까지 올라가 곱한다."""
    chain = []
    while link != "base_link":
        chain.append(link)
        link = joints[link].parent
    pose = np.eye(4)
    for name in reversed(chain):
        j = joints[name]
        motion = np.eye(4)
        if j.kind == "revolute":
            motion[:3, :3] = axis_angle_matrix(j.axis, q_rad.get(j.name, 0.0))
        pose = pose @ j.origin @ motion
    return pose


def tcp_position_m(joints: dict[str, Joint], q_rad: dict[str, float]) -> np.ndarray:
    """gripper_frame_link 원점(손가락 사이, 공식 URDF가 정한 TCP), base_link 기준 (3,) m."""
    return link_poses(joints, q_rad)["gripper_frame_link"][:3, 3]


@dataclass(frozen=True)
class LeRobotJointMap:
    """실물 캘리브레이션 한 벌에 묶인 deg ↔ URDF rad 변환."""

    offset_deg: dict[str, float]  # c_j: 캘리브레이션 자세의 LeRobot 값(deg)
    gripper_range_ticks: tuple[int, int]

    @classmethod
    def from_calibration(cls, path: Path = CALIBRATION_PATH) -> LeRobotJointMap:
        cal = json.loads(path.read_text(encoding="utf-8"))
        offset = {}
        for name in ARM_JOINTS:
            mid = (cal[name]["range_min"] + cal[name]["range_max"]) / 2
            offset[name] = (RAW_CENTER - mid) * 360 / TICKS_PER_TURN
        g = cal["gripper"]
        return cls(offset_deg=offset, gripper_range_ticks=(g["range_min"], g["range_max"]))

    def arm_to_urdf_rad(self, state: np.ndarray) -> dict[str, float]:
        """LeRobot state (6,) [deg × 5, 그리퍼 %] -> 팔 관절 5개의 URDF 각도(rad)."""
        return {n: float(np.radians(SIGN[n] * (state[i] - self.offset_deg[n]))) for i, n in enumerate(ARM_JOINTS)}

    def gripper_to_urdf_rad(self, pct: float, closed_deg: float = GRIPPER_CLOSED_URDF_DEG) -> float:
        """그리퍼 % (0 닫힘 ~ 100 열림, RANGE_0_100) -> URDF `gripper` 각도(rad).

        0 % = 턱을 다 닫은 값 = GRIPPER_CLOSED_URDF_DEG. 남은 차이(미검증): 실물은 2 cm 막대를 쥐면 닫힘보다 22.5° 열린 값을
        읽는데, 메시로는 간격 20 mm가 닫힘보다 약 13° 열린 곳이다. 실물 턱 간격을 자로 재서 확인해야 한다.
        closed_deg: 0 %의 URDF 각도(°). 민감도 시험용 — 0 %가 메시 닫힘보다 더 닫힌 곳(턱끼리 눌림)이라고 보면 더 작다.
        """
        lo, hi = self.gripper_range_ticks
        raw = lo + pct / 100 * (hi - lo)
        return float(np.radians(closed_deg + (raw - lo) * 360 / TICKS_PER_TURN))

    def urdf_to_arm_deg(self, q_rad: dict[str, float]) -> np.ndarray:
        """arm_to_urdf_rad의 역: 팔 관절 5개 URDF 각도(rad) -> LeRobot deg (5,). 시뮬 시연을 실물 데이터셋 단위로 쓸 때."""
        return np.array([SIGN[n] * np.degrees(q_rad[n]) + self.offset_deg[n] for n in ARM_JOINTS])

    def urdf_to_gripper_pct(self, gripper_rad: float, closed_deg: float = GRIPPER_CLOSED_URDF_DEG) -> float:
        """gripper_to_urdf_rad의 역: URDF `gripper` 각도(rad) -> 그리퍼 %. 범위 밖 값도 자르지 않는다 (실물도 0~100을 넘을 수 있다)."""
        lo, hi = self.gripper_range_ticks
        raw_from_lo = (np.degrees(gripper_rad) - closed_deg) * TICKS_PER_TURN / 360
        return float(raw_from_lo / (hi - lo) * 100)

    def urdf_to_state(self, q_rad: dict[str, float], closed_deg: float = GRIPPER_CLOSED_URDF_DEG) -> np.ndarray:
        """URDF 관절각 6개 -> LeRobot state (6,) [deg × 5, 그리퍼 %], float32."""
        arm = self.urdf_to_arm_deg(q_rad)
        return np.append(arm, self.urdf_to_gripper_pct(q_rad["gripper"], closed_deg)).astype(np.float32)

    def state_to_tcp_m(self, joints: dict[str, Joint], state: np.ndarray) -> np.ndarray:
        return tcp_position_m(joints, self.arm_to_urdf_rad(state))


def calibrated_limits_rad(path: Path = CALIBRATION_PATH) -> dict[str, tuple[float, float]]:
    """실물 캘리브레이션 때 잰 관절 범위(원시 range_min~max)를 URDF 각도(rad)로 바꾼다. 관절 6개.

    공식 URDF 한계는 실물보다 좁다: wrist_flex는 ±95°인데 시연 프레임의 76 %가 95°를 넘는다
    (시작 자세 약 99°). 시뮬은 실물이 실제로 간 자세를 낼 수 있어야 하므로 이 범위를 쓴다.
    SIGN이 모두 +1이라 raw가 클수록 URDF 각도도 크다.
    """
    cal = json.loads(path.read_text(encoding="utf-8"))
    limits = {}
    for name in ARM_JOINTS:
        if SIGN.get(name, 1) != 1:
            raise ValueError(f"{name}: SIGN이 −1이면 범위의 위아래를 바꿔야 한다")
        lo = (cal[name]["range_min"] - RAW_CENTER) * 360 / TICKS_PER_TURN
        hi = (cal[name]["range_max"] - RAW_CENTER) * 360 / TICKS_PER_TURN
        limits[name] = (float(np.radians(lo)), float(np.radians(hi)))
    jmap = LeRobotJointMap.from_calibration(path)
    limits["gripper"] = (jmap.gripper_to_urdf_rad(0.0), jmap.gripper_to_urdf_rad(100.0))
    return limits


def widen_urdf_limits(src: Path, dst: Path, limits: dict[str, tuple[float, float]], mesh_dir: Path | None = None) -> None:
    """URDF 관절 한계를 '공식 한계 ∪ 주어진 한계'로 넓혀 dst에 쓴다. 다른 값은 그대로 둔다.

    mesh_dir를 주면 상대 경로 메시(`assets/...stl`)를 그 폴더 기준 절대 경로로 바꾼다 (dst를 다른 폴더에 둘 때).
    """
    tree = ET.parse(src)
    root = tree.getroot()
    for j in root.findall("joint"):
        lim = j.find("limit")
        name = j.get("name")
        if lim is None or name not in limits:
            continue
        lo = min(float(lim.get("lower")), limits[name][0])
        hi = max(float(lim.get("upper")), limits[name][1])
        lim.set("lower", f"{lo:.6f}")
        lim.set("upper", f"{hi:.6f}")
    if mesh_dir is not None:
        for mesh in root.iter("mesh"):
            fn = mesh.get("filename", "")
            if fn and not fn.startswith(("/", "package://", "file://")):
                mesh.set("filename", str((mesh_dir / fn).resolve()))
    dst.parent.mkdir(parents=True, exist_ok=True)
    tree.write(dst, encoding="utf-8", xml_declaration=True)


def fit_planar_pose(robot_xy: np.ndarray, table_xy: np.ndarray) -> tuple[float, np.ndarray]:
    """두 점 이상(N, 2)의 대응으로 로봇 base 평면 -> 책상 평면 강체 변환(배율 없음)을 최소제곱으로 구한다.

    반환: (yaw_rad, translation (2,)) — table = R(yaw) @ robot + t. 단위는 입력과 같다.
    """
    pr, pt = robot_xy.mean(axis=0), table_xy.mean(axis=0)
    a, b = robot_xy - pr, table_xy - pt
    yaw = float(np.arctan2((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum(), (a * b).sum()))
    rot = np.array([[np.cos(yaw), -np.sin(yaw)], [np.sin(yaw), np.cos(yaw)]])
    return yaw, pt - rot @ pr
