"""Isaac 평가 스크립트(conda `isaacsim`) ↔ ACT 추론 서버(conda `lerobot`) 사이 로컬 TCP 메시지.

P2(`sim_p2/p2core/act_protocol.py`)는 영상 1장 + 관절 8차원이라 SO-101(정면·손목 2장 + 6차원)용을 따로 둔다.
P2 코드와 시험은 건드리지 않는다. ROS 2·torch 없이 numpy만 쓴다 (pytest 가능).

메시지 = 헤더(종류 1 B, 본문 길이 4 B, 네트워크 바이트 순서) + 본문.
  STEP 요청 본문: (영상 수, state 차원) + 영상마다 (높이, 너비) + state float32 + 영상 RGB uint8 HWC 차례로
  STEP 응답 본문: (action 차원, 추론 ms) + action float32
"""

from __future__ import annotations

import socket
import struct

import numpy as np

MSG_PING, MSG_RESET, MSG_STEP, MSG_OK, MSG_ERR = 0, 1, 2, 3, 4
CAMERAS: tuple[str, ...] = ("front", "wrist")  # 영상 순서 고정 (데이터셋 observation.images.<이름>)

_HEADER = struct.Struct("!BI")
_REQ_META = struct.Struct("!II")  # 영상 수, state 차원
_IMG_META = struct.Struct("!II")  # 높이, 너비
_RESP_META = struct.Struct("!If")  # action 차원, 추론 ms


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("연결이 끊겼다")
        buf.extend(chunk)
    return bytes(buf)


def send_msg(sock: socket.socket, msg_type: int, payload: bytes = b"") -> None:
    sock.sendall(_HEADER.pack(msg_type, len(payload)) + payload)


def recv_msg(sock: socket.socket) -> tuple[int, bytes]:
    msg_type, length = _HEADER.unpack(_recv_exact(sock, _HEADER.size))
    return msg_type, _recv_exact(sock, length)


def encode_step_request(images: dict[str, np.ndarray], state: np.ndarray) -> bytes:
    """images: 이름 → RGB uint8 (H, W, 3), CAMERAS 순서로 넣는다. state: (6,) LeRobot 단위(관절 deg, 그리퍼 %)."""
    st = np.ascontiguousarray(state, dtype=np.float32).reshape(-1)
    parts = [_REQ_META.pack(len(CAMERAS), st.size)]
    pixels = []
    for name in CAMERAS:
        img = np.ascontiguousarray(images[name], dtype=np.uint8)
        if img.ndim != 3 or img.shape[2] != 3:
            raise ValueError(f"{name}: (H, W, 3) uint8이어야 한다, 받은 shape {img.shape}")
        parts.append(_IMG_META.pack(img.shape[0], img.shape[1]))
        pixels.append(img.tobytes())
    return b"".join(parts) + st.tobytes() + b"".join(pixels)


def decode_step_request(payload: bytes) -> tuple[dict[str, np.ndarray], np.ndarray]:
    n_img, state_dim = _REQ_META.unpack_from(payload, 0)
    if n_img != len(CAMERAS):
        raise ValueError(f"영상 {len(CAMERAS)}장을 기대했는데 {n_img}장")
    offset = _REQ_META.size
    shapes = []
    for _ in range(n_img):
        shapes.append(_IMG_META.unpack_from(payload, offset))
        offset += _IMG_META.size
    state = np.frombuffer(payload, dtype=np.float32, count=state_dim, offset=offset).copy()
    offset += state_dim * 4
    images = {}
    for name, (h, w) in zip(CAMERAS, shapes):
        n = h * w * 3
        images[name] = np.frombuffer(payload, dtype=np.uint8, count=n, offset=offset).reshape(h, w, 3).copy()
        offset += n
    if offset != len(payload):
        raise ValueError(f"본문 길이가 맞지 않는다: {offset} != {len(payload)}")
    return images, state


def encode_step_response(action: np.ndarray, infer_ms: float) -> bytes:
    act = np.ascontiguousarray(action, dtype=np.float32).reshape(-1)
    return _RESP_META.pack(act.size, float(infer_ms)) + act.tobytes()


def decode_step_response(payload: bytes) -> tuple[np.ndarray, float]:
    act_dim, infer_ms = _RESP_META.unpack_from(payload, 0)
    return np.frombuffer(payload, dtype=np.float32, count=act_dim, offset=_RESP_META.size).copy(), float(infer_ms)


class PolicyClient:
    """평가 스크립트 쪽. 에피소드 시작에 reset(), 프레임마다 step()."""

    def __init__(self, host: str = "127.0.0.1", port: int = 5560, timeout_s: float = 30.0) -> None:
        self.sock = socket.create_connection((host, port), timeout=timeout_s)

    def _call(self, msg_type: int, payload: bytes = b"") -> bytes:
        send_msg(self.sock, msg_type, payload)
        reply_type, body = recv_msg(self.sock)
        if reply_type != MSG_OK:
            raise RuntimeError(f"서버 오류: {body.decode('utf-8', errors='replace')}")
        return body

    def ping(self) -> bytes:
        return self._call(MSG_PING)

    def reset(self) -> None:
        self._call(MSG_RESET)

    def step(self, images: dict[str, np.ndarray], state: np.ndarray) -> tuple[np.ndarray, float]:
        return decode_step_response(self._call(MSG_STEP, encode_step_request(images, state)))

    def close(self) -> None:
        self.sock.close()
