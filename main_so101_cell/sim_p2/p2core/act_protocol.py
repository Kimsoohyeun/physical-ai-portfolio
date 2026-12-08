"""Isaac(`isaacsim` 환경) ↔ ACT 추론 서버(`lerobot` 환경) 간 로컬 TCP 바이너리 프로토콜.

순수 Python + NumPy 모듈로 Isaac·LeRobot 의존성이 없어 `pytest`로 바로 검증할 수 있다.
프레임 형식: [msg_type: uint8][payload_len: uint32 big-endian][payload: bytes]
"""

from __future__ import annotations

import socket
import struct

import numpy as np

MSG_RESET: int = 1
MSG_STEP: int = 2
MSG_PING: int = 3
MSG_OK: int = 100
MSG_ERR: int = 255

_HEADER = struct.Struct("!BI")
_STEP_REQ_META = struct.Struct("!III")  # height, width, state_dim
_STEP_RESP_META = struct.Struct("!If")  # action_dim, infer_ms


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("소켓 연결이 닫혔다")
        buf.extend(chunk)
    return bytes(buf)


def send_msg(sock: socket.socket, msg_type: int, payload: bytes = b"") -> None:
    sock.sendall(_HEADER.pack(msg_type, len(payload)) + payload)


def recv_msg(sock: socket.socket) -> tuple[int, bytes]:
    msg_type, length = _HEADER.unpack(_recv_exact(sock, _HEADER.size))
    payload = _recv_exact(sock, length) if length else b""
    return msg_type, payload


def encode_step_request(image_hwc_u8: np.ndarray, state_f32: np.ndarray) -> bytes:
    img = np.ascontiguousarray(image_hwc_u8, dtype=np.uint8)
    state = np.ascontiguousarray(state_f32, dtype=np.float32).reshape(-1)
    if img.ndim != 3 or img.shape[2] != 3:
        raise ValueError(f"이미지 shape 오류: {img.shape}, 기대 (H, W, 3)")
    h, w, _ = img.shape
    return _STEP_REQ_META.pack(h, w, len(state)) + state.tobytes() + img.tobytes()


def decode_step_request(payload: bytes) -> tuple[np.ndarray, np.ndarray]:
    h, w, state_dim = _STEP_REQ_META.unpack_from(payload, 0)
    offset = _STEP_REQ_META.size
    state_bytes = state_dim * 4
    state = np.frombuffer(payload, dtype=np.float32, count=state_dim, offset=offset).copy()
    offset += state_bytes
    img = np.frombuffer(payload, dtype=np.uint8, count=h * w * 3, offset=offset).reshape((h, w, 3)).copy()
    return img, state


def encode_step_response(action_f32: np.ndarray, infer_ms: float) -> bytes:
    act = np.ascontiguousarray(action_f32, dtype=np.float32).reshape(-1)
    return _STEP_RESP_META.pack(len(act), float(infer_ms)) + act.tobytes()


def decode_step_response(payload: bytes) -> tuple[np.ndarray, float]:
    act_dim, infer_ms = _STEP_RESP_META.unpack_from(payload, 0)
    action = np.frombuffer(payload, dtype=np.float32, count=act_dim, offset=_STEP_RESP_META.size).copy()
    return action, float(infer_ms)
