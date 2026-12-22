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

사용 (lerobot-rollout 인자 그대로, conda `lerobot`):
  python tools/so101_rollout.py --strategy.type=episodic --robot.type=so101_follower ...
"""

from __future__ import annotations

import threading
import time

import lerobot.rollout.strategies.episodic as episodic
from lerobot.scripts import lerobot_rollout
from lerobot.utils.keyboard_input import apply_recording_control, create_key_listener

PHASE_SETTLE_S: float = 1.0  # 단계가 바뀐 직후 무시하는 시간 (s) - 앞 단계에서 겹쳐 들어온 키 반복을 버린다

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


def install() -> None:
    episodic.init_keyboard_listener = _init_phase_listener
    episodic.EpisodicStrategy._policy_loop = _in_phase("episode", episodic.EpisodicStrategy._policy_loop)
    episodic.EpisodicStrategy._reset_loop = _in_phase("reset", episodic.EpisodicStrategy._reset_loop)


if __name__ == "__main__":
    install()
    print(f"[so101_rollout] {CONTROLS_HELP}")
    lerobot_rollout.main()
