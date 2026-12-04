"""Dev-mode entry point for the 100%-local hackathon prototype
(LOCAL_RUN.md): `python -m tibyan` (via `uv run python -m tibyan`, which is
what `scripts/start-local.sh` actually calls) starts the real FastAPI app
(`tibyan.public_api.app.create_app`) under uvicorn, with `--reload` on by
default for explicit local dev use.

Not a production entry point — no workers, no TLS, no process manager. Local
dev only, per the owner's explicit scope decision for this task.

POLISH-3 item 6: the scheduled-task "stable" stack (`deploy/stable/start.ps1`
via `scripts/start-local.sh`) hit a real crash when uvicorn's `--reload`
watcher picked up a file save mid-fix and tore the process down without it
coming back. The stable stack now sets `TIBYAN_API_RELOAD=0` so it runs
without the watcher; `scripts/start-local.sh`'s own ad-hoc/manual dev use is
unaffected (reload stays on by default).
"""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    host = os.environ.get("TIBYAN_API_HOST", "0.0.0.0")
    port = int(os.environ.get("TIBYAN_API_PORT", "8000"))
    reload = os.environ.get("TIBYAN_API_RELOAD", "1") != "0"
    uvicorn.run(
        "tibyan.public_api.entrypoint:create_asgi_app",
        factory=True,
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    main()
