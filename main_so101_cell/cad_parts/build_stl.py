"""parts.py의 부품을 STL로 저장하고 치수·물샐틈없음(watertight)을 점검한다.

실행 (저장소 루트에서):
    .venv/Scripts/python main_so101_cell/cad_parts/build_stl.py        # Windows
    .venv/bin/python main_so101_cell/cad_parts/build_stl.py            # Linux/macOS
출력: main_so101_cell/cad_parts/stl/<이름>.stl (단위 mm)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parts import PARTS, PartSpec  # noqa: E402

DEFAULT_OUT_DIR = Path(__file__).resolve().parent / "stl"


def to_trimesh(spec: PartSpec) -> trimesh.Trimesh:
    """manifold3d 결과를 trimesh로 바꾼다. vert_properties의 앞 3열이 xyz(mm)다."""
    mesh = spec.build().to_mesh()
    vertices = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]  # (N, 3) mm
    faces = np.asarray(mesh.tri_verts, dtype=np.int64)  # (M, 3) 정점 번호
    return trimesh.Trimesh(vertices=vertices, faces=faces, process=True)


def build_all(out_dir: Path) -> list[str]:
    """모든 부품을 저장하고, 문제가 있으면 메시지 목록을 돌려준다."""
    out_dir.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    print(f"{'name':<16}{'X×Y×Z (mm)':>20}{'volume mm³':>12}  watertight")
    for spec in PARTS:
        tm = to_trimesh(spec)
        size = tm.bounding_box.extents  # (3,) mm
        print(f"{spec.name:<16}{size[0]:>6.1f} ×{size[1]:>5.1f} ×{size[2]:>5.1f}{tm.volume:>12.0f}  {tm.is_watertight}")
        if not tm.is_watertight:
            problems.append(f"{spec.name}: watertight 아님")
        tm.export(out_dir / f"{spec.name}.stl")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="STL 저장 폴더")
    args = parser.parse_args()
    problems = build_all(args.out)
    for p in problems:
        print("문제:", p)
    print(f"저장: {args.out}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
