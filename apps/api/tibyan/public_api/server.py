"""B9's real public API surface, as an ASGI app served by uvicorn — replaces
B8's two-route `http.server` skeleton (that module's own docstring named
this exact phase as its successor: "ليس سطح B9 الكامل عمداً... المرحلة
التالية"). The real routes themselves live in `tibyan.public_api.app`
(FastAPI) and `tibyan.public_api.routes_*`; this module only adds the
"run it as a real listening socket" concern tests need for a genuine
end-to-end HTTP client (`httpx`/`requests` against `http://127.0.0.1:<port>`,
not an in-process ASGI transport).
"""

from __future__ import annotations

import socket
import threading
import time

import uvicorn
from fastapi import FastAPI

from tibyan.public_api.app import create_app

__all__ = ["create_app", "run_in_background"]


def run_in_background(
    app: FastAPI, *, host: str = "127.0.0.1", port: int = 0, startup_timeout: float = 10.0
) -> tuple[uvicorn.Server, threading.Thread, int]:
    """Binds a real TCP socket (so the actual port is known before
    `uvicorn.Server.run()` is called — `port=0` lets the OS pick a free one,
    mirroring `agent_api.server.make_agent_api_server`'s own `port=0`
    convention), starts serving it on a daemon thread, and blocks until
    uvicorn reports `started` or `startup_timeout` elapses. Shut down with
    `server.should_exit = True; thread.join()`.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(128)
    actual_port = sock.getsockname()[1]

    config = uvicorn.Config(app, host=host, port=actual_port, log_level="warning", lifespan="off")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()

    deadline = time.monotonic() + startup_timeout
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    if not server.started:
        raise RuntimeError("uvicorn server did not start within the timeout")
    return server, thread, actual_port


def stop(server: uvicorn.Server, thread: threading.Thread, *, timeout: float = 5.0) -> None:
    server.should_exit = True
    thread.join(timeout=timeout)
