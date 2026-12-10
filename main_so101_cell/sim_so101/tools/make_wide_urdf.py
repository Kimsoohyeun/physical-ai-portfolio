"""공식 SO-101 URDF의 관절 한계를 실물 캘리브레이션 범위까지 넓힌 사본을 만든다 (numpy만 필요).

데스크톱 (메시가 있는 공식 폴더를 원본으로, 출력은 Git 밖):
    python ~/Project/main_so101_cell/sim_so101/tools/make_wide_urdf.py \
        --src ~/tools/SO-ARM100/Simulation/SO101/so101_new_calib_camera.urdf \
        --out ~/isaac_runs/so101_urdf/so101_new_calib_camera_wide.urdf

원본은 고치지 않는다. 메시 경로는 원본 폴더 기준 절대 경로로 바꾼다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from so101core import kinematics as k  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=k.CAMERA_URDF_PATH)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--calibration", type=Path, default=k.CALIBRATION_PATH)
    args = parser.parse_args()

    limits = k.calibrated_limits_rad(args.calibration)
    k.widen_urdf_limits(args.src, args.out, limits, mesh_dir=args.src.resolve().parent)
    for j in k.load_urdf(args.out).values():
        if j.kind == "revolute":
            print(f"{j.name:14s} {j.lower_rad:+.4f} .. {j.upper_rad:+.4f} rad")
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
