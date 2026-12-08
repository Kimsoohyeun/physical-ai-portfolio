"""Isaac Sim용 ACT 정책 클라이언트 (`act_server.py`와 로컬 TCP로 통신).

`RulePickPlace`와 같은 인터페이스(`reset`, `step`, `done`, `failed`, `phase`, `finger_positions_m`, `grasp_point_world`)를
제공해 `evaluate.py`가 같은 장면·시드·판정 코드로 규칙 기반과 ACT를 공정하게 비교할 수 있게 한다.
"""

from __future__ import annotations

import socket

import numpy as np

from p2core.act_protocol import (
    MSG_OK,
    MSG_PING,
    MSG_RESET,
    MSG_STEP,
    decode_step_response,
    encode_step_request,
    recv_msg,
    send_msg,
)
from p2core.demo_format import extract_8d_vector


class ActPolicyClient:
    """30 Hz 주기로 ACT 서버에서 8차원 목표 관절을 받아 Franka에 적용한다."""

    def __init__(self, cfg: dict, scene, host: str = "127.0.0.1", port: int = 5555) -> None:
        self.cfg = cfg
        self.scene = scene
        dc = cfg["demo_collection"]
        dt = cfg["physics"]["dt_s"]
        self.stride = max(1, int(round((1.0 / dt) / dc["control_hz"])))
        self.arm_names = list(dc["arm_joint_names"])
        self.finger_names = list(dc["finger_joint_names"])
        self.dof_names = list(scene.robot.dof_names)
        self._arm_idx = [self.dof_names.index(n) for n in self.arm_names]
        self._finger_idx = [self.dof_names.index(n) for n in self.finger_names]

        self._sock = socket.create_connection((host, port), timeout=30.0)
        send_msg(self._sock, MSG_PING)
        m_type, payload = recv_msg(self._sock)
        if m_type != MSG_OK or payload != b"PONG":
            raise RuntimeError(f"ACT 서버 응답 이상: {m_type}, {payload!r}")

        self._step_count = 0
        self.infer_times_ms: list[float] = []
        self._done = False
        self._failed = False
        self._failure_reason: str | None = None

    def close(self) -> None:
        self._sock.close()

    def reset(self, part_world_xyz: np.ndarray, part_yaw_rad: float, place_world_xyz: np.ndarray) -> None:
        """ACT는 정답 부품 자세를 쓰지 않는다 (인터페이스 통일을 위해 인자만 받는다)."""
        del part_world_xyz, part_yaw_rad, place_world_xyz
        send_msg(self._sock, MSG_RESET)
        m_type, _ = recv_msg(self._sock)
        if m_type != MSG_OK:
            raise RuntimeError(f"ACT 서버 reset 실패: {m_type}")
        self._step_count = 0
        self._done = False
        self._failed = False
        self._failure_reason = None

    def step(self, dt: float) -> None:
        """물리 60 Hz 스텝마다 불리며, `stride`(2) 스텝마다 ACT 서버에 1회 추론을 요청한다."""
        del dt
        if self._step_count % self.stride == 0:
            img = self.scene.capture_rgb()
            if img is not None:
                q_curr = self.scene.robot.get_dof_positions().numpy()[0]
                state = extract_8d_vector(q_curr, self.dof_names, self.arm_names, self.finger_names)
                send_msg(self._sock, MSG_STEP, encode_step_request(img, state))
                m_type, payload = recv_msg(self._sock)
                if m_type != MSG_OK:
                    self._failed = True
                    self._failure_reason = f"act_server error {m_type}"
                    return
                action_8d, infer_ms = decode_step_response(payload)
                self.infer_times_ms.append(infer_ms)

                target = self.scene.robot.get_dof_position_targets().numpy().copy()
                for k, idx in enumerate(self._arm_idx):
                    target[0, idx] = action_8d[k]
                grip = float(np.clip(action_8d[7], 0.0, 0.04))
                for idx in self._finger_idx:
                    target[0, idx] = grip
                self.scene.robot.set_dof_position_targets(target)
        self._step_count += 1

    @property
    def phase(self) -> str:
        return "ACT"

    @property
    def done(self) -> bool:
        return self._done

    @property
    def failed(self) -> bool:
        return self._failed

    @property
    def failure_reason(self) -> str | None:
        return self._failure_reason

    def finger_positions_m(self) -> np.ndarray:
        q = self.scene.robot.get_dof_positions().numpy()[0]
        return q[self._finger_idx]

    def grasp_point_world(self) -> np.ndarray:
        """Franka 양쪽 손가락 링크 중간점(월드, m) — 놓기 완료 판정용."""
        from isaacsim.core.experimental.prims import XformPrim

        p1, _ = XformPrim(f"{self.cfg['robot']['prim_path']}/panda_leftfinger").get_world_poses()
        p2, _ = XformPrim(f"{self.cfg['robot']['prim_path']}/panda_rightfinger").get_world_poses()
        return 0.5 * (p1.numpy()[0] + p2.numpy()[0])
