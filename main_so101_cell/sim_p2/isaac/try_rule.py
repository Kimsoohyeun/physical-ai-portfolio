"""규칙 기반 ①-a를 시드 몇 개로 돌려 단계 기록·판정·탑뷰 GIF를 본다 (튜닝용).

    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_p2/isaac/try_rule.py --headless --seeds 0 1 2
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
parser.add_argument("--out", type=Path, default=Path.home() / "isaac_runs" / "p2_rule_try")
parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
parser.add_argument("--frame-every", type=int, default=6, help="GIF 프레임 간격 (물리 스텝, 6 = 10 fps)")
args, _ = parser.parse_known_args()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
from PIL import Image  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from isaac.episode_runner import run_episode  # noqa: E402
from isaac.rule_policy import RulePickPlace, enable_examples_extension  # noqa: E402
from isaac.scene import P2Scene, load_config  # noqa: E402
from p2core.episode import Condition, make_episode  # noqa: E402


def main() -> None:
    args.out.mkdir(parents=True, exist_ok=True)
    enable_examples_extension()
    cfg = load_config()
    scene = P2Scene(cfg)
    scene.build()
    app_utils.play()
    simulation_app.update()
    scene.init_after_play()
    scene.robot.reset_to_default_state()
    simulation_app.update()
    policy = RulePickPlace(cfg, cfg["robot"]["prim_path"], ["/World/parts", "/World/table"])
    for seed in args.seeds:
        t0 = time.time()
        res = run_episode(simulation_app, scene, policy, make_episode(seed, Condition.BASE), cfg, args.frame_every)
        if res.frames:
            imgs = [Image.fromarray(f).resize((320, 240)) for f in res.frames]
            imgs[0].save(args.out / f"seed_{seed}.gif", save_all=True, append_images=imgs[1:], duration=100, loop=0)
        o = res.outcome
        print("[try] " + json.dumps({
            "seed": seed, "success": o.success, "failure": o.failure.value if o.failure else None,
            "lifted": o.lifted, "max_lift_m": round(o.max_lift_m, 4), "duration_s": res.duration_s,
            "policy_done": res.policy_done, "policy_failure": res.policy_failure,
            "final_table_xyz": [round(v, 4) for v in res.traj_table[-1, :3].tolist()],
            "phases": res.phase_log, "wall_s": round(time.time() - t0, 1),
        }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
