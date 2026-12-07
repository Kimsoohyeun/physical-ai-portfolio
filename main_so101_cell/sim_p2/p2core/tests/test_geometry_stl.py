"""장면 구성용 순수 함수 확인: 쿼터니언 회전, 광원 방향, STL 읽기."""

from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np
import pytest

from p2core import geometry as G
from p2core import stl_mesh as S

STL_DIR = Path(__file__).resolve().parents[3] / "cad_parts" / "stl"


def test_yaw_quat_rotates_x_axis_to_y_axis() -> None:
    q = G.yaw_quat_wxyz(math.pi / 2)
    assert np.allclose(G.rotate_vec_wxyz(q, np.array([1.0, 0.0, 0.0])), [0.0, 1.0, 0.0])


@pytest.mark.parametrize("az_deg, el_deg", [(0.0, 60.0), (90.0, 30.0), (225.0, 80.0)])
def test_distant_light_plus_z_points_toward_light(az_deg: float, el_deg: float) -> None:
    q = G.distant_light_quat_wxyz(az_deg, el_deg)
    az, el = math.radians(az_deg), math.radians(el_deg)
    toward_light = [math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)]
    assert np.allclose(G.rotate_vec_wxyz(q, np.array([0.0, 0.0, 1.0])), toward_light)
    # 빛은 -Z로 나가므로 아래쪽(z < 0)으로 향해야 테이블을 비춘다
    assert G.rotate_vec_wxyz(q, np.array([0.0, 0.0, -1.0]))[2] < 0


def test_table_to_world_only_shifts_origin() -> None:
    assert np.allclose(G.table_to_world(0.01, -0.02, 0.004, (0.45, 0.0, 0.0)), [0.46, -0.02, 0.004])


def test_block_stl_is_20x20x8_mm_and_centered() -> None:
    mesh = S.load_centered_mesh(STL_DIR / "block.stl")
    assert np.allclose(mesh.size_m, [0.020, 0.020, 0.008], atol=1e-6)
    assert np.allclose((mesh.vertices_m.min(axis=0) + mesh.vertices_m.max(axis=0)) / 2, 0.0, atol=1e-9)
    assert mesh.faces.shape[1] == 3 and mesh.faces.max() < len(mesh.vertices_m)
    assert len(mesh.vertices_m) == 8  # 상자는 꼭짓점 8개 → 중복 제거가 됐다


def test_ascii_and_binary_stl_read_the_same(tmp_path: Path) -> None:
    tri = [(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (0.0, 10.0, 0.0)]
    ascii_path = tmp_path / "t_ascii.stl"
    body = "\n".join(f"vertex {x} {y} {z}" for x, y, z in tri)
    ascii_path.write_text(f"solid t\nfacet normal 0 0 1\nouter loop\n{body}\nendloop\nendfacet\nendsolid t\n", encoding="utf-8")
    bin_path = tmp_path / "t_bin.stl"
    bin_path.write_bytes(b"\0" * 80 + struct.pack("<I", 1) + struct.pack("<12fH", 0, 0, 1, *sum(tri, ()), 0))
    assert np.allclose(S.read_stl_triangles_mm(ascii_path), S.read_stl_triangles_mm(bin_path))
