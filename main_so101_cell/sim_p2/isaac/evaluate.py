"""방식 × 조건 × 평가 시드 100개 → `results/p2/<방식>_<조건>.jsonl` (06 문서 4·7절). 데스크톱 Isaac 전용.

실행 (저장소 밖 폴더에서, 오래 걸리므로 tmux 안에서):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_p2/isaac/evaluate.py --headless --method rule_oracle --condition base

    # 재현성 확인 (06 문서 4-3): 평가 시드 앞 10개를 두 번씩
    ... evaluate.py --headless --method rule_oracle --condition base --repro 10

- 결과 jsonl은 에피소드마다 다시 써서, 중간에 끊겨도 그때까지의 기록이 남는다.
- 실패 에피소드의 탑뷰 GIF는 저장소 밖 `--media` 폴더에 (영상은 Git에 넣지 않는다).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from isaacsim import SimulationApp

REPO = Path(__file__).resolve().parents[3]
parser = argparse.ArgumentParser()
parser.add_argument("--headless", action="store_true")
parser.add_argument("--method", default="rule_oracle", choices=["rule_oracle", "act"])
parser.add_argument("--condition", default="base", choices=["base", "lighting", "distractors", "unseen_placement"])
parser.add_argument("--n", type=int, default=100, help="평가 시드 앞에서부터 몇 개")
parser.add_argument("--repro", type=int, default=0, help=">0이면 시드 이만큼을 두 번씩 돌려 결과가 같은지 본다")
parser.add_argument("--out-dir", type=Path, default=REPO / "results" / "p2")
parser.add_argument("--media", type=Path, default=Path.home() / "isaac_runs" / "p2_eval_media")
parser.add_argument("--frame-every", type=int, default=6)
parser.add_argument("--act-host", type=str, default="127.0.0.1", help="ACT 추론 서버 주소 (--method act)")
parser.add_argument("--act-port", type=int, default=5555, help="ACT 추론 서버 포트 (--method act)")
parser.add_argument("--policy-ckpt", type=str, default="", help="jsonl에 기록할 체크포인트 이름")
args, _ = parser.parse_known_args()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
from PIL import Image  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from isaac.act_policy import ActPolicyClient  # noqa: E402
from isaac.episode_runner import run_episode  # noqa: E402
from isaac.rule_policy import RulePickPlace, enable_examples_extension  # noqa: E402
from isaac.scene import P2Scene, load_config  # noqa: E402
from p2core.episode import Condition, eval_seeds, make_episode  # noqa: E402
from p2core.metrics import summarize, to_markdown  # noqa: E402
from p2core.records import EpisodeRecord, write_jsonl  # noqa: E402


def git_commit() -> str:
    return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True,
                          text=True, check=True).stdout.strip()


def sim_version() -> str:
    import isaacsim

    return (Path(isaacsim.__file__).parent / "VERSION").read_text(encoding="utf-8").split("+")[0].strip()


def save_gif(frames, path: Path) -> None:
    if not frames:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    imgs = [Image.fromarray(f).resize((320, 240)) for f in frames]
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=100, loop=0)


def main() -> None:
    enable_examples_extension()
    cfg = load_config()
    scene = P2Scene(cfg)
    scene.build(with_distractors=(args.condition == "distractors"))
    app_utils.play()
    simulation_app.update()
    scene.init_after_play()
    scene.robot.reset_to_default_state()
    simulation_app.update()
    if args.method == "rule_oracle":
        policy = RulePickPlace(cfg, cfg["robot"]["prim_path"], ["/World/parts", "/World/table"])
        early_stop = False
    else:
        policy = ActPolicyClient(cfg, scene, host=args.act_host, port=args.act_port)
        early_stop = True
    condition = Condition(args.condition)
    commit, version = git_commit(), sim_version()

    seeds = eval_seeds()[: (args.repro or args.n)]
    passes = 2 if args.repro else 1
    records: list[list[EpisodeRecord]] = [[] for _ in range(passes)]
    out = args.out_dir / f"{args.method}_{args.condition}{'_repro' if args.repro else ''}.jsonl"
    t_start = time.time()
    try:
        for p in range(passes):
            for k, seed in enumerate(seeds):
                res = run_episode(
                    simulation_app, scene, policy, make_episode(seed, condition), cfg, args.frame_every,
                    early_success_stop=early_stop,
                )
                o = res.outcome
                rec = EpisodeRecord(
                    method=args.method, condition=args.condition, seed=seed, success=o.success,
                    failure=o.failure.value if o.failure else None, lifted=o.lifted, duration_s=res.duration_s,
                    policy_ckpt=args.policy_ckpt, sim_version=version, git_commit=commit,
                )
                records[p].append(rec)
                write_jsonl(out, [r for pass_records in records for r in pass_records])
                if not o.success:
                    save_gif(res.frames, args.media / f"{args.method}_{args.condition}" / f"seed_{seed}_p{p}_{rec.failure}.gif")
                done = sum(len(r) for r in records)
                print(f"[eval] pass {p} {k + 1}/{len(seeds)} seed {seed} success={o.success} failure={rec.failure} "
                      f"dur={res.duration_s}s policy_failure={res.policy_failure} "
                      f"elapsed={time.time() - t_start:.0f}s ({(time.time() - t_start) / done:.1f}s/ep)", flush=True)
    finally:
        if hasattr(policy, "close"):
            policy.close()

    print("[eval] summary\n" + to_markdown(summarize(records[0])), flush=True)
    if hasattr(policy, "infer_times_ms") and policy.infer_times_ms:
        times = policy.infer_times_ms
        print(f"[eval] act_infer_ms mean={sum(times)/len(times):.2f} n={len(times)}", flush=True)
    if args.repro:
        same = [a.success == b.success and a.failure == b.failure for a, b in zip(records[0], records[1])]
        report = {"seeds": len(seeds), "identical_outcomes": sum(same),
                  "differing_seeds": [a.seed for a, s in zip(records[0], same) if not s]}
        (args.out_dir / f"{args.method}_{args.condition}_repro_summary.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8")
        print("[eval] repro " + json.dumps(report), flush=True)


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
