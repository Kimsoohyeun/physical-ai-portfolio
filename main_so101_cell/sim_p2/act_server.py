"""LeRobot 0.7.1 ACT 추론 서버 (데스크톱 conda `lerobot` 환경 전용).

Isaac Sim(`isaacsim` 환경)의 `evaluate.py --method act`가 로컬 TCP로 관측(탑뷰 RGB + 관절 8차원)을 보내면
학습된 ACT 체크포인트로 다음 목표 관절 8차원과 추론 지연(ms)을 돌려준다.

실행 예:
    ~/miniforge3/envs/lerobot/bin/python ~/Project/main_so101_cell/sim_p2/act_server.py \
        --ckpt ~/lerobot_runs/outputs/train/p2_act_block_200/checkpoints/last/pretrained_model \
        --port 5555 --device cuda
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
from p2core.act_protocol import (  # noqa: E402
    MSG_ERR,
    MSG_OK,
    MSG_PING,
    MSG_RESET,
    MSG_STEP,
    decode_step_request,
    encode_step_response,
    recv_msg,
    send_msg,
)


def handle_client(conn: socket.socket, policy: ACTPolicy, pre, post) -> None:
    try:
        while True:
            try:
                msg_type, payload = recv_msg(conn)
            except ConnectionError:
                break

            if msg_type == MSG_PING:
                send_msg(conn, MSG_OK, b"PONG")
            elif msg_type == MSG_RESET:
                policy.reset()
                send_msg(conn, MSG_OK)
            elif msg_type == MSG_STEP:
                img_hwc_u8, state_f32 = decode_step_request(payload)
                t0 = time.perf_counter()
                obs = {
                    "observation.state": torch.from_numpy(state_f32),
                    "observation.images.top": torch.from_numpy(img_hwc_u8).permute(2, 0, 1).float().div_(255.0),
                }
                with torch.inference_mode():
                    action_t = post(policy.select_action(pre(obs)))
                infer_ms = (time.perf_counter() - t0) * 1000.0
                action_np = action_t.squeeze(0).detach().cpu().numpy().astype(np.float32)
                send_msg(conn, MSG_OK, encode_step_response(action_np, infer_ms))
            else:
                send_msg(conn, MSG_ERR, f"unknown msg_type={msg_type}".encode("utf-8"))
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ckpt", type=Path, required=True, help="pretrained_model 폴더 경로")
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5555)
    parser.add_argument("--device", type=str, default="cuda")
    args = parser.parse_args()

    print(f"[act_server] loading {args.ckpt} on {args.device}...", flush=True)
    policy = ACTPolicy.from_pretrained(str(args.ckpt)).to(args.device).eval()
    pre, post = make_pre_post_processors(
        policy.config,
        pretrained_path=str(args.ckpt),
        preprocessor_overrides={"device_processor": {"device": args.device}},
    )
    print(f"[act_server] ready on {args.host}:{args.port}", flush=True)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((args.host, args.port))
        srv.listen(4)
        while True:
            conn, addr = srv.accept()
            print(f"[act_server] client connected: {addr}", flush=True)
            handle_client(conn, policy, pre, post)
            print(f"[act_server] client disconnected: {addr}", flush=True)


if __name__ == "__main__":
    main()
