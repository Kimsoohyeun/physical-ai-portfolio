"""STL 파일 → 삼각형 메시 배열 (Isaac 없이 도는 순수 함수).

Isaac 장면(`isaac/scene.py`)이 부품 STL(`cad_parts/stl/`, 단위 mm)을 USD 메시로 만들 때 쓴다.
STL을 직접 읽는 이유: 변환기(asset converter) 동작을 버전마다 확인할 필요 없이, 실물 출력에 쓴
같은 파일을 그대로 시뮬에 넣기 위해서다.

반환 배열:
- vertices: (V, 3) float64, 단위 m (mm × 0.001), 부품 **바운딩 박스 중심이 원점**
  → 판정(`judge.py`)의 "부품 중심" 위치와 Isaac 강체의 원점이 같아진다.
- faces: (F, 3) int64, 꼭짓점 인덱스 (반시계 = 바깥 방향 법선, STL 순서 그대로)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MM_TO_M: float = 0.001
_BINARY_HEADER_BYTES: int = 80
_BINARY_TRIANGLE_BYTES: int = 50  # 법선 3 + 꼭짓점 9 (float32) + 속성 2바이트
_DEDUP_DECIMALS: int = 6  # mm 단위 소수 6자리까지 같으면 같은 꼭짓점 (출력 해상도보다 훨씬 작다)


@dataclass(frozen=True)
class TriMesh:
    vertices_m: np.ndarray  # (V, 3) float64, m, 바운딩 박스 중심 = 원점
    faces: np.ndarray  # (F, 3) int64
    size_m: np.ndarray  # (3,) 바운딩 박스 크기 x, y, z (m)


def read_stl_triangles_mm(path: Path) -> np.ndarray:
    """STL(바이너리·ASCII)을 읽어 삼각형 배열 (F, 3, 3) float64 (mm)로 돌려준다."""
    data = path.read_bytes()
    if len(data) >= _BINARY_HEADER_BYTES + 4:
        (count,) = struct.unpack_from("<I", data, _BINARY_HEADER_BYTES)
        if len(data) == _BINARY_HEADER_BYTES + 4 + count * _BINARY_TRIANGLE_BYTES:
            return _parse_binary(data, count)
    return _parse_ascii(data.decode("utf-8"))


def _parse_binary(data: bytes, count: int) -> np.ndarray:
    record = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    tris = np.frombuffer(data, dtype=record, count=count, offset=_BINARY_HEADER_BYTES + 4)
    return tris["v"].astype(np.float64)


def _parse_ascii(text: str) -> np.ndarray:
    coords = [
        [float(v) for v in line.split()[1:4]] for line in text.splitlines() if line.strip().startswith("vertex")
    ]
    if not coords or len(coords) % 3:
        raise ValueError("STL에서 삼각형을 읽지 못했다 (vertex 줄 수가 3의 배수가 아님)")
    return np.asarray(coords, dtype=np.float64).reshape(-1, 3, 3)


def load_centered_mesh(path: Path) -> TriMesh:
    """STL을 읽어 꼭짓점을 합치고, m 단위로 바꾼 뒤 바운딩 박스 중심을 원점으로 옮긴다."""
    tris_mm = read_stl_triangles_mm(path)
    flat = tris_mm.reshape(-1, 3)
    unique, inverse = np.unique(np.round(flat, _DEDUP_DECIMALS), axis=0, return_inverse=True)
    faces = inverse.reshape(-1, 3).astype(np.int64)
    lo, hi = unique.min(axis=0), unique.max(axis=0)
    vertices_m = (unique - (lo + hi) / 2.0) * MM_TO_M
    return TriMesh(vertices_m=vertices_m, faces=faces, size_m=(hi - lo) * MM_TO_M)
