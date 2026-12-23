import socket
import threading

import numpy as np

from so101core import policy_link as pl


def test_step_request_round_trip():
    rng = np.random.default_rng(0)
    images = {"front": rng.integers(0, 256, (480, 640, 3), dtype=np.uint8),
              "wrist": rng.integers(0, 256, (240, 320, 3), dtype=np.uint8)}
    state = np.array([2.3, -11.9, 18.0, 97.8, 2.9, 2.1], dtype=np.float32)
    got_images, got_state = pl.decode_step_request(pl.encode_step_request(images, state))
    assert np.array_equal(got_state, state)
    for name in pl.CAMERAS:
        assert np.array_equal(got_images[name], images[name])


def test_step_response_round_trip():
    action = np.arange(6, dtype=np.float32)
    got, ms = pl.decode_step_response(pl.encode_step_response(action, 5.5))
    assert np.array_equal(got, action) and abs(ms - 5.5) < 1e-6


def test_client_against_echo_server():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def serve():
        conn, _ = srv.accept()
        with conn:
            for _ in range(3):
                kind, body = pl.recv_msg(conn)
                if kind == pl.MSG_STEP:
                    _imgs, state = pl.decode_step_request(body)
                    pl.send_msg(conn, pl.MSG_OK, pl.encode_step_response(state + 1, 1.0))
                else:
                    pl.send_msg(conn, pl.MSG_OK)

    th = threading.Thread(target=serve)
    th.start()
    client = pl.PolicyClient(port=port)
    client.ping()
    client.reset()
    img = np.zeros((4, 4, 3), dtype=np.uint8)
    action, _ = client.step({"front": img, "wrist": img}, np.zeros(6, dtype=np.float32))
    client.close()
    th.join(timeout=5)
    srv.close()
    assert np.array_equal(action, np.ones(6, dtype=np.float32))
