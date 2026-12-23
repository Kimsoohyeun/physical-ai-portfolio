"""SO-101 ACT 추론 서버 (데스크톱 conda `lerobot` 전용). Isaac 평가(`isaac/evaluate_policy.py`)가 붙는다.

정면·손목 RGB와 state 6차원을 받아 학습된 ACT로 다음 관절 목표 6차원을 돌려준다.
관측 이름은 실물 데이터셋과 같다: observation.images.front / .wrist (float 0~1, CHW), observation.state.
chunk 100을 100스텝 그대로 실행하는 것(temporal ensemble 없음)은 실물 lerobot-rollout과 같다 — 정책 config를 그대로 쓴다.

실행 예:
    ~/miniforge3/envs/lerobot/bin/python ~/Project/main_so101_cell/sim_so101/policy_server.py \
        --ckpt ~/lerobot_runs/outputs/train/so101_act_29ep_80k/checkpoints/080000/pretrained_model --port 5560
"""

from __future__ import annotations

import argparse
import socket
import sys
import time
from pathlib import Path

import numpy as np
import torch
from lerobot.policies.act.modeling_act import ACTPolicy
from lerobot.policies.factory import make_pre_post_processors

sys.path.insert(0, str(Path(__file__).resolve().parent))
from so101core import policy_link as pl  # noqa: E402


def to_observation(images: dict[str, np.ndarray], state: np.ndarray) -> dict[str, torch.Tensor]:
    obs = {"observation.state": torch.from_numpy(state)}
    for name, img in images.items():
        obs[f"observation.images.{name}"] = torch.from_numpy(img).permute(2, 0, 1).float().div_(255.0)
    return obs


def handle_client(conn: socket.socket, policy: ACTPolicy, pre, post) -> None:
    steps = 0
    while True:
        try:
            msg_type, payload = pl.recv_msg(conn)
        except ConnectionError:
            break
        if msg_type == pl.MSG_PING:
            pl.send_msg(conn, pl.MSG_OK, b"PONG")
        elif msg_type == pl.MSG_RESET:
            policy.reset()
            steps = 0
            pl.send_msg(conn, pl.MSG_OK)
        elif msg_type == pl.MSG_STEP:
            try:
                images, state = pl.decode_step_request(payload)
                t0 = time.perf_counter()
                with torch.inference_mode():
                    action_t = post(policy.select_action(pre(to_observation(images, state))))
                infer_ms = (time.perf_counter() - t0) * 1000.0
                action = action_t.squeeze(0).detach().cpu().numpy().astype(np.float32)
            except (ValueError, RuntimeError, KeyError) as exc:  # 잘못된 요청은 클라이언트에 알리고 서버는 계속 돈다
                print(f"[policy_server] step 실패: {exc!r}", flush=True)
                pl.send_msg(conn, pl.MSG_ERR, repr(exc).encode("utf-8"))
                continue
            steps += 1
            pl.send_msg(conn, pl.MSG_OK, pl.encode_step_response(action, infer_ms))
        else:
            pl.send_msg(conn, pl.MSG_ERR, f"unknown msg_type={msg_type}".encode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ckpt", type=Path, required=True, help="pretrained_model 폴더")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5560)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()

    print(f"[policy_server] loading {args.ckpt} on {args.device}", flush=True)
    policy = ACTPolicy.from_pretrained(str(args.ckpt)).to(args.device).eval()
    pre, post = make_pre_post_processors(policy.config, pretrained_path=str(args.ckpt),
                                         preprocessor_overrides={"device_processor": {"device": args.device}})
    print(f"[policy_server] inputs {list(policy.config.input_features)}, chunk {policy.config.chunk_size}, "
          f"n_action_steps {policy.config.n_action_steps} — ready on {args.host}:{args.port}", flush=True)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((args.host, args.port))
        srv.listen(1)
        while True:
            conn, addr = srv.accept()
            print(f"[policy_server] client {addr}", flush=True)
            with conn:
                handle_client(conn, policy, pre, post)
            print(f"[policy_server] client {addr} disconnected", flush=True)


if __name__ == "__main__":
    main()
