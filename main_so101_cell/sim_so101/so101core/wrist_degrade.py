"""시뮬 손목 영상을 실물처럼 흐리고 잡음을 넣는다. 시뮬 시연 변환(tools/convert_scripted_to_lerobot.py)과
Isaac 정책 평가(isaac/evaluate_policy.py)가 같은 처리를 쓰도록 여기 둔다 (cv2·numpy만, lerobot 없이 import 가능).

실물 손목 카메라는 렌즈가 가까워 배경이 흐리고 센서 잡음이 있다. 12-21 눈 비교: 가우시안 σ 3 px(640×480)이면
케이블·테이프 테두리 흐림이 실물과 비슷하고 σ 6부터는 너무 흐리다 → 에피소드마다 σ를 이 범위에서 뽑는다.
"""

from __future__ import annotations

import cv2
import numpy as np

WRIST_BLUR_SIGMA_PX: tuple[float, float] = (1.5, 4.0)
WRIST_NOISE_STD: float = 3.0  # 0~255 단위


def degrade_wrist(frames: list[np.ndarray], rng: np.random.Generator, sigma_range: tuple[float, float],
                  noise_std: float) -> tuple[list[np.ndarray], float]:
    """시뮬 손목 영상 (RGB uint8) → 실물처럼 흐림 + 잡음. 에피소드 안에서는 σ 하나 (실물 초점은 고정)."""
    if sigma_range[1] <= 0:
        return frames, 0.0
    sigma = float(rng.uniform(*sigma_range))
    out = []
    for f in frames:
        blurred = cv2.GaussianBlur(f, (0, 0), sigma).astype(np.float32)
        out.append(np.clip(blurred + rng.normal(0.0, noise_std, f.shape), 0, 255).astype(np.uint8))
    return out, sigma
