"""lerobot-rollout 그대로 + 평가용 키 배치 (LOG-030).

LeRobot 0.7.1 episodic 키는 단계와 상관없이 `→`(또는 n) = 지금 단계 끝내기라서, 성공 때 누른 `→`가 두 번 들어가면
(키 반복·실수) 리셋까지 0초에 끝나고, 세 번이면 다음 시도가 0프레임으로 끝나 `save_episode` 오류로 평가가 멈춘다.
또 키 입력이 전역(pynput)이라 채팅에 친 한글 ㅜ·ㄱ·ㅂ이 n·r·q로 잡힌다(LOG-027).

이 껍데기는 rollout 코드는 그대로 두고 키 처리만 바꾼다.
- 시도 중:   `→` = 성공해서 일찍 끝내기, `←` = 준비 실수라 버리고 다시
- 리셋 중:   `↓` = 다음 시도 바로 시작 (안 누르면 리셋 시간이 끝날 때 시작)
- 언제나:    `Esc` = 평가 끝내기
- 글자 키(n·r·q 등)는 모두 무시한다 → 채팅 입력이 평가를 건드리지 않는다.
- 단계가 바뀐 뒤 1초 동안, 그리고 한 단계에서 한 번 처리한 뒤에는 키를 무시한다 → 두 번 눌러도 한 번만 먹는다.

시작 자세 고정 (LOG-031): LeRobot은 연결한 순간의 자세를 "시작 자세"로 저장하고 시도 사이·끝에 그리로 돌아간다.
연결 중 토크가 잠깐 꺼져 처진 자세가 다음 실행의 시작 자세가 되어 실행마다 쌓였다(2시간에 shoulder_lift +28°).
그래서 시작 자세를 시연 29개 첫 프레임 평균(`so101_preflight.DEMO_START_POSE`)으로 바꾸고, 첫 시도 전에 3 s 동안
그 자세로 옮긴다. 지금 자세가 그보다 START_MAX_DIFF_DEG 넘게 멀면(예: 쉬는 자세) 움직이지 않고 끝낸다.

사용 (lerobot-rollout 인자 그대로, conda `lerobot`, real_so101 폴더에서):
  python tools/so101_rollout.py --strategy.type=episodic --robot.type=so101_follower ...
"""

from __future__ import annotations

import sys
import threading
import time

import lerobot.rollout.strategies.episodic as episodic
from lerobot.rollout.strategies.core import RolloutStrategy
from lerobot.scripts import lerobot_rollout
from lerobot.utils.keyboard_input import apply_recording_control, create_key_listener
from so101_preflight import DEMO_START_POSE

PHASE_SETTLE_S: float = 1.0  # 단계가 바뀐 직후 무시하는 시간 (s) - 앞 단계에서 겹쳐 들어온 키 반복을 버린다
START_MAX_DIFF_DEG: float = 45.0  # 연결 때 자세가 고정 시작 자세에서 이보다 멀면 거부 (관절 deg, 그리퍼 %)
START_MOVE_S: float = 3.0  # 고정 시작 자세로 옮기는 시간 (s) - 45°면 15°/s

EPISODE_KEYS: dict[str, str] = {"right": "right", "left": "left"}  # 시도 중: 키 이름 -> LeRobot 제어
RESET_KEYS: dict[str, str] = {"down": "right"}  # 리셋 중: ↓가 LeRobot의 "지금 단계 끝내기"
CONTROLS_HELP: str = "시도 중 →=성공 끝, ←=버리고 다시 / 리셋 중 ↓=다음 시작 / Esc=끝 (글자 키 무시)"


class PhaseKeys:
    """단계(episode / reset / idle)에 따라 키 하나만 받아 LeRobot events 플래그로 바꾼다."""

    def __init__(self, events: dict[str, bool]) -> None:
        self.events = events
        self._lock = threading.Lock()
        self._phase = "idle"
        self._phase_t = time.monotonic()
        self._used = False

    def set_phase(self, phase: str) -> None:
        with self._lock:
            self._phase = phase
            self._phase_t = time.monotonic()
            self._used = False

    def on_key(self, name: str) -> None:
        key = name.lower()
        with self._lock:
            if key == "esc":
                apply_recording_control("esc", self.events)
                return
            if self._used or time.monotonic() - self._phase_t < PHASE_SETTLE_S:
                return
            table = EPISODE_KEYS if self._phase == "episode" else RESET_KEYS if self._phase == "reset" else {}
            control = table.get(key)
            if control is None:
                return
            self._used = True
            apply_recording_control(control, self.events)


_KEYS: PhaseKeys | None = None


def _init_phase_listener(*, reserved_keys=()):  # same signature as LeRobot's init_keyboard_listener
    global _KEYS
    events = {"exit_early": False, "rerecord_episode": False, "stop_recording": False}
    _KEYS = PhaseKeys(events)
    listener = create_key_listener(_KEYS.on_key, controls_help=CONTROLS_HELP)
    return listener, events


def _in_phase(phase: str, loop):
    def wrapped(self, *args, **kwargs):
        if _KEYS is not None:
            _KEYS.set_phase(phase)
        try:
            return loop(self, *args, **kwargs)
        finally:
            if _KEYS is not None:
                _KEYS.set_phase("idle")

    return wrapped


def fixed_start_pose() -> dict[str, float]:
    """시연 첫 프레임 평균 자세. 키는 LeRobot 관측 이름(`shoulder_pan.pos` ...), 관절 deg, 그리퍼 0~100 %."""
    return {f"{joint}.pos": mean for joint, (mean, _lo, _hi) in DEMO_START_POSE.items()}


def start_pose_problems(current: dict[str, float], target: dict[str, float]) -> list[str]:
    """연결 때 자세가 고정 시작 자세에서 너무 먼 관절 목록 (비면 옮겨도 된다)."""
    problems = []
    for key, goal in target.items():
        if key not in current:
            problems.append(f"{key}: 관측에 없음")
        elif abs(current[key] - goal) > START_MAX_DIFF_DEG:
            problems.append(f"{key}: 지금 {current[key]:+.1f}, 시작 자세 {goal:+.1f}")
    return problems


def _build_with_fixed_start(build):
    def wrapped(cfg, shutdown_event):
        ctx = build(cfg, shutdown_event)
        hw = ctx.hardware
        target = fixed_start_pose()
        problems = start_pose_problems(hw.initial_position or {}, target)
        if problems:
            print("[so101_rollout] 시작 자세에서 너무 멀어 움직이지 않고 끝냅니다. 텔레옵으로 시작 자세를 먼저 잡으세요:")
            for line in problems:
                print(f"  - {line}")
            sys.exit(1)
        print(f"[so101_rollout] 시작 자세를 시연 평균으로 고정, {START_MOVE_S:.0f} s 동안 옮깁니다")
        hw.initial_position = target
        if not RolloutStrategy.return_to_initial_position(hw, duration_s=START_MOVE_S):
            print("[so101_rollout] 시작 자세로 옮기지 못해 끝냅니다")
            sys.exit(1)
        return ctx

    return wrapped


def install() -> None:
    lerobot_rollout.build_rollout_context = _build_with_fixed_start(lerobot_rollout.build_rollout_context)
    episodic.init_keyboard_listener = _init_phase_listener
    episodic.EpisodicStrategy._policy_loop = _in_phase("episode", episodic.EpisodicStrategy._policy_loop)
    episodic.EpisodicStrategy._reset_loop = _in_phase("reset", episodic.EpisodicStrategy._reset_loop)


if __name__ == "__main__":
    install()
    print(f"[so101_rollout] {CONTROLS_HELP}")
    lerobot_rollout.main()
