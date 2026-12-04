"""B28 — real dev-mode entry point for the `/agent/v1` server: `python -m
tibyan.agent_api` starts the real, existing `make_agent_api_server`
(`tibyan.agent_api.server`) listening for real, so the `fetch_policy`/
`run_sessions` capture stages the DAG already enqueues (`queue='capture'`)
have something consuming them in a real local run — before this phase,
`agent_api` only ever ran inside a test process
(`apps/api/tests/db/test_lab_pipeline_e2e.py` and friends), never as its
own separate OS process (`doc/phases/B28-report.md`).

Same posture as the sibling entry points this prototype already has
(`apps/api/tibyan/__main__.py`/`tibyan.worker.__main__`): dev-mode only, no
TLS termination here (`tibyan.agent_api.server`'s own module docstring
covers why — the Ed25519 application-layer signature is the real, tested
security boundary this phase proves; TLS in front of it is a deployment
concern), no process manager, no `--reload` (this is a plain
`ThreadingHTTPServer`, not an ASGI app uvicorn can reload).

I7: never logs `DATABASE_URL` (may carry a password) or any request
header/body — only the bind host/port, matching every other stage's
"log stage names and counts, never secrets" discipline.
"""

from __future__ import annotations

import os

from tibyan.agent_api.server import make_agent_api_server


def main() -> None:
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError(
            "Set DATABASE_URL (a plain psycopg DSN, e.g. "
            "postgresql://tibyan:tibyan_dev_only_not_a_secret@localhost:5433/tibyan) "
            "before starting agent_api — see .env.local / LOCAL_RUN.md."
        )
    host = os.environ.get("TIBYAN_AGENT_API_HOST", "127.0.0.1")
    port = int(os.environ.get("TIBYAN_AGENT_API_PORT", "8100"))
    server = make_agent_api_server(dsn, host=host, port=port)
    # flush=True: stdout may be redirected to a log file (start-local.sh),
    # which Python block-buffers by default when it is not a TTY — without
    # this, this one print can sit unseen in the buffer for the whole
    # lifetime of `serve_forever()` (same lesson `tibyan.worker.__main__`
    # already documents for its own startup print).
    print(f"agent_api يستمع على http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
