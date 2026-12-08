"""에피소드 하나 실행: 시드 → 장면 → 정책 → 부품 궤적 → 판정 (06 문서 3·4절). 데스크톱 Isaac 전용.

시간: 물리 60 Hz(`physics.dt_s`), 정책도 물리 스텝마다 부른다. 제한 시간은 `episode.time_limit_s`(30 s).
판정 입력(부품 궤적)은 테이블 좌표 (T, 7) — `judge.py`와 같다.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from p2core.episode import EpisodeConfig
from p2core.geometry import table_to_world
from p2core.judge import Outcome, TrayRegion, judge_episode


@dataclass
class EpisodeResult:
    outcome: Outcome
    duration_s: float  # 정책이 DONE이 된 시각 (못 끝내면 제한 시간)
    policy_done: bool
    policy_failure: str | None  # 상태 기계가 스스로 멈춘 이유 (판정과 별개, 디버깅용)
    phase_log: list[tuple[float, str]] = field(default_factory=list)  # (시각 s, 들어간 단계)
    traj_table: np.ndarray | None = None  # (T, 7)
    frames: list[np.ndarray] = field(default_factory=list)


def tray_region(cfg: dict) -> TrayRegion:
    tr = cfg["tray"]
    cx, cy = tr["center_table_m"]
    hx, hy = tr["inner_half_m"]
    return TrayRegion(cx, cy, hx, hy, floor_z_m=0.0)


def run_episode(
    sim_app, scene, policy, ep: EpisodeConfig, cfg: dict, frame_every: int = 0, early_success_stop: bool = False
) -> EpisodeResult:
    """frame_every > 0 이면 그 스텝 간격으로 탑뷰 RGB를 모은다 (영상·확인용).

    early_success_stop=True(ACT 등 자체 DONE 신호가 없는 정책용)이면 부품이 트레이 안에
    놓이고 그리퍼가 열려 떨어진 상태가 감지될 때 `done_at`을 기록한다.
    """
    dt = cfg["physics"]["dt_s"]
    ec = cfg["episode"]
    scene.apply_episode(ep)
    for _ in range(ec["settle_steps"]):
        sim_app.update()

    part = scene.parts[ep.target.part]
    start = scene.part_pose_table(ep.target.part)
    area = tuple(cfg["work_area"]["center_world_m"])
    tray_c = cfg["tray"]["center_table_m"]
    place_world = table_to_world(tray_c[0], tray_c[1], part.half_height_m, area)
    policy.reset(table_to_world(*start[:3], area), ep.target.pose.yaw_rad, place_world)

    tray = tray_region(cfg)
    rest_z = tray.floor_z_m + part.half_height_m
    max_steps = int(round(ec["time_limit_s"] / dt))
    traj = [start]
    distractor_trajs: dict[str, list[np.ndarray]] = {
        name: [scene.prim_pose_table(prim)] for name, prim in scene.active_distractors.items()
    }
    phase_log = [(0.0, policy.phase)]
    frames: list[np.ndarray] = []
    done_at: float | None = None
    post_done_steps = int(round(ec["post_done_settle_s"] / dt))
    for i in range(1, max_steps + 1):
        if done_at is None and not policy.failed:
            policy.step(dt)
        sim_app.update()
        pose_now = scene.part_pose_table(ep.target.part)
        traj.append(pose_now)
        for dname, dprim in scene.active_distractors.items():
            distractor_trajs[dname].append(scene.prim_pose_table(dprim))
        if policy.phase != phase_log[-1][1]:
            phase_log.append((round(i * dt, 3), policy.phase))
        if frame_every and i % frame_every == 0:
            img = scene.capture_rgb()
            if img is not None:
                frames.append(img)
        if done_at is None and policy.done:
            done_at = i * dt
        elif early_success_stop and done_at is None and i % 12 == 0:
            in_tray = tray.contains(float(pose_now[0]), float(pose_now[1]))
            resting = abs(float(pose_now[2]) - rest_z) <= 0.005
            if in_tray and resting:
                cur_xyz = table_to_world(*pose_now[:3], area)
                f_open = bool(np.all(policy.finger_positions_m() >= ec["gripper_open_min_m"]))
                f_away = float(np.linalg.norm(policy.grasp_point_world() - cur_xyz)) >= ec["gripper_clear_min_m"]
                if f_open and f_away:
                    done_at = i * dt
        if (done_at is not None and i * dt >= done_at + post_done_steps * dt) or policy.failed:
            # 실패해도 부품이 떨어져 멈출 시간을 조금 준 뒤 판정한다
            if policy.failed:
                for _ in range(post_done_steps):
                    sim_app.update()
                    traj.append(scene.part_pose_table(ep.target.part))
                    for dname, dprim in scene.active_distractors.items():
                        distractor_trajs[dname].append(scene.prim_pose_table(dprim))
            break

    traj_arr = np.asarray(traj)
    distractor_arrs = {k: np.asarray(v) for k, v in distractor_trajs.items()} if distractor_trajs else None
    final_xyz = table_to_world(*traj_arr[-1, :3], area)
    fingers_open = bool(np.all(policy.finger_positions_m() >= ec["gripper_open_min_m"]))
    away = float(np.linalg.norm(policy.grasp_point_world() - final_xyz)) >= ec["gripper_clear_min_m"]
    outcome = judge_episode(
        traj_arr, 2.0 * part.half_height_m, tray_region(cfg), fingers_open and away, distractor_xyz=distractor_arrs
    )
    return EpisodeResult(
        outcome=outcome,
        duration_s=round(done_at if done_at is not None else len(traj_arr) * dt, 3),
        policy_done=done_at is not None,
        policy_failure=policy.failure_reason,
        phase_log=phase_log,
        traj_table=traj_arr,
        frames=frames,
    )
