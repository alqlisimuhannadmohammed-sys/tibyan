"""Real dev-mode ASGI factory for the 100%-local hackathon prototype
(LOCAL_RUN.md). `tibyan.public_api.app.create_app(dsn)` is a factory that
every real caller (every test file under `apps/api/tests/`) already calls
explicitly with its own DSN — there is no module-level `app` singleton
anywhere in this package, by design (Analysis 3 §4.5.1 names `create_app`,
not a bare `app`, as the integration point).

`apps/api/tibyan/__main__.py` points uvicorn at
`tibyan.public_api.entrypoint:create_asgi_app` with `factory=True` instead
of inventing a side-effecting module-level `app = create_app(...)` in
`tibyan/public_api/__init__.py` — that would run at *every* import of any
`tibyan.public_api.*` submodule (including from the test suite), which
would require `DATABASE_URL` to exist even for plain unit-test collection.
`--reload` works fine with a factory import string; uvicorn re-imports and
re-calls it in the reloaded subprocess.
"""

from __future__ import annotations

import os

from fastapi import FastAPI

from tibyan.public_api.app import create_app


def create_asgi_app() -> FastAPI:
    dsn = os.environ.get("DATABASE_URL") or os.environ.get("TIBYAN_MIGRATE_DATABASE_URL")
    if not dsn:
        raise RuntimeError(
            "Set DATABASE_URL (a plain psycopg DSN, e.g. "
            "postgresql://tibyan:tibyan_dev_only_not_a_secret@localhost:5433/tibyan) "
            "before starting the API — see .env.local / LOCAL_RUN.md."
        )
    return create_app(dsn)


__all__ = ["create_asgi_app"]
