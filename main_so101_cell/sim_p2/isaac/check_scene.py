"""P2 1단계 완료 기준 확인 (06 문서 9절): 시드 5개 스크린샷이 서로 다르고, 같은 시드는 같은가.

실행 (데스크톱, 저장소 밖 폴더에서 — Isaac이 현재 폴더에 덤프 파일을 남길 수 있다):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_p2/isaac/check_scene.py --headless --out ~/isaac_runs/p2_scene_check

결과: <out>/seed_<시드>_<조건>[_repeat].png, <out>/summary.json
판정 기준:
- 같은 시드를 두 번 놓은 뒤(물리로 안착) 부품 위치 차이 < 1 mm, 이미지 평균 밝기 차 < 1 (0~255)
- 서로 다른 시드끼리는 부품 위치가 1 cm 이상 다르다
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from isaacsim import SimulationApp

parser = argparse.ArgumentParser()
parser.add_argument("--headless", action="store_true")
parser.add_argument("--out", type=Path, default=Path.home() / "isaac_runs" / "p2_scene_check")
parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
parser.add_argument("--settle-steps", type=int, default=60, help="부품을 놓은 뒤 물리 스텝 수 (60 = 1 s)")
args, _ = parser.parse_known_args()

t_start = time.time()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402  (SimulationApp 뒤에 import)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # sim_p2 → p2core, isaac
from isaac.scene import P2Scene, load_config  # noqa: E402
from p2core.episode import Condition, make_episode  # noqa: E402

SAME_SEED_POS_TOL_M = 0.001
SAME_SEED_IMG_TOL = 1.0
DIFF_SEED_MIN_DIST_M = 0.01
RENDER_WARMUP_UPDATES = 10  # 렌더러가 바뀐 장면을 반영할 때까지 추가로 돌리는 프레임


def run_one(scene: P2Scene, seed: int, condition: Condition, tag: str) -> dict:
    ep = make_episode(seed, condition)
    scene.apply_episode(ep)
    for _ in range(args.settle_steps):
        simulation_app.update()
    img = None
    for _ in range(RENDER_WARMUP_UPDATES):
        simulation_app.update()
        img = scene.capture_rgb()
    if img is None:
        raise RuntimeError("카메라 프레임을 받지 못했다")
    name = f"seed_{seed}_{condition.value}{tag}.png"
    Image.fromarray(img).save(args.out / name)
    pose = scene.part_pose_table("block")
    return {
        "seed": seed, "condition": condition.value, "tag": tag, "image": name,
        "target_xy_yaw": [ep.target.pose.x_m, ep.target.pose.y_m, ep.target.pose.yaw_rad],
        "settled_pose_table": pose.round(5).tolist(),
        "image_mean": float(img.mean()),
        "_img": img,
    }


def main() -> None:
    args.out.mkdir(parents=True, exist_ok=True)
    scene = P2Scene(load_config())
    scene.build()
    app_utils.play()
    simulation_app.update()
    scene.init_after_play()
    print(f"[check] scene ready {time.time() - t_start:.1f}s", flush=True)

    runs = [run_one(scene, s, Condition.BASE, "") for s in args.seeds]
    repeat = run_one(scene, args.seeds[0], Condition.BASE, "_repeat")
    lit = run_one(scene, args.seeds[0], Condition.LIGHTING, "")

    first = runs[0]
    same_pos_err = float(np.linalg.norm(np.array(first["settled_pose_table"][:3]) - repeat["settled_pose_table"][:3]))
    same_img_diff = float(np.abs(first["_img"].astype(float) - repeat["_img"].astype(float)).mean())
    xy = [np.array(r["settled_pose_table"][:2]) for r in runs]
    min_pair = min(float(np.linalg.norm(a - b)) for i, a in enumerate(xy) for b in xy[i + 1:])
    target_err = max(float(np.linalg.norm(np.array(r["settled_pose_table"][:2]) - r["target_xy_yaw"][:2])) for r in runs)

    checks = {
        "same_seed_pos_err_m": same_pos_err,
        "same_seed_img_mean_abs_diff": same_img_diff,
        "diff_seed_min_xy_dist_m": min_pair,
        "max_settled_vs_target_xy_err_m": target_err,
        "lighting_changes_image_mean": lit["image_mean"] - first["image_mean"],
        "pass_same_seed": same_pos_err < SAME_SEED_POS_TOL_M and same_img_diff < SAME_SEED_IMG_TOL,
        "pass_diff_seed": min_pair >= DIFF_SEED_MIN_DIST_M,
    }
    for r in [*runs, repeat, lit]:
        r.pop("_img")
    summary = {"checks": checks, "runs": [*runs, repeat, lit], "total_s": round(time.time() - t_start, 1)}
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[check] " + json.dumps(checks, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
