"""p2core.act_protocol 단위 테스트 (소켓 쌍 왕복 포함)."""

from __future__ import annotations

import socket

import numpy as np

from p2core.act_protocol import (
    MSG_OK,
    MSG_STEP,
    decode_step_request,
    decode_step_response,
    encode_step_request,
    encode_step_response,
    recv_msg,
    send_msg,
)


def test_step_request_response_roundtrip() -> None:
    img = np.arange(12 * 16 * 3, dtype=np.uint8).reshape((12, 16, 3))
    state = np.linspace(-1.0, 1.0, 8, dtype=np.float32)
    action = np.linspace(0.5, -0.5, 8, dtype=np.float32)

    s_client, s_server = socket.socketpair()
    try:
        send_msg(s_client, MSG_STEP, encode_step_request(img, state))
        m_type, req_payload = recv_msg(s_server)
        assert m_type == MSG_STEP
        dec_img, dec_state = decode_step_request(req_payload)
        np.testing.assert_array_equal(dec_img, img)
        np.testing.assert_allclose(dec_state, state)

        send_msg(s_server, MSG_OK, encode_step_response(action, 4.25))
        r_type, resp_payload = recv_msg(s_client)
        assert r_type == MSG_OK
        dec_act, infer_ms = decode_step_response(resp_payload)
        np.testing.assert_allclose(dec_act, action)
        assert abs(infer_ms - 4.25) < 1e-4
    finally:
        s_client.close()
        s_server.close()
