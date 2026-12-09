"""탑뷰 가림 측정: 잡는 순간 블록이 카메라에 몇 % 보이나 (ACT 실패 원인 가설 2 확인용). 데스크톱 Isaac 전용.

배경: `results/p2/act_base_failure_analysis.md`. ACT는 블록 y에 따라 성공률이 79%→35%로 떨어졌고,
실패 GIF에서는 잡기 구간 내내 손목이 블록을 덮었다. 이 스크립트는 그 가림을 숫자로 잰다.

방법:
- 규칙 기반 정책(시연을 만든 바로 그 정책)으로 평가 시드를 돌린다. ACT는 이 궤적을 흉내 내므로
  "ACT가 그 시드에서 보게 되는 화면"의 대리값으로 쓴다.
- 탑뷰 카메라에 instance_id_segmentation을 붙여, 매 2 물리 스텝(30 Hz, 시연 기록 주기와 같음)마다
  블록 픽셀 수를 센다. 정책 시작 직전(팔이 홈 자세) 픽셀 수를 100%로 놓는다.
- 잡기 시점 t_close = 손가락 관절이 처음 `close_thresh_m` 아래로 내려간 순간(닫기 시작).
  그 순간과 직전 `window_s` 동안의 보이는 비율(최소·평균)을 기록한다.

실행 (저장소 밖, 다른 Isaac 실행이 끝난 뒤):
    cd ~/isaac_runs && ~/miniforge3/envs/isaacsim/bin/python \
        ~/Project/main_so101_cell/sim_p2/isaac/occlusion_probe.py --headless --n 100

출력: `results/p2/analysis/occlusion_rule_base.jsonl` (`results/p2/*.jsonl`은 report.py가 평가 기록으로 읽으므로 하위 폴더) (에피소드마다 다시 씀), 처음 몇 시드의 잡기 순간 PNG는 `--media`.
분석: `p2core/occlusion_report.py`가 이 파일과 `act_base.jsonl`을 시드로 맞춰 본다.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from isaacsim import SimulationApp

REPO = Path(__file__).resolve().parents[3]
parser = argparse.ArgumentParser()
parser.add_argument("--headless", action="store_true")
parser.add_argument("--n", type=int, default=100, help="평가 시드 앞에서부터 몇 개")
parser.add_argument("--out", type=Path, default=REPO / "results" / "p2" / "analysis" / "occlusion_rule_base.jsonl")
parser.add_argument("--media", type=Path, default=Path.home() / "isaac_runs" / "p2_occlusion")
parser.add_argument("--save-png", type=int, default=5, help="앞에서 몇 개 시드의 잡기 순간 RGB·마스크를 저장")
parser.add_argument("--every", type=int, default=2, help="몇 물리 스텝마다 분할 영상을 읽나 (2 = 30 Hz)")
parser.add_argument("--close-thresh-m", type=float, default=0.035, help="손가락 관절이 이 아래면 '닫기 시작'")
parser.add_argument("--window-s", type=float, default=1.0, help="잡기 직전 몇 초를 '결정 구간'으로 보나")
args, _ = parser.parse_known_args()
simulation_app = SimulationApp({"headless": args.headless})

import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from isaac.rule_policy import RulePickPlace, enable_examples_extension  # noqa: E402
from isaac.scene import PART_ROOT, P2Scene, load_config  # noqa: E402
from p2core.episode import Condition, eval_seeds, make_episode  # noqa: E402
from p2core.geometry import table_to_world  # noqa: E402

SEG = "instance_id_segmentation"


def block_pixels(scene: P2Scene, block_path: str) -> tuple[int, np.ndarray | None]:
    """분할 영상에서 블록 prim(또는 그 자식)에 해당하는 픽셀 수와 (H, W) bool 마스크. 아직 프레임이 없으면 (-1, None)."""
    data, info = scene.camera_sensor.get_data(SEG)
    if data is None:
        return -1, None
    ids = data.numpy()[..., 0]
    labels: dict = info.get("idToLabels", {})
    block_ids = [int(k) for k, v in labels.items() if str(v).startswith(block_path)]
    if not block_ids:
        return 0, np.zeros(ids.shape, dtype=bool)
    mask = np.isin(ids, block_ids)
    return int(mask.sum()), mask


def main() -> None:
    enable_examples_extension()
    cfg = load_config()
    scene = P2Scene(cfg)
    scene.build()
    scene.camera_sensor.attach_annotators(SEG)
    app_utils.play()
    simulation_app.update()
    scene.init_after_play()
    scene.robot.reset_to_default_state()
    simulation_app.update()
    policy = RulePickPlace(cfg, cfg["robot"]["prim_path"], ["/World/parts", "/World/table"])

    dt = cfg["physics"]["dt_s"]
    ec = cfg["episode"]
    area = tuple(cfg["work_area"]["center_world_m"])
    tray_c = cfg["tray"]["center_table_m"]
    block_path = f"{PART_ROOT}/block"
    max_steps = int(round(ec["time_limit_s"] / dt))
    win_steps = int(round(args.window_s / dt))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    first_info_printed = False

    for k, seed in enumerate(eval_seeds()[: args.n]):
        ep = make_episode(seed, Condition.BASE)
        scene.apply_episode(ep)
        for _ in range(ec["settle_steps"]):
            simulation_app.update()
        part = scene.parts[ep.target.part]
        start = scene.part_pose_table(ep.target.part)
        place_world = table_to_world(tray_c[0], tray_c[1], part.half_height_m, area)
        policy.reset(table_to_world(*start[:3], area), ep.target.pose.yaw_rad, place_world)

        ref, _ = block_pixels(scene, block_path)
        if not first_info_printed:
            _d, info = scene.camera_sensor.get_data(SEG)
            print(f"[probe] seg labels sample: {dict(list(info.get('idToLabels', {}).items())[:8])}")
            first_info_printed = True
        timeline: list[tuple[int, int]] = []  # (물리 스텝, 블록 픽셀 수)
        close_step: int | None = None
        for i in range(1, max_steps + 1):
            policy.step(dt)
            simulation_app.update()
            if i % args.every == 0:
                n_px, mask = block_pixels(scene, block_path)
                timeline.append((i, n_px))
            if close_step is None and float(np.min(policy.finger_positions_m())) < args.close_thresh_m:
                close_step = i
                if k < args.save_png:
                    rgb = scene.capture_rgb()
                    _n, m = block_pixels(scene, block_path)
                    args.media.mkdir(parents=True, exist_ok=True)
                    if rgb is not None:
                        Image.fromarray(rgb).save(args.media / f"seed_{seed}_close_rgb.png")
                    if m is not None:
                        Image.fromarray((m * 255).astype(np.uint8)).save(args.media / f"seed_{seed}_close_mask.png")
            if policy.done or policy.failed:
                break

        ref_f = float(ref) if ref > 0 else float("nan")
        steps = np.array([s for s, _ in timeline])
        frac = np.array([n / ref_f for _, n in timeline])
        row = {
            "seed": seed,
            "x_m": ep.target.pose.x_m,
            "y_m": ep.target.pose.y_m,
            "yaw_rad": ep.target.pose.yaw_rad,
            "ref_pixels": ref,
            "close_t_s": None if close_step is None else round(close_step * dt, 3),
            "visible_at_close": None,
            "visible_window_min": None,
            "visible_window_mean": None,
            "policy_done": bool(policy.done),
            "timeline_10hz": [round(float(f), 3) for f in frac[:: max(1, 6 // args.every)]],
        }
        if close_step is not None and len(steps):
            at = frac[np.argmin(np.abs(steps - close_step))]
            w = frac[(steps >= close_step - win_steps) & (steps <= close_step)]
            row.update(visible_at_close=round(float(at), 4),
                       visible_window_min=round(float(w.min()), 4) if w.size else None,
                       visible_window_mean=round(float(w.mean()), 4) if w.size else None)
        rows.append(row)
        args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"[probe] {k + 1}/{args.n} seed {seed} y={row['y_m']:+.3f} ref={ref}px close_t={row['close_t_s']} "
              f"vis@close={row['visible_at_close']} win_mean={row['visible_window_mean']}", flush=True)

    simulation_app.close()


if __name__ == "__main__":
    main()
